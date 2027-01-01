# Komentorivikäyttöliittymä ja paikallinen HTTP-rajapinta

Tämä opas kuvaa Punakynän komentorivikäyttöliittymän (`punakyna`), pysyvän oman
sanalistan, Markdown-maskauksen, paikallisen HTTP-rajapinnan sekä sovittimet.
Punakynä ei koskaan muokkaa lähdetiedostoja itse: kaikki toiminnot palauttavat
ehdotuksia tai kirjoittavat tuloksen `stdout`-virtaan. Komennon lyhyt ohje on
saatavilla lipulla `-h` / `--help`.

## 1. CLI pikakäynnistys

```sh
# Yksittäinen tiedosto tai stdin
punakyna teksti.txt
cat teksti.txt | punakyna

# Kehitysympäristössä uv:lla
uv run python -m punakyna teksti.txt

# Useita tiedostoja tai hakemistoja (skannaa .txt-, .md- ja .markdown-tiedostot)
punakyna --format compact --fail-on warning docs/
punakyna --format github docs/

# Yksiselitteisten korjausten esikatselu ja soveltaminen stdoutiin
punakyna --diff teksti.txt
punakyna --apply teksti.txt > korjattu.txt

# Tilastot ja offline-HTML-raportti
punakyna --stats teksti.txt
punakyna --html teksti.md > raportti.html

# Paikallinen HTTP-palvelin (vain loopback)
punakyna --serve
```

Jos `libvoikko` tai suomen sanasto ei ole vakiopolussa, aseta ympäristömuuttujat:

```sh
export PUNAKYNA_LIBVOIKKO_PATH=/opt/homebrew/lib
export PUNAKYNA_VOIKKO_DICTIONARY_PATH=/opt/homebrew/lib/voikko
```

### Syöte ja hakemistot

- **`files`** (valinnainen, 0..N): tarkistettavat tiedostot tai hakemistot.
  Jos polkuja ei anneta, teksti luetaan `stdin`-virrasta (otsikko `stdin`).
- Hakemistot käydään läpi rekursiivisesti aakkosjärjestyksessä. Mukaan otetaan
  päätteet `.txt`, `.md` ja `.markdown`.
- Piilohakemistot (`.`-alkuiset) sekä hakemistot `.git`, `.venv`, `venv`,
  `node_modules`, `__pycache__`, `.pytest_cache` ja `.ruff_cache` ohitetaan.

### Tulostusmuodot ja kynnys

| Valinta | Arvot / oletus | Kuvaus |
| --- | --- | --- |
| `-V`, `--version` | lippu | Tulostaa `punakyna <versio>` ja poistuu paluuarvolla `0`. |
| `--format` | `text`, `json`, `compact`, `github` | Tulostusmuoto. Jos ei annettu, `--json` valitsee `json`, muuten `text`. |
| `--json` | lippu | Lyhytvalinta JSON-tulosteelle (toimii myös `--rules`-komennon kanssa). |
| `--context` | lippu | Näyttää virheellisen rivin ja `^`-osoittimen tekstitulosteessa. |
| `--max-issues` | `N` (oletus `0`) | Näyttää enintään `N` havaintoa koko ajossa (`0` = rajoittamaton; `--fail-on` arvioi silti kaikki havainnot). |
| `--fail-on` | `error`, `warning`, `style`, `info` | Palauttaa virhekoodin `1`, jos vähintään yksi havainto on vähintään tätä vakavuustasoa. |
| `--diff` | lippu | Tulostaa *unified diff* -muodon yksiselitteisistä korjauksista (ei muuta tiedostoa). |
| `--apply` | lippu | Tulostaa korjatun tekstin `stdout`-virtaan (ei muuta tiedostoa). |
| `--stats` | lippu | Tulostaa luettavuus- ja oikolukutilastot. Usean tiedoston tekstitulosteessa loppuun tulee yhteenveto. |
| `--html` | lippu | Tulostaa itseensä sisältyvän interaktiivisen offline-HTML-muokkaustyöpenkin (ks. alla). |

Muotojen yksityiskohdat:

- **`text`**: ihmisluettava tuloste. Monitiedostoajossa jokaisen tiedoston edellä
  on otsikko `=== <polku> ===`. Jos havaintoja ei ole, tulostuu
  `Ei havaittuja virheitä.`
