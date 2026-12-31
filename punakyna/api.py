"""Paikallinen HTTP-rajapinta Punakynälle.

OFFSET-KONVENTIO (lukittu, tests/test_wire_offsets.py): kaikki pinnat
(HTTP-API, CLI --json, native messaging) raportoivat start/end Python-
koodipisteinä subjektoidussa tekstissä. Sovitinkerrokset (UNO UTF-16,
macOS NSRange) muuntavat omalla puolellaan.

Turvamalli: tekstiä ei saa vuotaa koneelta eikä verkkosivujen saa päästä
siihen käsiksi selaimen kautta. Siksi rajapinta:

- sitoutuu vain loopback-osoitteeseen (127.0.0.1 / ::1),
- vaatii Bearer-tunnisteen POST /check -pyynnöiltä (tunnus tiedostossa
  ~/.config/punakyna/token, oikeudet 0600; serve() luo sen tarvittaessa),
- tarkistaa Host-otsakkeen (DNS-rebinding-torjunta),
- hylkää tuntemattomat Origin-otsakkeet,
- ei lähetä mitään CORS-otsakkeita ja hylkää preflight-OPTIONS-pyynnöt,
- vaatii Content-Type: application/json (selain ei voi lähettää sitä
  cross-origin "simple requestina", joten sivusto ei voi kiertää
  Origin-tarkistusta),
- rajoittaa pyynnön koon (1 MB) ja tekstin pituuden (oletus 200 000 merkkiä),
- ei logaa tekstisisältöä.
"""
import hmac
import json
import select
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .pipeline import apply_fixes, check_text, suggestions_as_dicts
from .stats import text_stats
from .tokenfile import (TOKEN_PATH, TokenError as TokenError,
                        load_all_tokens, load_or_create_token)

MAX_BODY = 1024 * 1024  # 1 MB
MAX_TEXT = 200_000      # merkkiä
MAX_IGNORE_WORDS = 500
MAX_IGNORE_RULES = 200
MAX_JSON_DEPTH = 32
_VALID_SEVS = frozenset(('error', 'warning', 'style', 'info'))


def _exceeds_json_depth(raw: bytes, limit: int = MAX_JSON_DEPTH) -> bool:
    """True if JSON container nesting exceeds limit (ignores brackets inside strings)."""
    if raw.count(b'[') + raw.count(b'{') <= limit:
        return False
    depth = 0
    in_str = False
    esc = False
    for b in raw:
        if in_str:
            if esc:
                esc = False
            elif b == 0x5C:  # backslash
                esc = True
            elif b == 0x22:  # quote
                in_str = False
        elif b == 0x22:
            in_str = True
        elif b in (0x7B, 0x5B):  # { [
            depth += 1
            if depth > limit:
                return True
        elif b in (0x7D, 0x5D) and depth > 0:  # } ]
            depth -= 1
    return False
READ_TIMEOUT = 30       # s, rungon luvun aikakatkaisu
DEFAULT_MAX_WORKERS = 4  # samanaikaiset tarkistukset; ylimääräiset jonottavat
MAX_CONNECTIONS = 32     # aktiiviset yhteydet; ylimeneville 503 + sulku

HUOM_TURVAMALLI = (
    'Sovelluskohtainen rekisteröinti ja peruutus on käytössä CLI:ssä '
    '(--enroll-app / --revoke-app / --list-apps) sekä asiakkaassa '
    '(client.check(app=...)). Oletuksena vanha jaettu perus-tunnus '
    '(~/.config/punakyna/token) pysyy hyväksyttynä taaksepäin '
    'yhteensopivuuden vuoksi; --no-default-token poistaa sen käytöstä '
    'ja sallii vain rekisteröidyt sovellustunnukset.')

LOOPBACK_HOSTS = ('127.0.0.1', 'localhost', '::1')

import re
_HOST_RE = re.compile(
    r'^(?:(?:127\.0\.0\.1|localhost)(?::([0-9]{1,5}))?|'
    r'\[::1\](?::([0-9]{1,5}))?|'
    r'::1)$',
    re.IGNORECASE
)

def _valid_host_header(value):
    """Host on oltava loopback ja mahdollisen portin (1-65535). Torjuu DNS-rebindingin."""
    if not value or not isinstance(value, str):
        return False
    m = _HOST_RE.fullmatch(value.strip())
    if not m:
        return False
    port = m.group(1) or m.group(2)
    if port is not None:
        p = int(port)
        if not (1 <= p <= 65535):
            return False
    return True


