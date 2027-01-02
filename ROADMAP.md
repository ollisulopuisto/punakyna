# Roadmap

1. Held-out evaluation: resolve FinnGEC test data license/access (or build an
   independent annotated corpus of native-writer errors), then publish
   precision/recall/F0.5 and over-correction rate per category.
   **Partly done (2026-12-31):** `eval/wikiedits.py` + `eval/score_wikiedits.py`
   use real corrections from Finnish Wikipedia edits (silver standard; results in
   `eval/RESULTS.md`). Still open: FinnGEC access and independent annotation.
2. Neural backend: evaluate a licensed Finnish GEC model behind
   punakyna/neural.py; gate on over-correction rate on clean text; suggestions
   always human-reviewed. Candidates: FinnGEC models (license TBD),
   own fine-tune on licensed data (e.g. CC BY-SA Wikipedia + synthetic errors).
3. Compound-error (yhdyssanavirhe) resource: Kotus *Nykysuomen sanalista*
   is published under **CC BY 4.0** (attribution required; full *Kielitoimiston
   sanakirja* has no downloadable open XML dump — see `docs/research.md`).
   Voikko's productive compounding still accepts "eriomainen", "suomenkieli".
4. Comma rules (että-clauses, main-clause boundary) once a truth set exists.
5. Integration targets: CLI and embedded HTTP service (`--serve --port 0
   --token-stdin --exit-with-parent`), plus `Punakynä.app` macOS packaging
   (`.github/workflows/macos-app.yml`) are implemented (signing/notarization
   requires CI secrets). `Punakyna.service` (`NSSpellServer`) compiles cleanly
   under Swift 6.1.2 (`Info.plist` lint OK); delegate HTTP wiring & interactive
   macOS Spelling-panel verification remain separate.
6. `voikko-fi 2.6` source build instructions added in
   `adapters/libreoffice/xproofreader/README.md` (upstream recipe, not
   re-compiled in CI).
7. Internationalisation: **not started.** Decided 2027-01-02: applies to
   existing UI as well as new (`AGENTS.md`). The UI can be in another
   language, e.g. English. Out of scope: the rules and their messages, which
   are always in Finnish, as is the checked text.
   Today UI strings are hard-coded Finnish in the CLI, HTML report
   (`lang="fi"`), API errors, browser extension and LibreOffice settings
   dialog; only the LibreOffice extension name and menu title exist in
   Finnish and English.
   - [ ] Decide the translation file format. The CLI, browser extension and
         LibreOffice extension load strings differently, but each string
         should have one source.
   - [ ] Move strings out surface by surface, with Finnish output unchanged.
   - [ ] Format dates, numbers and plurals by locale; set the report's `lang`
         from the UI language and mark rule messages and checked text as
         `lang="fi"`, so screen readers pronounce them correctly.
   - [ ] Fail the tests on a missing translation key.

## v0.4.1 (rajapinnan turvakarkaistu ennen integraatioita)

- [x] Asiakasautentikointi: nimetty per-app-tunnus (`--enroll-app` /
      `--revoke-app` / `--list-apps`, `client.check(app=...)`),
      `--no-default-token` tiukka tila, ei autentikoimatonta pääsyä edes
      loopbackissa
- [x] Origin/Host-validointi (DNS-rebinding-esto), ei sallittua CORSia,
      selaimen "simple request" -muotojen hylkäys
- [ ] Pyyntö-/rinnakkaisuus-/aikarajat; testit cross-site- ja
      DNS-rebinding-saannoille; ei tekstilokia/telemetriaa

## v0.5+ (integraatiot ja aito aineisto)

- [ ] Turku TDT (UD_Finnish, CC BY-SA 4.0) puhtaana kontrolliaineistona:
      provenienssi ja lisenssi säilytetään, aineistoa ei tallenneta repoon.
- [ ] Parsittu taso (Turku neural parser, Apache 2.0): kongruenssisääntöjen
      vertailu jäädytettyä baselinea vastaan. Latenssi mitattava erikseen
      ennen käytännöllisyysväitteitä.
- [ ] FinBERT (CC BY 4.0): ehdotusten järjestäminen / hyväksyttävyysluokittelu
      (arviointi ennen käyttöönottoa).
- [ ] FinT5-small (Finnish-NLP, Apache 2.0, 260M): neuro-GEC-taso edellyttää
      opetusaineistoa (FinnGEC-pyyntö avoin / DaLA-fi synteettinen).
- [ ] macOS NSSpellServer-.service (viite: divvun/macdivvun-service)
- [ ] LibreOffice Proofreader-laajennus (UNO)
- [ ] Selainlaajennos paikallista rajapintaa vasten

## v0.5.1 - rinnakkaisuus ja tunnuksen kovennus (tehty)