- **`json`**: yhden tiedoston tuloste on lista havainto-olioita; useamman
  tiedoston tuloste kääritään muotoon `{"files": {"<polku>": [...]}}`.
  Kun `--stats` on päällä, yhden tiedoston JSON on
  `{"stats": {...}, "suggestions": [...]}` ja usean tiedoston JSON
  `{"files": {"<polku>": {"stats": {...}, "suggestions": [...]}}}`.
- **`compact`**: editoriystävällinen rivi per havainto:
  `<tiedosto>:<rivi>:<sarake>: <severity> [<rule>] <message>`
- **`github`**: GitHub Actions -merkinnät:
  `::<error|warning|notice> file=<tiedosto>,line=<rivi>,col=<sarake>,title=<rule>::<viesti>`.
  Sekä `style` että `info` kartoittuvat tasolle `notice`, ja merkit `%`, `\r` ja
  `\n` koodataan (`%25`, `%0D`, `%0A`).
- **`--diff` ja `--apply`**: soveltavat oletuksena vain `error`- ja
  `warning`-tason havainnot, joilla on täsmälleen yksi korjausehdotus.
  Päällekkäisistä ehdotuksista valitaan korkeamman vakavuustason ja aiemman
  sijainnin havainto.
- **`--html` (interaktiivinen muokkaustyöpenkki)**: tuottaa täysin
  offline-toimivan HTML-raportin ilman ulkoisia riippuvuuksia:
  - **Hyväksy / Ohita** -painikkeet joka havainnolle (usean ehdotuksen
    tapauksessa pudotusvalikko), sekä **Hyväksy kaikki**, **Hyväksy näkyvät**
    (hyväksyy vain suodatettuina näkyvät, ristiriidattomat havainnot) ja
    **Tyhjennä**.
  - **Päällekkäisyyssuoja**: jo hyväksytyn korjauksen kanssa päällekkäisen
    havainnon Hyväksy-painike lukitaan automaattisesti.
  - **Reaaliaikainen esikatselu ja diff**: vaihda **Alkuperäinen**,
    **Korjattu teksti** ja **Vertaa muutoksia** (inline `<del>`/`<ins>`-diff)
    -näkymien välillä hyväksyntöjen päivittyessä heti.
  - **Suodatus, haku ja navigointi**: vakavuuspainikkeet,
    yleisyysjärjestetty sääntövalikko (`#pk-rule-filter`), live-haku
    (`#pk-search`) sekä klikattava kaksisuuntainen `<mark>` ↔ `.issue`
    -navigointi.
  - **Kopiointi ja vienti**: **Kopioi korjattu teksti** leikepöydälle ja
    **Lataa .txt** (`korjattu.txt`).
  - **Näppäinoikotiet**: `j` (seuraava havainto), `k` (edellinen havainto),
    `a` (hyväksy/peru valittu havainto), `i` (ohita/palauta valittu havainto),
    `/` (kohdista hakuun), `Escape` (tyhjennä ja poistu hausta).

### Tarkistustasot, suodatus ja Markdown

