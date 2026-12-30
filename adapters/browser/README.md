# Selainsovitin: native messaging (valittu arkkitehtuuri)

## Päätös ja perustelut

Selainlaajennos ei puhu HTTP:tä paikalliselle rajapinnalle. Vaihtoehdot olivat:

a) **Native messaging (valittu)**: selain käynnistää paikallisen
   isäntäprosessin (native_host.py) ja puhuu stdio-kehystettyä JSON:ia.
   - Ei CORS-/Origin-ongelmia ollenkaan (ei HTTP:ta selaimesta).
   - Bearer-tunnus pysyy isäntäprosessissa - ei koskaan selaimen JS:ään,
     josta se voisi vuotaa sivustoille.
   - Enrollment (VAIN selainkanavalle): manifestin
     allowed_origins/allowed_extensions listaa tasan ne laajennukset,
     jotka saavat käynnistää isännän. Selain itse valvoo listaa.
     Peruutus = manifestin poisto. HUOM: tämä EI ratkaise rajapinnan
     yleistä sovelluskohtaista valtuutusta - ks. docs/threat-model.md.
   - Palautettavissa kokonaan: ei asennusta järjestelmään, vain yksi
     JSON-tiedosto käyttäjän selainprofiiliin.

b) Tarkka-Origin CORS + todennettu enrollment HTTP-rajapinnassa:
   vaatii uuden enrollment-protokollan rakentamista ja jättää HTTP-pinnan
   selaimelle; laajempi hyökkäyspinta ilman lisähyötyä.

## Manifestin sijainnit (käyttäjätaso, ei pääkäyttäjää)

- Chrome macOS: `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/fi.punakyna.host.json`
- Chromium macOS: `~/Library/Application Support/Chromium/NativeMessagingHosts/fi.punakyna.host.json`
- Firefox macOS: `~/Library/Application Support/Mozilla/NativeMessagingHosts/fi.punakyna.host.json`
- Chrome Linux: `~/.config/google-chrome/NativeMessagingHosts/`
- Chromium Linux: `~/.config/chromium/NativeMessagingHosts/`
- Firefox Linux: `~/.mozilla/native-messaging-hosts/`

## Selainkohtaiset manifestiavaimet

Tiedosto `fi.punakyna.host.json` on vain malli. Todellisessa asennuksessa
selaimelle sallitaan vain sen oma avain (toisen selaimen avain hylätään
tuntemattomana kenttänä):

- **Chrome / Chromium**: vain `allowed_origins` muodossa
  `["chrome-extension://<32-merkkinen-a-p-tunnus>/"]` — EI `allowed_extensions`-avainta.
- **Firefox**: vain `allowed_extensions` muodossa
  `["punakyna@esimerkki.invalid"]` (tai `{UUID}`) — EI `allowed_origins`-avainta.

Manifestissa `path` osoittaa absoluuttisena polkuna suoritettavaan
`native_host.py`-tiedostoon.

## Asennus ja käyttöönotto (`install_manifest.py`)

1. Varmista, että isäntäskripti on suoritettava (repo asettaa tämän valmiiksi):
   ```sh
   chmod +x adapters/browser/native_host.py
   ```

2. Luo sovelluskohtainen tunnus API-palvelinta varten ja anna sen nimi
   `PUNAKYNA_APP`-ympäristömuuttujassa (ilman muuttujaa `native_host.py`
   käyttää perustunnusta taaksepäin yhteensopivasti):
   ```sh
   python -m punakyna --enroll-app selain
   ```

3. Esikatsele manifesti (`install_manifest.py` ei kirjoita levylle ilman
   `--install`-lippua):
   ```sh
   # Chrome / Chromium (32 pientä merkkiä väliltä a-p)
   python3 adapters/browser/install_manifest.py \
     --browser chrome \
     --id abcdefghijklmnopabcdefghijklmnop

   # Firefox (sähköpostimuotoinen tunnus tai {UUID})
   python3 adapters/browser/install_manifest.py \
     --browser firefox \
     --id punakyna@esimerkki.invalid
   ```

4. Kun hyväksyt rekisteröinnin, kirjoita manifesti profiilihakemistoon
   `--install`-lipulla:
   ```sh
   python3 adapters/browser/install_manifest.py \
     --browser chrome \
     --id abcdefghijklmnopabcdefghijklmnop \
     --install
   ```

   Muut liput:
   - `--host-path POLKU`: oma polku `native_host.py`-skriptiin (oletus: viereinen tiedosto, ratkaistaan absoluuttiseksi ja olemassaolo tarkistetaan).
   - `--target-dir HAKEMISTO`: kirjoitushakemiston ohitus (testaus / mukautettu profiili).
   - `--force`: salli olemassa olevan `fi.punakyna.host.json`-tiedoston ylikirjoittaminen.

   Peruutus: poista `<target-dir>/fi.punakyna.host.json`.

## Protokollaviestit (`native_host.py`)

Oletustoiminto (ilman `action`-kenttää tai `"action": "check"`):
```json
{"text": "...", "use_rules": true, "use_spelling": true,
 "style_profile": {"prefer_active": true, "max_sentence_words": 15},
 "ignore_words": ["Brändisana"], "ignore_rules": ["STYLE_SENTENCE_LENGTH"],
 "min_severity": "warning", "include_stats": true, "include_fixed": false}
```
Palauttaa `{"suggestions": [...]}` tai koko API-vastauksen, kun
`include_stats` tai `include_fixed` on `true`.

Muut toiminnot:
- `{"action": "rules"}` → `{"rules": [...]}` (paikallinen `GET /rules`)
- `{"action": "list_words"}` → `{"words": [...]}` (paikallinen `wordlist.txt`)
- `{"action": "add_word", "word": "..."}` → `{"added": bool, "word": "..."}`
- `{"action": "remove_word", "word": "..."}` → `{"removed": bool, "word": "..."}`

Virhetilanteessa vastaus on `{"error": "..."}` ilman tekstikatkelmia tai
tracebackeja.