- KRIITTINEN: libvoikko-instanssi ei ole säieturvallinen - 8 rinnakkaista
  asiakasta kaatoi palvelimen heap-korruptioon (glibc "corrupted size vs.
  prev_size"). Korjaus: prosessinlaajuinen moottorilukko pipeline.check_textin
  ympärillä; ThreadingHTTPServerin saikeet jonottavat lukolle.
- Kuormamitta (sandbox-Linux, EI Mac-viite): 1 asiakas p50 3,8 ms; 16
  rinnakkaista p95 69,7 ms, ~244 req/s, ei kaatumista.
- Tunnustiedosto: symlink / ei-0600-oikeudet / liian lyhyt tunnus hylätään
  (TokenError); luonti atomisesti O_EXCL + 0600; vertailu hmac.compare_digest.
- Rungon luku 30 s aikakatkaisulla; samanaikaisten tarkistusten kattava rajoitus
  (BoundedSemaphore) + request_queue_size 32.

## AVATUT TURVAAVUT (ennen kuin kolmas osapuoli "turvalliseksi" väitetään)
- Sovelluskohtainen rekisteröinti ja peruutus (per-app enrollment) on
  toteutettu: CLI `--enroll-app` / `--revoke-app` / `--list-apps`,
  asiakkaan `client.check(app=...)` (ei luo tunnusta automaattisesti) ja
  palvelimen tiukka tila `--no-default-token`. Varaus: vanha jaettu
  perus-tunnus (`~/.config/punakyna/token`) pysyy oletuksena päällä
  taaksepäin yhteensopivuuden vuoksi, kunnes palvelin käynnistetään
  lipulla `--no-default-token`.
- Selainsovitteen suunnittelupäätös: nykyinen Origin-allowlist + CORS-kielto
  rikkoo extension-fetchn. Vaihtoehdot: (a) native messaging (suositus:
  ei HTTP:tä selaimesta ollenkaan), tai (b) tarkka Origin-CORS +
  todennettu enrollment. Ei laajaa local-web-allowlistiä koskaan.
  Käyttäjä ei ole myöntänyt laajennus-/rekisteröintilupia: ei asennusta.

## LibreOffice-sovitin (prototyyppi, adapters/libreoffice/)
- punakyna_lo.py: lukee avoimen Writer-asiakirjan kappaleet UNO-sillan yli,
  tarkistaa paikallisella rajapinnalla (token-todennus), tulostaa löydökset
  kappaleindekseillä. Ei asennettu laajennos, ei .oxt-pakettia.
- Validointitaso: TODELLINEN LibreOffice 7.3 Linuxissa (headless UNO,
  testi luo asiakirjan, löytää DOUBLE_WORDin oikeasta kappaleesta).
  EI Mac-validointi. Mac:lla vaatii oman vahvistuksen.
- Tunnuskäsittely siirretty punakyna/tokenfile.py:hin (moottoriton moduuli:
  sovitin ei tarvitse libvoikkoa asiakaspäässä).

## Selain + macOS (2026-11-03)
- Selain: native messaging valittu (adapters/browser/): isäntäprosessi +
  manifest-enrollment; ei CORS/HTTP selaimesta, tunnus ei JS:ään.
  Manifestia ei rekisteröidä ilman käyttäjän hyväksyntää; laajennos
  rakentamatta.
- macOS: docs/macos-integration.md. VoikkoSpellService kattaa jo suomen
  oikeinkirjoituksen (brew cask) - Punakynän arvo = kielioppi. Suunnitelma:
  NSSpellServer .service, delegate -> paikallinen API. Ei toteutusta/testiä
  (ei Macia sandboxissa).

## Offset-konventio (lukittu)
Kaikki pinnat (HTTP-API, CLI --json, native messaging) raportoivat
start/end Python-koodipisteinä. Muunnokset: UNO:n UTF-16-positiot ja
kursorin koodipisteliikkuminen (adapters/libreoffice/offsets.py), macOS:n
NSRange UTF-16. Testit: tests/test_wire_offsets.py + tests/test_offsets.py.

## Sovitusten tarkat tasot (sananlasku)
- LibreOffice: punakyna_lo.py on LO-komentosarja (käyttäjä ajaa), jolla on
  todellinen UNO-luenta+korostus Linux-headlessilla testattuna. Se EI ole
  asennettu XProofreader-palvelu; natiivi kielioppipalvelu (com.sun.star
  .linguistic2.XProofreader -komponentti) on erillinen työ.
- Selain: native-isäntä testattu protokollatasolla; laajennos on
  testaamaton luonnos. Ei selain-end-to-endiä vielä.
- macOS: Swift-luonnos kääntämätön ja varmistamaton.