| Valinta | Arvot / oletus | Kuvaus |
| --- | --- | --- |
| `--no-rules` | lippu | Suorittaa vain oikeinkirjoitustarkistuksen (ohittaa sääntötason). |
| `--no-spelling` | lippu | Suorittaa vain sääntötason (ohittaa oikeinkirjoituksen). |
| `--no-suggest` | lippu | Ohittaa `voikko.suggest()`-korjausehdotukset (`SPELL`/`SPELL_UNKNOWN` säilyvät tyhjinä ehdotuksina; nopeampi massatarkistuksessa). |
| `--kotus` | lippu | Ottaa käyttöön valinnaisen Kotus-yhdyssanatarkistimen (`COMPOUND_KOTUS_APART`, taso `info`; vaatii ensin `scripts/import_kotus.py`). |
| `--kotus-splits` | lippu | Ottaa käyttöön myös erilleen kirjoitettujen yhdyssanojen prototyypin (`COMPOUND_KOTUS_JOIN`; sisältää `--kotus`-lipun). |
| `--kotus-dir` | `DIR` | Kotus-hakemiston polku (oletus: `$PUNAKYNA_DATA/kotus` tai `~/.cache/punakyna/kotus`). |
| `--parser` | lippu | Kokeellinen jäsentävä taso (vaatii `stanza` + `fin_tdt`, raskas). |
| `--rules` | lippu | Listaa kaikki rekisteröidyt säännöt lähteineen (`--json` antaa JSON-listan). |
| `--min-severity` | `error`, `warning`, `style`, `info` | Näyttää vain vähintään tämän vakavuustason havainnot. |
| `--ignore-rules` | `SÄÄNTÖ,...` | Ohittaa pilkulla erotellut sääntö-id:t (kirjainkoosta riippuvainen). |
| `--only-rules` | `SÄÄNTÖ,...` | Näyttää vain pilkulla erotellut sääntö-id:t (kirjainkoosta riippuvainen; suodattaa ennen `--fail-on`, `--max-issues`, tulostusta, `--diff`, `--apply`, `--html` ja `--stats` -toimintoja). Jos molemmat annetaan, `--only-rules` rajaa ensin sallitut ja `--ignore-rules` poistaa niistä. |
| `--ignore-words` | `SANA,...` | Ohittaa pilkulla erotellut sanat `SPELL`-, `SPELL_UNKNOWN`- ja `COMPOUND_KOTUS_*`-havainnoissa. Erilleen kirjoitettu yhdyssana annetaan kuten tekstissä, esim. `"kaupungin osa"`. |
| `--wordlist` | `TIEDOSTO` | Lukee lisäsanalistan tiedostosta (yksi sana rivillä, `#`-kommentit ohitetaan). |
| `--no-user-wordlist` | lippu | Ei lataa käyttäjän pysyvää sanalistaa (`~/.config/punakyna/wordlist.txt`). |
| `--add-word` | `SANA` | Lisää sanan käyttäjän omaan sanalistaan. |
| `--remove-word` | `SANA` | Poistaa sanan käyttäjän omasta sanalistasta. |
| `--list-words` | lippu | Tulostaa käyttäjän oman sanalistan (aakkosjärjestyksessä). |
| `--markdown` | lippu | Peittää Markdown-syntaksin ja koodilohkot (käytetään myös `stdin`-syötteelle). |
| `--no-markdown` | lippu | Poistaa Markdown-maskauksen käytöstä myös `.md`- ja `.markdown`-tiedostoilta. |

### Tyyliprofiilit ja -vinkit

| Valinta | Arvot / oletus | Kuvaus |
| --- | --- | --- |
| `--profile` | `standard`, `writing`, `virkakieli`, `selkokieli` (oletus `standard`) | Nimetty tyyliprofiili (ks. alla). |
| `--prefer-active` | lippu | Tyylivinkki: ehdottaa tekijän ilmaisemista passiivin sijaan (`STYLE_ACTOR`). |
| `--officialese` | lippu | Tyylivinkki: huomauttaa raskaista virkakielen rakenteista (`STYLE_OFFICIALESE`). |
| `--detect-repetition` | lippu | Tyylivinkki: huomauttaa lähekkäin toistuvista sanoista (`STYLE_REPETITION`, oletuksena pois). |
| `--narrator` | `any`, `mina`, `me` (oletus `any`) | Kertojan persoonan johdonmukaisuus (`STYLE_PERSON`). |
| `--reader` | `any`, `sina`, `te` (oletus `any`) | Lukijan puhuttelun johdonmukaisuus (`STYLE_PERSON`). |
| `--max-sentence-words` | `N` (oletus `0`, sallittu `0–200`) | Huomauttaa yli `N` sanan virkkeistä (`STYLE_SENTENCE_LENGTH`; `0` = pois, Kotus suositus 15). |

Nimetyt profiilit (`punakyna/style.py`):

- **`standard`**: ei tyylivinkkejä.
- **`writing`**: `max_sentence_words=22`.
- **`virkakieli`**: `prefer_active=True`, `max_sentence_words=15`, `officialese=True`.
- **`selkokieli`**: `prefer_active=True`, `max_sentence_words=12`, `officialese=True`.

Yksittäiset liput yhdistetään profiiliin `or`-periaatteella: esimerkiksi
`--profile virkakieli --max-sentence-words 20` korvaa rajan arvolla `20`,
mutta `--max-sentence-words 0` jättää profiilin oman rajan voimaan.