def make_server(port=8377, host='127.0.0.1', token=None, allowed_origins=(),
                max_text=MAX_TEXT, max_workers=DEFAULT_MAX_WORKERS,
                max_connections=MAX_CONNECTIONS, token_map=None,
                tokens_provider=None,
                **check_kwargs):
    """Luo palvelin.

    token: vaadittu Bearer-tunnus /check-pyynnöille; None poistaa tunnuksen
    käytöstä (vain testeihin/kehitykseen - serve() käyttää aina tunnusta).
    token_map: {sovellus: tunnus} sovelluskohtainen todennus (staattinen).
    tokens_provider: funktio -> dict {sovellus: tunnus}, kutsutaan JOKA
    pyynnöllä: peruutus (tiedoston poisto) astuu voimaan ILMAN
    uudelleenkäynnistystä. Jos molemmat, provider yliajaa token_mapin.
    HUOM: vanha jaettu perus-tunnus on vain yksi rekisteröity tunnus
    muiden joukossa ('default') - se ei ohita sovelluskohtaista
    hallintaa, mutta sen poistaminen on yhtä tarkoituksellinen toimenpide.
    allowed_origins: sallitut Origin-arvot (esim. selainlaajennoksen tunniste).
    """
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f'kielletty osoite: {host!r} - vain loopback sallittu')
    allowed_origins = frozenset(allowed_origins)
    static_tokens = tuple(token_map.values()) if token_map else ()
    if token is not None:
        static_tokens = (token,) + static_tokens

    def current_tokens():
        """None = todennus pois (dev); tuplu (mahd. tyhjä) = vaaditaan."""
        if tokens_provider is not None:
            try:
                return tuple(tokens_provider().values())
            except Exception:
                return ()  # lukitusvirhe: ei tunnuksia = kaikki evätään
        if static_tokens:
            return static_tokens
        return None
    engine_sem = threading.BoundedSemaphore(max_workers)
    conn_sem = threading.BoundedSemaphore(max_connections)

    class Handler(BaseHTTPRequestHandler):
        server_version = 'Punakyna/0.5'
        protocol_version = 'HTTP/1.1'

        def version_string(self):
            # Älä vuoda Python-alustan versionumeroa Server-otsakkeessa.
            return self.server_version

        def send_error(self, code, message=None, explain=None):
            # Torju oletus-HTML-virhesivujen ja MIME-nuuskinnan riskit sisäänrakennetuissa virheissä.
            # Kuten oletuskäsittelijä: sulje yhteys, koska pyynnön runkoa ei ole
            # luettu ja se rikkoisi seuraavan pyynnön kehystyksen.
            self.close_connection = True
            self._send(code, {'error': message or str(code)}, close=True)

        def setup(self):
            super().setup()
            self.connection.settimeout(READ_TIMEOUT)

        def log_message(self, fmt, *args):
            pass  # tekstisisältöä ei logata

        def _send(self, code, payload, close=False):
            if close:
                self.close_connection = True
            body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            # Turvaotsakkeet: estä MIME-tyypin nuuskiminen ja upotus kehyksiin selaimessa.
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            if close:
                self.send_header('Connection', 'close')
            # Tietoisesti EI Access-Control-Allow-Origin -otsaketta:
            # sivustojen ei pidä lukea vastauksia selaimessa.
            self.end_headers()
            if self.command != 'HEAD':  # HEAD-vastauksessa ei ole runkoa
                self.wfile.write(body)

        def _reject(self):
            self._drain_available()
            self._send(404, {'error': 'tuntematon polku'}, close=True)

        def _drain_available(self, cap=MAX_BODY):
            """Lue saapunut runkopuskuri blokkaamatta (estää RST:n, kun
            vastataan virheellä lukematta koko runkoa)."""
            drained = 0
            try:
                while drained < cap:
                    r, _, _ = select.select([self.connection], [], [], 0)
                    if not r:
                        break
                    chunk = self.connection.recv(min(65536, cap - drained))
                    if not chunk:
                        break
                    drained += len(chunk)
            except OSError:
                pass

        def _common_guards(self):
            """Palauttaa virhevastauksen tai None jos pyyntö sallittu."""
            if not _valid_host_header(self.headers.get('Host', '')):
                return 403, {'error': 'virheellinen Host-otsake'}
            origin = self.headers.get('Origin')
            if origin is not None and origin not in allowed_origins:
                return 403, {'error': 'Origin ei sallittu'}
            return None

        def do_OPTIONS(self):
            self._drain_available()
            self._send(404, {'error': 'tuntematon polku'}, close=True)  # ei preflight-tukea

        def do_GET(self):
            guard = self._common_guards()
            if guard:
                self._drain_available()
                return self._send(*guard, close=True)
            if self.path == '/health':
                self._send(200, {'status': 'ok', 'service': 'punakyna'})
            elif self.path == '/rules':
                from .registry import REGISTRY
                self._send(200, {'rules': [
                    {'id': r.id, 'category': r.category, 'layer': r.layer,
                     'severity': r.severity, 'default_on': r.default_on,
                     'source_status': r.source_status, 'sources': list(r.sources),
                     'summary': r.summary}
                    for r in REGISTRY
                ]})
            elif self.path == '/check':
                self._drain_available()
                self._send(405, {'error': 'käytä POST /check'}, close=True)
            else:
                self._reject()

        do_PUT = do_DELETE = do_PATCH = _reject

        def do_POST(self):
            guard = self._common_guards()
            if guard:
                self._drain_available()
                return self._send(*guard, close=True)
            if self.path != '/check':
                return self._reject()
            valid = current_tokens()
            if valid is not None:
                auth_bytes = self.headers.get('Authorization', '').encode('utf-8')
                if not any(hmac.compare_digest(auth_bytes, f'Bearer {t}'.encode('utf-8'))
                           for t in valid):
                    self._drain_available()
                    return self._send(401, {'error': 'tunnus puuttuu tai on virheellinen'}, close=True)
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                # Torjuu selaimen cross-origin "simple requestit"
                # (text/plain, application/x-www-form-urlencoded).
                self._drain_available()
                return self._send(415, {'error': 'vaaditaan Content-Type: application/json'}, close=True)
            if self.headers.get('Transfer-Encoding'):
                self._drain_available()
                return self._send(411, {'error': 'Transfer-Encoding ei tuettu'}, close=True)
            raw_length = self.headers.get('Content-Length')
            if raw_length is None:
                self._drain_available()
                return self._send(411, {'error': 'Content-Length puuttuu'}, close=True)
            try:
                length = int(raw_length)
            except ValueError:
                self._drain_available()
                self.close_connection = True
                return self._send(400, {'error': 'virheellinen Content-Length'}, close=True)
            if length < 0:
                self._drain_available()
                self.close_connection = True
                return self._send(400, {'error': 'virheellinen Content-Length'}, close=True)
            if length > MAX_BODY:
                self._drain_available()
                self.close_connection = True
                return self._send(413, {'error': 'liian suuri pyyntö'}, close=True)
            raw_body = self.rfile.read(length) or b'{}'
            if _exceeds_json_depth(raw_body):
                return self._send(400, {'error': 'liian syvä JSON'}, close=True)
            try:
                payload = json.loads(raw_body)
                text = payload['text']
                if not isinstance(text, str):
                    raise TypeError
            except RecursionError:
                return self._send(400, {'error': 'liian syvä JSON'}, close=True)
            except (ValueError, TypeError, KeyError):
                return self._send(400, {'error': 'odotettiin JSON: {"text": "..."}'})
            if len(text) > max_text:
                return self._send(413, {'error': f'teksti yli {max_text} merkkiä'}, close=True)
            ignore_words = payload.get('ignore_words')
            if ignore_words is not None:
                if (not isinstance(ignore_words, list)
                        or len(ignore_words) > MAX_IGNORE_WORDS
                        or not all(isinstance(w, str) and len(w) <= 100 for w in ignore_words)):
                    return self._send(400, {'error': 'virheellinen ignore_words'})
            ignore_rules = payload.get('ignore_rules')
            if ignore_rules is not None:
                if (not isinstance(ignore_rules, list)
                        or len(ignore_rules) > MAX_IGNORE_RULES
                        or not all(isinstance(r, str) and len(r) <= 100 for r in ignore_rules)):
                    return self._send(400, {'error': 'virheellinen ignore_rules'})
            min_severity = payload.get('min_severity')
            if min_severity is not None and (not isinstance(min_severity, str) or min_severity not in _VALID_SEVS):
                return self._send(400, {'error': 'virheellinen min_severity'})
            use_suggest = payload.get('use_suggest', check_kwargs.get('use_suggest', True))
            if not isinstance(use_suggest, bool):
                return self._send(400, {'error': 'virheellinen use_suggest'})
            with engine_sem:  # rajaa samanaikaiset tarkistukset
                try:
                    suggs = check_text(
                        text,
                        use_rules=payload.get('use_rules', check_kwargs.get('use_rules', True)),
                        use_spelling=payload.get('use_spelling', check_kwargs.get('use_spelling', True)),
                        use_suggest=use_suggest,
                        use_parser=payload.get('use_parser', check_kwargs.get('use_parser', False)),
                        style_profile=payload.get('style_profile', check_kwargs.get('style_profile')),
                        ignore_words=ignore_words,
                        ignore_rules=ignore_rules,
                        min_severity=min_severity,
                    )
                except (RuntimeError, ValueError) as e:
                    # esim. parser-taso pyydetty mutta stanza puuttuu
                    return self._send(400, {'error': str(e)})
                except Exception as e:
                    # moottorivika (esim. libvoikko-taajama puuttuu):
                    # siisti JSON-virhe, ei tracebackia lokiin per pyyntö
                    return self._send(500, {'error': 'tarkistus epäonnistui: '
                                            f'{type(e).__name__}'})
            body = {'suggestions': suggestions_as_dicts(suggs)}
            if payload.get('include_stats'):
                body['stats'] = text_stats(text, suggs)
            if payload.get('include_fixed'):
                fixed, applied, skipped = apply_fixes(text, suggs)
                body['fixed'] = fixed
                body['applied'] = applied
                body['skipped'] = skipped
            self._send(200, body)

    class BoundedServer(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 32  # liikakuorma saa ECONNREFUSEDin äärettömän kasvun sijaan

        def process_request(self, request, client_address):
            # Todellinen rajoitus ENNEN saikeen syntyä: yli rajan yhteys
            # saa 503:n ja suljetaan ilman uutta säiettä.
            if not conn_sem.acquire(blocking=False):
                try:
                    body = json.dumps(
                        {'error': 'palvelin kuormitettu, yrita hetken kuluttua uudelleen'},
                        ensure_ascii=False).encode('utf-8')
                    request.sendall(
                        b'HTTP/1.1 503 Service Unavailable\r\n'
                        b'Content-Type: application/json; charset=utf-8\r\n'
                        + f'Content-Length: {len(body)}\r\n'.encode()
                        + b'Connection: close\r\n\r\n' + body)
                except OSError:
                    pass
                self.shutdown_request(request)
                return
            try:
                super().process_request(request, client_address)
            except Exception:
                conn_sem.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                conn_sem.release()

    return BoundedServer((host, port), Handler)


def preflight_engine():
    """Lataa moottori käynnistyksessä: asennusvika näkyy heti, ei vasta
    ensimmäisestä pyynnöstä tracebackina. Onnistuessaan täyttää
    get_voikko:n välimuistin, joten ensimmäinen pyyntö on nopea."""
    try:
        from .backend_voikko import get_voikko
        get_voikko()
    except Exception as e:
        raise SystemExit(
            'Punakynä-palvelin ei käynnisty: libvoikko-taajamaa tai suomen '
            'sanastoa ei löydy.\n'
            f'Virhe: {type(e).__name__}: {e}\n'
            'Asenna (macOS): brew install libvoikko voikko-fi\n'
            'Asenna (Debian/Ubuntu): sudo apt install libvoikko1 voikko-fi\n'
            'Jos asennettuna epävakiopolkuun:\n'
            '  PUNAKYNA_LIBVOIKKO_PATH=/kirjaston/hakemisto\n'
            '  PUNAKYNA_VOIKKO_DICTIONARY_PATH=/polku/jossa/5/mor-standard'
        ) from e


def serve(port=8377, host='127.0.0.1', token_path=TOKEN_PATH, style_profile=None,
          token=None, exit_with_parent=False, allow_default_token=True):
    """Käynnistä paikallinen rajapinta.

    token: sovelluksen sisäinen kertatunnus (--token-stdin). Silloin vain se
    kelpaa, tunnustiedostoa ei luoda ja ensimmäinen stdout-rivi on JSON
    {"punakyna": "ready", "port": N}, jotta käynnistävä sovellus tietää
    portin (myös --port 0 eli vapaa portti).
    allow_default_token: False (--no-default-token) hylkää jaetun perus-tunnuksen
    ja hyväksyy vain rekisteröidyt sovelluskohtaiset tunnukset.
    exit_with_parent: sammu, kun stdin sulkeutuu.
    """
    check_kwargs = {'style_profile': style_profile} if style_profile else {}
    if token is None and allow_default_token:
        load_or_create_token(token_path)  # varmista perus-tunnuksen olemassaolo
    preflight_engine()
    if token is not None:
        srv = make_server(port=port, host=host, token=token, **check_kwargs)
        print(json.dumps({'punakyna': 'ready', 'port': srv.server_address[1]}), flush=True)
    else:
        srv = make_server(port=port, host=host,
                          tokens_provider=lambda: load_all_tokens(
                              fallback_path=token_path,
                              include_default=allow_default_token), **check_kwargs)
        print(f'Punakynä kuuntelee osoitteessa http://{srv.server_address[0]}:{srv.server_address[1]} (vain loopback)')
        if allow_default_token:
            print(f'Tunnus: {Path(token_path)} (oikeudet 0600) - sovitukset lukevat sen sieltä.')
        else:
            print('Jaettu perus-tunnus pois käytöstä (--no-default-token): vain rekisteröidyt sovellustunnukset kelpaavat (luo ensimmäinen komennolla --enroll-app <nimi>).')
    if exit_with_parent:
        def watch_parent():
            import sys
            # Lukee kunnes stdin sulkeutuu: käynnistänyt sovellus lopetti.
            while sys.stdin.readline():
                pass
            srv.shutdown()
        threading.Thread(target=watch_parent, name='punakyna-parent-watch', daemon=True).start()
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
