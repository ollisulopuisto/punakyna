"""Jaettu asiakaskirjasto paikalliselle Punakynä-rajapinnalle.

Sovitukset (LibreOffice-lisäosa, selainlaajennos, muut työkalut) käyttävät
tätä: lukee tunnuksen ~/.config/punakyna/token ja kutsuu POST /check:ia.
Ei riippuvuuksia standardikirjaston ulkopuolelle.
"""
import json
import urllib.request

from .tokenfile import TOKEN_PATH, TokenError, load_or_create_token, read_app_token


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # tunnus ei saa seurata uudelleenohjausta toiseen osoitteeseen


# Ei ymparistoproxyja (http_proxy): loopback-liikenne ei saa vuotaa proxylle,
# eika tunnus sen mukana. Ei redirecteja.
_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), _NoRedirect)

DEFAULT_PORT = 8377
MAX_RESPONSE = 4 * 1024 * 1024
LOOPBACK_HOSTS = frozenset(('127.0.0.1', 'localhost', '::1', '[::1]'))


def _base_url(host, port):
    if ':' in host and not host.startswith('['):
        host = f'[{host}]'
    return f'http://{host}:{port}'


def _read_json(resp):
    raw = resp.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError('liian suuri vastaus')
    return json.loads(raw)


def read_token(path=TOKEN_PATH):
    """Lue tunnus samalla validoinnilla kuin palvelin (symlink/oikeudet/pituus)."""
    return load_or_create_token(path)


def check(text, port=DEFAULT_PORT, host='127.0.0.1', token=None,
          use_rules=True, use_spelling=True, timeout=30,
          style_profile=None, ignore_words=None, ignore_rules=None,
          min_severity=None, include_stats=False, include_fixed=False,
          app=None, use_suggest=True):
    """Tarkista teksti paikallisella palvelimella.

    Jos `app` annetaan eikä `token` ole määritelty, luetaan sovelluskohtainen
    tunnus ~/.config/punakyna/tokens/<app> luomatta sitä automaattisesti.

    Palauttaa oletuksena ehdotuslistan; jos include_stats tai include_fixed on
    tosi, palauttaa koko JSON-vastauksen sanakirjana.

    Heittää ConnectionErrorin jos palvelin ei vastaa (käynnistä:
    python -m punakyna --serve).
    """
    # Turvatarkistus: teksti ja tunnus eivät saa koskaan lähteä koneelta ulos.
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f'kielletty osoite: {host!r} - vain loopback sallittu')
    if token is None:
        if app is not None:
            try:
                token = read_app_token(app)
            except FileNotFoundError as e:
                raise FileNotFoundError(
                    f'Sovellusta "{app}" ei ole rekisteröity: '
                    f'aja ensin `punakyna --enroll-app {app}`'
                ) from e
            except TokenError as e:
                raise TokenError(
                    f'Sovelluksen "{app}" tunnus on virheellinen ({e}). '
                    f'Korjaa tai poista tiedosto ja aja `punakyna --enroll-app {app}`'
                ) from e
        else:
            token = read_token()
    elif not isinstance(token, str) or not token.strip():
        raise ValueError('virheellinen tunnus: tunnuksen on oltava epätyhjä merkkijono')
    body = {'text': text, 'use_rules': use_rules, 'use_spelling': use_spelling}
    if style_profile is not None:
        body['style_profile'] = style_profile
    if ignore_words is not None:
        body['ignore_words'] = list(ignore_words)
    if ignore_rules is not None:
        body['ignore_rules'] = list(ignore_rules)
    if min_severity is not None:
        body['min_severity'] = min_severity
    if include_stats:
        body['include_stats'] = True
    if include_fixed:
        body['include_fixed'] = True
    if not use_suggest:
        body['use_suggest'] = False
    payload = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(
        f'{_base_url(host, port)}/check', data=payload,
        headers={'Content-Type': 'application/json',
                 'Authorization': f'Bearer {token}'})
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            data = _read_json(resp)
            return data if (include_stats or include_fixed) else data['suggestions']
    except urllib.error.HTTPError:
        raise  # 4xx/5xx: palvelin vastasi - älä kaanna yhteysvirheeksi
    except OSError as e:
        raise ConnectionError(
            f'Punakynä-palvelin ei vastaa osoitteessa {host}:{port} '
            f'(käynnistettykö? python -m punakyna --serve): {e}') from e


def rules(port=DEFAULT_PORT, host='127.0.0.1', timeout=10):
    """Hae rekisteröityjen sääntöjen luettelo paikalliselta palvelimelta."""
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f'kielletty osoite: {host!r} - vain loopback sallittu')
    req = urllib.request.Request(f'{_base_url(host, port)}/rules')
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            return _read_json(resp)['rules']
    except urllib.error.HTTPError:
        raise
    except OSError as e:
        raise ConnectionError(
            f'Punakynä-palvelin ei vastaa osoitteessa {host}:{port}: {e}') from e