### Palvelin ja sovellusten tunnukset

| Valinta | Arvot / oletus | Kuvaus |
| --- | --- | --- |
| `--serve` | lippu | Käynnistää paikallisen HTTP-rajapinnan (vain loopback). |
| `--port` | `PORT` (oletus `8377`) | Rajapinnan portti (`0` valitsee vapaan portin). |
| `--token-stdin` | lippu | Lukee kertakäyttöisen tunnuksen `stdin`-virrasta luomatta tunnustiedostoa; ensimmäinen `stdout`-rivi on `{"punakyna": "ready", "port": N}`. |
| `--exit-with-parent` | lippu | Sammuttaa palvelimen, kun `stdin` sulkeutuu. |
| `--enroll-app` | `NIMI` | Luo sovelluskohtaisen tunnuksen (`~/.config/punakyna/tokens/<NIMI>`, oikeudet `0600`). Voimaan heti. |
| `--revoke-app` | `NIMI` | Poistaa sovelluksen tunnuksen. Voimaan heti ilman uudelleenkäynnistystä. |
| `--list-apps` | lippu | Listaa rekisteröidyt sovellukset (mukaan lukien perus-tunnus `default`, jos se on olemassa). |

---

## 2. Pysyvä oma sanalista ja Markdown-maskaus

### Pysyvä oma sanalista (`wordlist.txt`)

Käyttäjän omat erikois- ja brändisanat tallennetaan paikalliseen tiedostoon:

- Polku: `$PUNAKYNA_CONFIG/wordlist.txt` (oletus
  `~/.config/punakyna/wordlist.txt`).
- Muoto: UTF-8, yksi sana rivillä, `#`-alkuiset kommentit ohitetaan.
- Validointi: tyhjät sanat, `#`-alkuiset sanat, rivinvaihdot (`\r`, `\n`) ja
  yli 100 merkin sanat hylätään. Duplikaattitarkistus ja poisto eivät välitä
  kirjainkoosta.
- Tallennus on atominen (väliaikaistiedosto + `os.replace`) eikä käytä verkkoa.
- CLI lataa sanalistan automaattisesti, ellei `--no-user-wordlist`-lippua
  anneta. Lista suodattaa vain `SPELL`- ja `SPELL_UNKNOWN`-sääntöjen osumia.

```sh
punakyna --add-word OmaTuote
punakyna --list-words
punakyna --remove-word OmaTuote
```

### Markdown-maskaus (`punakyna/markdown_mask.py`)

Markdown-maskaus on päällä automaattisesti `.md`- ja `.markdown`-tiedostoille
(ohitettavissa `--no-markdown`-lipulla) ja kytkettävissä muulle syötteelle
`--markdown`-lipulla. Maskeri peittää seuraavat rakenteet:

1. **YAML-alkulohko** (`--- ... ---` tiedoston alussa).
2. **Aidatut koodilohkot** (```` ``` ```` ja `~~~`).
3. **HTML-kommentit** (`<!-- ... -->`).
4. **Automaattiset linkit** (`<https://...>` / `<http://...>`).
5. **Rivin sisäinen koodi** (`` `...` ``).
6. **Alaviitteiden määritykset** (`[^id]: ...` jatkoriveineen) ja **viitteet**
   (`[^id]`).
7. **GFM-taulukoiden erotinrivit** (esim. `| --- | :---: |`).
8. **Markdown-linkkien ja -kuvien URL-osa** — `[näkyvä teksti](https://...)`
   peittää vain suluissa olevan URL:n, joten itse linkkiteksti tarkistetaan.
9. **HTML-tagit** (`<tag ...>` ja `</tag>`).
10. **Paljaat URL:t** (esim. `esimerkki.fi/polku`). Loppuvälimerkkejä
    `.,;:!?` ei peitetä, jotta virkkeen päättävä piste säilyy.

**Miksi merkkisijainnit säilyvät:** jokainen peitetty merkki — lukuun ottamatta
rivinvaihtoa `\n` — korvataan yhdellä ASCII-välilyönnillä (`' '`). Peitetty
teksti on täsmälleen samanpituinen kuin alkuperäinen ja rivinvaihdot pysyvät
paikoillaan, joten kaikki `start`- ja `end`-koodipisteindeksit sekä
rivi-/sarakenumerot täsmäävät alkuperäiseen tiedostoon.

**`filter_masked_suggestions(suggestions, spans)`:** maskauksen jälkeen
peitettyihin alueisiin osuvat havainnot poistetaan. Lisäksi säännöille, jotka
voivat reagoida peitetyn kohdan välittömään reunaan (`TYPO_PAREN_SPACE`,
`TYPO_SPACE_BEFORE_PUNCT`, `TYPO_PUNCT_SPACE`, `PUNCT_COMMA_SPACE`,
`TYPO_DASH_HYPHEN`, `TYPO_QUOTE_MARK` ja `VOIKKO_GC`), käytetään yhden merkin
reunamarginaalia (`pad = 1`), jotta maskattujen välien ja välimerkkien rajalle
ei synny vääriä hälytyksiä.

---

## 3. Paikallinen HTTP-rajapinta

Käynnistä palvelin komennolla `punakyna --serve` (oletusosoite
`http://127.0.0.1:8377`). Kaikki `start`- ja `end`-kentät ovat
Python-koodipisteitä syötetyssä tekstissä.

### Päätepisteet

| Metodi ja polku | Todennus | Vastaus |
| --- | --- | --- |
| `GET /health` | Ei | `200 {"status": "ok", "service": "punakyna"}` |
| `GET /rules` | Ei | `200 {"rules": [{...}, ...]}` — kunkin säännön `id`, `category`, `layer`, `severity`, `default_on`, `source_status`, `sources` ja `summary` |
| `POST /check` | `Bearer` | `200 {"suggestions": [...]}` (+ valinnaiset `stats`, `fixed`, `applied`, `skipped`) |
| `GET /check` | — | `405 {"error": "käytä POST /check"}` |
| `OPTIONS *` | — | `404` (ei CORS-preflight-tukea) |
| `PUT` / `DELETE` / `PATCH` | — | `404` |

### `POST /check` — pyyntökentät

Pakolliset otsakkeet: `Content-Type: application/json`, `Content-Length` sekä
`Authorization: Bearer <tunnus>`.

| Kenttä | Tyyppi / oletus | Rajoitukset / kuvaus |
| --- | --- | --- |
| `text` | `string` (pakollinen) | Enintään `200 000` merkkiä (`MAX_TEXT`). |
| `use_rules` | `bool` (oletus `true`) | Käytä sääntötasoa. |
| `use_spelling` | `bool` (oletus `true`) | Käytä oikeinkirjoitusta. |
| `use_suggest` | `bool` (oletus `true`) | Laske `voikko.suggest()`-ehdotukset (`false` nopeuttaa, mutta pitää `SPELL`/`SPELL_UNKNOWN`-havainnot). |
| `use_parser` | `bool` (oletus `false`) | Kokeellinen jäsentävä taso (`stanza`). |
| `style_profile` | `object \| null` | Tyyliprofiili (`prefer_active`, `officialese`, `narrator`, `reader`, `max_sentence_words`). Oletuksena palvelimelle annettu profiili. |
| `ignore_words` | `string[] \| null` | Enintään `500` sanaa, kukin enintään `100` merkkiä. |
| `ignore_rules` | `string[] \| null` | Enintään `200` sääntö-id:tä, kukin enintään `100` merkkiä. |
| `min_severity` | `string \| null` | `error`, `warning`, `style` tai `info`. |
| `include_stats` | `bool` (oletus `false`) | Lisää vastaukseen `stats`-olion (`text_stats`). |
| `include_fixed` | `bool` (oletus `false`) | Lisää vastaukseen kentät `fixed`, `applied` ja `skipped` (`apply_fixes`). |

Esimerkki:

```sh
TOKEN=$(cat ~/.config/punakyna/token)
curl -s http://127.0.0.1:8377/check \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text": "Me olen likaisia.", "include_stats": true, "include_fixed": true}'
```

### Vastausmuoto ja tilastokentät

Jokainen `suggestions`-alkio sisältää kentät `rule`, `category`, `severity`,
`start`, `end`, `message` ja `replacements`.

Kielioppiosumissa (`VOIKKO_GC`) `replacements` on täytetty vain, kun korjaus
on mekaanisesti yksiselitteinen: iso alkukirjain (`tämä` → `Tämä`),
ylimääräinen väli tai pilkku, toistuva sana ja virkkeen loppuun jäänyt
sidesana silloin kun sitä edeltää pilkku, sana tai numero (`Osta maitoa, ja.` →
`Osta maitoa.`, `Minä menen ja.` → `Minä menen.`).
Muut kielioppikoodit
(verbimuoto, kieltoverbi, rakenneheuristiikat) antavat vain selityksen.
URL-, sähköposti- ja polkutunnisteen kirjainkotoa ei ehdoteta korjattavaksi,
koska se rikkoisi tunnisteen.

Kun `include_stats` on `true` (tai CLI:ssä `--stats`), `stats`-olio sisältää
kentät: `chars`, `chars_no_spaces`, `words`, `unique_words`,
`type_token_ratio`, `sentences`, `paragraphs`, `avg_words_per_sentence`,
`max_sentence_words`, `long_sentences_gt15`, `long_sentences_gt22`,
`long_sentence_pct_gt15`, `avg_word_len`, `long_words_gt12`,
`long_word_pct_gt12`, `lix`, `reading_time_sec`, `total_suggestions`,
`counts_by_severity` ja `counts_by_rule`.

### Rajoitukset ja HTTP-virhekoodit

- Pyynnön enimmäiskoko: `1 MB` (`1 048 576` tavua).
- Tekstin enimmäispituus: `200 000` merkkiä (oletus).
- `ignore_words`: enintään `500` sanaa (alkio `≤ 100` merkkiä);
  `ignore_rules`: enintään `200` (alkio `≤ 100` merkkiä).
- Rungon luvun aikakatkaisu: `30 s`.
- Samanaikaiset tarkistukset: oletuksena `4` (`DEFAULT_MAX_WORKERS`), muut
  jonottavat.
- Aktiiviset yhteydet: `32` (`MAX_CONNECTIONS`, jonopituus `32`). Ylimenevät
  yhteydet saavat heti `503 Service Unavailable`.

Yleiset virhekoodit: `400` (virheellinen JSON, kenttä tai jäsentimen virhe),
`401` (puuttuva/virheellinen Bearer-tunnus), `403` (virheellinen `Host` tai
sallimaton `Origin`), `404` (tuntematon polku tai `OPTIONS`), `405` (`GET /check`),
`411` (`Content-Length` puuttuu), `413` (runko yli `1 MB` tai teksti yli
`200 000` merkkiä), `415` (väärä `Content-Type`), `500` (moottorivirhe),
`503` (palvelin kuormitettu).

### Turvamalli

- **Vain loopback:** palvelin hyväksyy sidonnan vain osoitteisiin `127.0.0.1`,
  `localhost` ja `::1` (`serve()` kuuntelee oletuksena `127.0.0.1`).
- **Bearer-todennus:** `POST /check` vaatii tunnuksen tiedostosta
  `~/.config/punakyna/token` (oikeudet `0600`) tai sovelluskohtaisen tunnuksen
  hakemistosta `~/.config/punakyna/tokens/<sovellus>` (oikeudet `0600`).
  Tunnustiedostojen validointi hylkää symboliset linkit, muut kuin
  `0600`-oikeudet ja alle 32 merkin tunnukset. `--token-stdin`-tilassa vain
  `stdin`-virrasta luettu kertatunnus kelpaa eikä tiedostoa luoda.
- **DNS-rebinding- ja Origin-torjunta:** `Host`-otsakkeen on oltava loopback
  (valinnaisella portilla `1–65535`); tuntematon `Origin` palauttaa `403`.
- **Ei CORS-tukea:** vastaukset eivät sisällä `Access-Control-Allow-Origin`-
  otsaketta ja `OPTIONS` palauttaa `404`. `Content-Type: application/json`
  estää selaimen cross-origin *simple request* -pyynnöt.
- **Otsakkeet ja lokitus:** vastaukset sisältävät otsakkeet
  `X-Content-Type-Options: nosniff` ja `X-Frame-Options: DENY`. Palvelin ei
  lokita käyttäjän tekstisisältöä.

---

## 4. Sovittimet lyhyesti

### Python-asiakas (`punakyna/client.py`)

Pelkällä standardikirjastolla toimiva apukirjasto loopback-rajapinnalle (ei
käytä välityspalvelimia eikä seuraa uudelleenohjauksia; sallii vain
loopback-osoitteet):

- `read_token(path=TOKEN_PATH)` — lukee/luo tunnuksen samoilla
  turvatarkistuksilla kuin palvelin.
- `check(text, port=8377, host='127.0.0.1', token=None, use_rules=True,
  use_spelling=True, timeout=30, style_profile=None, ignore_words=None,
  ignore_rules=None, min_severity=None, include_stats=False,
  include_fixed=False, app=None, use_suggest=True)` — palauttaa ehdotuslistan, tai koko JSON-vastauksen jos
  `include_stats` tai `include_fixed` on tosi.
- `rules(port=8377, host='127.0.0.1', timeout=10)` — palauttaa sääntölistan
  (`GET /rules`).

### Selainsovitin (`adapters/browser/native_host.py`)

Selainlaajennos ei puhu HTTP:tä paikalliselle rajapinnalle, vaan käyttää
*native messaging* -kanavaa (`4`-tavuinen little-endian-pituus + UTF-8 JSON,
enimmäisviestikoko `2 MB`). Bearer-tunnus pysyy isäntäprosessissa.

Tuetut toiminnot (`action`, oletus `"check"`):

- `check`: samat valinnaiset kentät kuin `POST /check`-pyynnössä (`text`,
  `use_rules`, `use_spelling`, `style_profile`, `ignore_words`, `ignore_rules`,
  `min_severity`, `include_stats`, `include_fixed`).
- `rules` → `{"rules": [...]}`
- `list_words` → `{"words": [...]}`
- `add_word` (`"word": "..."`) → `{"added": bool, "word": "..."}`
- `remove_word` (`"word": "..."`) → `{"removed": bool, "word": "..."}`

Virhetilanteessa vastaus on `{"error": "..."}` ilman tekstikatkelmia.

### LibreOffice-lisäosa (`adapters/libreoffice/xproofreader/`)

- Käyttää oletuksena mukana pakattua paikallista moottoria LibreOfficen omassa
  Pythonissa. Ympäristömuuttujalla `PUNAKYNA_LO_MODE` voi valita `auto`
  (oletus: paikallinen → palvelin → ohje), `local` tai `server`.
- Palvelintilassa portti luetaan muuttujasta `PUNAKYNA_PORT` (oletus `8377`) ja
  asetushakemisto muuttujasta `PUNAKYNA_CONFIG` (oletus `~/.config/punakyna`).
  Tunnus haetaan ensin tiedostosta `tokens/libreoffice`, sitten `token`.
- Lähettää käyttäjän oman sanalistan `ignore_words`-kentässä (enintään `500`
  sanaa, `≤ 100` merkkiä) ja tiputtaa `ignore_words` / `officialese` -kentät
  pois HTTP `400` -paluupolulla yhteensopivuuden vuoksi vanhemman palvelimen
  kanssa. Merkkisijainnit muunnetaan LibreOfficen UTF-16-yksiköiksi.
- Tyyliasetusikkuna (`Punakynä: tyylivinkit`) tukee pikavalintoja
  `standard`, `writing`, `virkakieli`, `selkokieli` ja `Mukautettu` sekä
  yksittäisiä asetuksia `prefer_active`, `officialese`, `max_sentence_words`
  (`0–200`), `narrator` (`any`/`mina`/`me`) ja `reader` (`any`/`sina`/`te`).

---

## 5. Virhekoodit ja putkitus

- **`0`**: tarkistus onnistui (eikä `--fail-on`-kynnys ylittynyt), listaus- tai
  hallintakomento onnistui, tai `--add-word` suoritettiin.
- **`1`**: `--fail-on`-tasoa vastaava tai vakavampi havainto löytyi, tai
  `--remove-word` / `--revoke-app` ei löytänyt kohdetta.
- **`2`**: komentorivivirhe (`argparse`), esimerkiksi tyhjä `stdin`
  `--token-stdin`-valinnan kanssa.
- **`BrokenPipeError`**: jos tuloste putkitetaan aikaisin sulkeutuvaan
  komentoon (esim. `punakyna teksti.txt | head -n 10`), CLI pyydystää
  `BrokenPipeError`-poikkeuksen ja poistuu siististi paluuarvolla `0`.
