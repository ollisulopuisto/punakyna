# TODO

## 2027-01-02: audit recent work, expand `PERFECT_PASSIVE_PARTICIPLE` (+3 verbs) & clean branches

- Done (`punakyna/rules.py`, `tests/test_perfect_passive_participle.py`, `CHANGELOG.md`,
  `ROADMAP.md`): expanded `_INTRANSITIVE_NUT` (119 → **122** Voikko-verified intransitive
  verbs: `hiihtää`, `liikkua`, `pyöriä`, VISK §1292/§530) and ticked the already-implemented
  v0.4.1 API hardening item (`tests/test_api_hardening.py`) in `ROADMAP.md`.
- Dropped 13 defective unpushed local commits from `main` (broken `ruff` `F821`, leftover
  debug `print()`, false positives on clean Finnish and the `wikiedits` dev split, dead
  uncalled `_is_rate_limited`, and a broken `eval/tdt_corpus.py` duplicating `eval/clean_tdt.py`).
- Next: valid-word errors (`form`, test 2/78), held-out evaluation (`ROADMAP.md` 1), i18n
  (`ROADMAP.md` 7), and manual F7/underline check in macOS LibreOffice.

## 2027-01-01: kielioppiosumien korjausehdotukset

- Tehty (`punakyna/autofix.py`, `tests/test_autofix.py`): libvoikko antaa korjauksen
  koodeille 2, 3, 7 ja 8, mutta ei koodille 16 — virkkeen loppuun jäänyt sidesana
  poistetaan nyt ehdotuksella, joka kattaa myös edeltävän pilkun (`Osta maitoa, ja.` →
  `Osta maitoa.`). Sana tai numero edessä riittää myös (`Minä menen ja.` → `Minä menen.`);
  muun välimerkin perässä osuma jää selitykseksi, koska pelkkä sidesanan poisto jättäisi
  välimerkin roikkumaan (`Tämä on loppu. Ja.` → `Tämä on loppu..`). Koodeille 2, 3, 7 ja 8
  on varakorjaus siltä varalta, ettei libvoikko ehdota mitään.
- Tehty: tunnisteen (URL, sähköposti, polku) kirjainkotoa ei ehdoteta korjattavaksi
  (koodit 6 ja 7) — lauseen alussa oleva `https://...` sai ennen ehdotuksen
  `Https://...`. Löydöksen poistaminen kokonaan tuli PR #100:ssä; tämä koskee vain
  korjausehdotusta.
- Ei muutettu: koodit 13–15 (verbimuoto, kieltoverbi) ja 17–18 (rakenneheuristiikat)
  antavat edelleen vain selityksen, koska korjaus ei ole yksiselitteinen.
- Seuraavaksi: F7/alleviivaus Macin LibreOfficessa käyttäjän koneessa (ennallaan).

## 2027-01-01: LibreOffice-laajennus toimii suoraan asennuksesta

- Tehty (`tests/test_lo_out_of_box.py`): Extension Managerin kuvaus ei enää käskettänyt
  palvelinta/tunnusta; paketoidun moottorin virheviesti neuvoo asentamaan tuoreimman OXT:n
  (ei brew/Voikko-ohjetta); CI:n isäntätesti ajaa auto-tilassa ilman ympäristömuuttujia;
  README:n asennusohje on kaksi vaihetta, siivous vain päivitysosiolle.
- Ainoa sallittu käyttäjäaskel: tekstin kieli on suomi (esim. suomenkielinen asiakirja).
- Seuraavaksi: F7/alleviivaus Macin LibreOfficessa käyttäjän koneessa.

## 2026-12-31 (0.1.33): automaattinen julkaisu, LibreOffice-päivitykset & dev-osan löydöt

- Tehty:
  - `.github/workflows/release.yml` + `scripts/release.py`: versionvaihdon yhdistäminen testaa, rakentaa (sovellus ja `.oxt`), julkaisee ja päivittää LibreOfficen syötteen. Tagit eivät enää käynnistä toista rakennusta.
  - `Sielllä`/`Itävalllan` → `SPELL`; pronomini `sillä` ei enää laukaise `PUNCT_COMMA_RINNASTUS`-sääntöä; `esimerkiksi mm` = millimetri; `--ignore-words`-ohje.
  - Dev-osan korjaus-F0.5 48,6 → 51,3 % (ei erillinen näyte; test-osaa ei ajettu uudelleen).
- Seuraavaksi: olemassa olevaksi sanaksi osuvat virheet (`form`, test 2/78), VOIKKO_GC:n väärät hälytykset ja F7/alleviivaus Macin LibreOfficessa käsin.

## 2026-12-31 (PR #93–#95): arviointi aidoilla virheillä & Bolt

- Tehty:
  - **Roadmap #1, osittain (`eval/wikiedits.py`, `eval/score_wikiedits.py`, PR #95):** aineisto ihmisten tekemistä kielikorjauksista suomenkielisessä Wikipediassa. Test-osa (628 lausetta): korjauksen tarkkuus 51,7 %, saanti 43,4 %, F0.5 49,8 % (pelkkä Voikko 39,8 %). Rajoitteet: `eval/RESULTS.md`.
  - **`eval/evaluate.py`:** laskee nyt myös `warning`-osumat; aiemmat "0/41" -luvut koskivat vain error- ja style-tasoa (nyt 3/41, kaikki aineiston omia puutteita).
  - **Bolt (PR #93, #94):** `text_stats()` noin −30 % ja `render_html_report()` noin −12 % CPU-aikaa.
- Sääntöjä saa virittää vain dev-osalla; test-osaa ei käytetä virittämiseen.

## 2026-12-31 (PR #92, Wave 14 + PR #81–#91 katselmointikorjaukset)

- Tehty haaraan `feat/content-wave14-rules` (`--base main`, PR-pino #80–#91 yhdistetty `main`:iin `49b6cc1`):
  - **Katselmointikorjaukset (`tests/test_review_followups_92.py`):**
    - `#81` (`CHANGELOG.md`): poistettu duplikaattirivi #80:n `import pytest`:stä ja korjattu `24/24` → `22/22`.
    - `#82` (`ci.yml`): `fetch-depth: 0`, jotta pariteettitestit ajetaan CI:ssä.
    - `#83`: `kokopäivä` tarkistettu Kotus 2024:sta (ei hakusana; `kokopäivän → koko päivän` pidetty).
    - `#84` (`pipeline.py`): dokumentoitu `use_shared_cache`-portti, `Token.UNKNOWN (4)` -vastaavuus ja ei-sanojen `lower`-käytös.
    - `#85` (`rules.py`, `test_batch9_rules.py`): poistettu `('yli', 'päätään') → 'ylipäätään'` (kirjaimellinen *"vesi nousi yli päätään"*).
    - `#87` (`api.py`): `--no-default-token`-ilmoitus neuvoo `--enroll-app <nimi>`-komennon.
    - `#88` (`macos-app.yml`, `build_app.py`): `corresponding-sources` epäonnistuu puuttuviin tiedostoihin; `_list_staged_dylibs()` suodattaa vain `.dylib`-tiedostot.
    - `#89` (`kotus.py`): `MAX_KOTUS_BYTES = 64 MiB` -latausraja ennen SHA-256-tarkistusta.
    - `#90` (`cli.py`, `pipeline.py`): `--ignore-words` koskee nyt myös `COMPOUND_KOTUS_*`-osumia; julkiset `merge_suggestion_spans`/`overlaps_any`.
    - `#91`: `suomenkielioppi`/`suomenkielinen`-suojatesti (`drag show` on auki Kotus 2024:ssa).
  - **Wave 14 (`tests/test_content_wave14.py`, `tests/test_style_wave14.py`):**
    - `TYPO_SANAPARI`: `_SANAPARI_APART` 153 → **198** (**100 %** yksiselitteisistä Kotus 2024 -erilleen kirjoitettavista pareista, jotka Voikko hyväksyy yhteen; vain 8 `~`-kaksoismuotoa jäljellä), `_SANAPARI_JOIN` 17 → **16**.
    - `PERFECT_PASSIVE_PARTICIPLE`: `_INTRANSITIVE_NUT` 104 → **119** (+15).
    - `STYLE_PLEONASM`: 6 → **21** (+15).
    - `STYLE_OFFICIALESE`: `_SUORITTAA_VERB` 33 → **49** (+16 paria / 99 avainta), `_LIGHT_VERB_NOUN` 28 → **42** (+14 paria / 84 avainta), `_IDIOMATIC_TOIMESTA_VERBS` 4 → **6** (`erota`, `luopua`).
    - Wikipedia-sweep (50 068 sanaa, `standard`): `TYPO_SANAPARI` 0, `PERFECT_PASSIVE_PARTICIPLE` 0, `STYLE_PLEONASM` 0 osumaa.
- Seuraavaksi: laajempi held-out-arviointiaineisto (`ROADMAP.md` 1), syntaksin/pilkkusääntöjen lisäkattavuus (`docs/grammar-inventory.md`) tai neurotaso (`ROADMAP.md` 2).

## 2026-12-31 (PR #91, Wave 13): `TYPO_SANAPARI` (+53), `PERFECT_PASSIVE_PARTICIPLE` (+14), `STYLE_OFFICIALESE` (+22) & `"siinä missä"`

- Tehty haaraan `feat/content-wave13-rules` (pinottu PR #90:n päälle):
  - **`TYPO_SANAPARI` (`punakyna/rules.py`, `tests/test_content_wave13.py`):** `_SANAPARI_APART` 100 → **153** (+14 Kotus 2024 -varmistettua sanaparia ilman `~`-variantteja ja +39 kielten nimeä, esim. `suomenkieli`, `englanninkieli`).
  - **`PERFECT_PASSIVE_PARTICIPLE` (`punakyna/rules.py`, `tests/test_content_wave13.py`):** `_INTRANSITIVE_NUT` 90 → **104** (+14 Voikko-varmistettua intransitiiviverbiä).
  - **`PUNCT_COMMA_RELATIVE` (`punakyna/rules.py`):** korjattu `"siinä missä"` -väärä hälytys.
  - **`STYLE_OFFICIALESE` (`punakyna/style.py`, `tests/test_style_wave13.py`):** +22 uutta paria (44 muotoa: +11 `suorittaa` + verbinimi, +11 kevytverbi `tehdä`/`antaa`/`asettaa`); `antaa todistus` → `todistaa` ohitettu ja suojattu merkityseron vuoksi.
  - **Testi (`tests/test_kotus_cli_and_nosuggest.py`):** vaihdettu synteettisen Kotus-testin esimerkki `englanninkieli` (nyt oletuksena kiinni `TYPO_SANAPARI`:lla) muotoon `albaniankieli`.
  - **Wikipedia-sweep (12 artikkelia / 50 068 sanaa):** `TYPO_SANAPARI` 0 osumaa, `PERFECT_PASSIVE_PARTICIPLE` 0 osumaa, `PUNCT_COMMA_RELATIVE` 7/7 tosia osumia (0 väärää hälytystä).
- Seuraavaksi: jäljellä 45 harvinaisempaa Kotus 2024 -kieliyhdistelmää, `STYLE_PLEONASM`-laajennukset, tai laajempi held-out-arviointiaineisto (`ROADMAP.md` 1).

## 2026-12-31 (PR #90): `--kotus`/`--no-suggest`, kielteiset alistuskonjunktiot & `PunakynaSpellServer.swift`

- Tehty haaraan `feat/kotus-cli-nosuggest-and-syntax` (pinottu PR #89:n päälle):
  - **CLI/API/client (`punakyna/cli.py`, `punakyna/api.py`, `punakyna/client.py`, `tests/test_kotus_cli_and_nosuggest.py`):** `--kotus`, `--kotus-splits`, `--kotus-dir`, `--no-suggest` sekä validoitu API/client `use_suggest`.
  - **Roadmap #4 pilkkulaajennukset (`punakyna/rules.py`, `tests/test_comma_wave12.py`):** +30 yksiselitteistä kielteistä alistuskonjunktiota (`ettei`/`jottei`/`vaikkei`/`koskei`/`ellei`/`jollei`), +4 homografiasuojattua `kosken`-muotoa (`_is_koskei_conneg()`), +2 relatiivipronominimuotoa (`jona`, `joksi`). Wikipedia-sweep (50 068 sanaa): 0 väärää hälytystä uusista muodoista.
  - **`PunakynaSpellServer.swift` (`tests/test_macos_spellserver.py`):** oikea loopback-HTTP-asiakas, `OffsetMap` (UTF-16 ↔ Unicode scalar), `TokenStore` (`0o600`/`O_NOFOLLOW`), ohjausesto ja oikeat `NSSpellServerDelegate`-metodit (Swift 6.1.2 `-warnings-as-errors` läpi, 11 live-testiä läpi).
  - Korjattu `tests/test_repetition_style.py`: `>= 79` / `>= 75`.
- Seuraavaksi: käyttäjä voi yhdistää PR-pinon (#80–#90) ja testata macOS-osat (allekirjoitus/notarisointi, Spelling-paneeli, selainlaajennoksen asennus) myöhemmin.

## 2026-12-31 (Roadmap #3): Kotus *Nykysuomen sanalista 2024* (CC BY 4.0) -tuonti & yhdyssanaprototyyppi

- Tehty haaraan `feat/kotus-compound-prototype` (pinottu PR #88:n päälle; ei kolmannen osapuolen dataa repoon):
  - **`punakyna/kotus.py` & `scripts/import_kotus.py`:** lataa ja indeksoi Kotuksen sanalistan (`104 261` hakusanaa, `297` erilleen kirjoitettavaa paria, `113` Voikon virheellisesti hyväksymää yhteenkirjoitusta) SHA-256-tarkistuksella ja `ATTRIBUTION.txt`-viitteellä hakemistoon `$PUNAKYNA_DATA/kotus` tai `~/.cache/punakyna/kotus` (estää oletuksena kirjoituksen git-repon sisään).
  - **Protokolla/tarkkuus:** `eval/smoke_clean.jsonl` `0/41` (molemmat tilat); 12 `fi.wikipedia`-artikkelia (50 068 sanaa): `COMPOUND_KOTUS_APART` **1/1 tosi osuma** (`niinkuin` → `niin kuin`), **0 väärää hälytystä**; `COMPOUND_KOTUS_JOIN` (`--include-splits`) 14 osumaa (esim. `Kaupungin osa`, mutta myös `Lapuan liike` → pidettävä opt-in-tilassa).
  - Yksikkötestit: `tests/test_kotus_compounds.py` (8 testiä synteettisellä testidatalla, ei verkkoa).
- Seuraavaksi: kytke halutessasi `--kotus` CLI:hin tai arvioi `COMPOUND_KOTUS_APART`-sääntöjen yhdistämistä oletusputkeen laajemmalla korpuksella; tai siirry **Roadmap #4**:ään (pilkku-/syntaksisäännöt).

## 2026-12-30 (wave 11): selainlaajennoksen parannukset & `ignore_words`-pikapolku

- Tehty 2 rinnakkaisen aliohjelma-agentin avulla (`feat/wave11-bolt10-suggest-and-batch10`, pinottu PR #85:n päälle):
  - **Selainlaajennos (`adapters/browser/extension/background.js`, `tests/test_browser_adapter.py`):** näyttää korjausehdotukset (`→ ...`, enintään 3) ja `Pitkät (>15): X` -tilaston yhteenvetopaneelissa (`textContent`, ei `innerHTML`:ää; `node`-DOM- ja XSS-testi).
  - **`ignore_words`-pikapolku (`punakyna/pipeline.py`, `tests/test_pipeline_ignore_fastpath.py`):** ohittaa `voikko.spell()`- ja `voikko.suggest()`-kutsut ohitetuille sanoille (myös generaattoreilla) ja estää ohitettujen `SPELL`/`SPELL_UNKNOWN`-välien piilottamasta päällekkäisiä `VOIKKO_GC`- tai tyylihavaintoja.
- Seuraavaksi: odota PR #80–#86 yhdistämistä; harkitse laajempaa held-out-arviointiaineistoa (`ROADMAP.md` 1) ja macOS `Punakynä.app` -kytkentöjä (`ROADMAP.md` 5).

## 2026-12-30 (wave 9–10): Bolt #9, tilastosiru, `client.py`-kovennus, suodatinnollaus & erä 9

- **Wave 9 (PR #84):** Bolt #9 `_fast_tokenize_sentence()` (`tok_readme` `−47,9 %`, `tok_dirty` `−61,1 %`, `check_readme_warm` `−16,5 %`, pariteetti `3ca0443`), HTML-raportin `Pitkät virkkeet (>15)` -siru, `docs/cli-and-api.md`-synkronointi sekä `virkakieli` Wikipedia-sweep (50 068 sanaa, 0 väärää hälytystä).
- **Wave 10 (`feat/batch9-client-hardening-and-ux`, pinottu PR #84:n päälle):**
  - **Erä 9 (`tests/test_batch9_rules.py`):** `_SANAPARI_JOIN` 5 → **17**, `_SANAPARI_APART` 86 → **100**, `PERFECT_PASSIVE_PARTICIPLE` 78 → **90** (kaikki Voikko- ja Kotus-varmennettuja).
  - **`punakyna/client.py` (`tests/test_client_hardening.py`):** 4 MiB lukuraja (`_read_json()`) sekä IPv6 `::1` hakasulkumuotoilu (`_base_url()`).
  - **HTML-muokkain (`punakyna/report.py`):** `#pk-filter-count` (`Näytetään X / Y havaintoa`) ja `#pk-no-matches` + **Näytä kaikki** (`#pk-reset-filters`).
- Seuraavaksi: katso `voikko.suggest()` kylmäkäynnistyspullonkaula (~1,7 s `README.md`:ssä ~220 vierassanalle) sekä laajempi held-out-arviointiaineisto (`ROADMAP.md` 1).

## 2026-12-30 (wave 8): erä 8 -säännöt, HTML-työpenkin diff/**Hyväksy näkyvät**, pitkien virkkeiden tilastot & `wiki_sweep.py`

- Tehty haaraan `feat/batch8-workbench-diff-and-stats` (pinottu wave 7:n päälle):
  - **Erä 8 (`punakyna/rules.py`, `punakyna/registry.py`, `docs/coverage-map.md`, `tests/test_batch8_rules.py`):** korjattu `_NUM_HY_HINT`-puute `'sien'` (`3 bittisien` → `3-bittisien`), laajennettu `PERFECT_PASSIVE_PARTICIPLE` (60 → **78** Voikko-todennettua intransitiiviverbiä, +18) ja `TYPO_SANAPARI` (62 → **86** Kotus-sanaparia, +24).
  - **HTML-työpenkki (`punakyna/report.py`, `tests/test_report_workbench.py`):** kaksisuuntainen `<mark>` ↔ `.issue` -klikkausnavigointi, **Hyväksy näkyvät** (`#pk-accept-visible`) ja koodipisteturvallinen inline diff (**Vertaa muutoksia**, `<del>`/`<ins>`, ei `innerHTML`:ää); lisäksi pitkien virkkeiden luettavuustilasto `.stats`-palkkiin.
  - **Tilastot & Wikipedia-sweep (`punakyna/stats.py`, `scripts/wiki_sweep.py`, `tests/test_stats_wave8.py`):** lisätty `long_sentences_gt15`, `long_sentences_gt22` ja `long_sentence_pct_gt15` (`text_stats()` / `format_stats()`); `scripts/wiki_sweep.py`:hyn `--json`, `--profile` ja `--samples`. 12 artikkelin (50 068 sanaa) ajo: 1/1 tosi osuma (`3,5 litraisella` → `3,5-litraisella`), 0 väärää hälytystä.
- Seuraavaksi: odota PR #80/#81 yhdistämistä; laajempi held-out-arviointiaineisto (`ROADMAP.md` 1) ja mahdolliset suorituskykyparannukset (Bolt #9).

## 2026-12-30 (wave 7): sovitinpariteetti (`detect_repetition`), HTML-muokkaimen suodattimet/haku & Bolt #8

- Tehty 3 rinnakkaisen aliohjelma-agentin avulla (`feat/adapter-parity-batch8-bolt8`, pinottu PR #81:n päälle):
  - **Sovitinpariteetti (`adapters/browser/native_host.py`, `adapters/libreoffice/xproofreader/punakyna_style_settings.py`):** lisätty `detect_repetition` (`STYLE_REPETITION`) sekä selaimen native-isännän validointiin että LibreOfficen tyyliasetusdialogiin (ei päällekkäisiä widgettejä; `tests/test_browser_adapter.py`, `tests/test_lo_features.py`).
  - **HTML-muokkaimen suodattimet & haku (`punakyna/report.py`, `tests/test_report_workbench.py`):** yleisyysjärjestetty sääntövalikko (`#pk-rule-filter`), live-teksti-haku (`#pk-search`, `/` ja `Escape`), sekä näppäinoikotievinkki (`.wb-shortcuts`). AND-yhdistelmä vakavuus-, sääntö- ja hakusuodattimille (`.issue` + `<mark>`).
  - **⚡ Bolt #8 (`punakyna/rules.py`, `tests/test_rules_perf.py`):** ankkuroitu `_check_fulltext_typo()`-skannerit `str.find()`-pohjaisiksi ja tiukennettu `check_typography()`-portteja. 11-kierroksinen lomitettu A/B: `_check_fulltext_typo(README.md)` `−71,6 %` (`3,53×`), `TODO.md` `−61,5 %` (`2,60×`), `dirty_20p` `−47,0 %` (`1,89×`), `check_typography(README.md)` `−23,6 %` (`1,31×`), `check_text(README.md)` `−8,0 %` (`1,09×`). 100 % pariteetti.
- Seuraavaksi: odota PR #80/#81 yhdistämistä; korjaa halutessasi `_NUM_HY_HINT`-puute `'sien'` (esim. `3 bittisien`) omana testattuna muutoksenaan; laajempi held-out-arviointiaineisto (`ROADMAP.md` 1).

## 2026-12-30 (wave 6): `STYLE_REPETITION` (79 sääntöä), CLI-parannukset, dokumentaatiosynkronointi & Bolt #7

- Tehty 3 rinnakkaisen aliohjelma-agentin avulla (`feat/repetition-cli-and-bolt7`, pinottu PR #80:n päälle):
  - **`STYLE_REPETITION` (`punakyna/style.py`, `punakyna/pipeline.py`, `tests/test_repetition_style.py`):** opt-in (`detect_repetition=True`), **78 → 79 sääntöä** (`75 verified`, `0 chapter`, `4 engine`). Liputtaa saman kappaleen 3+ peräkkäistä samalla sisältösanalla alkavaa virkettä (56 stopwordia, lainaus/koodi-eristys, kielioppi voittaa).
  - **CLI & docs (`punakyna/cli.py`, `docs/style-advice.md`, `docs/cli-and-api.md`, `tests/test_cli_wave6.py`):** `-V`/`--version`, `--only-rules`, `--detect-repetition`; päivitetty vanhentunut LibreOffice-profiilimaininta ja HTML-muokkaimen dokumentaatio.
  - **⚡ Bolt #7 (`punakyna/markdown_mask.py`, `tests/test_mask_perf.py`):** `_scan_inline_code()` uusittu C-tason `str.find`- ja `_RE_BACKTICK_RUN`-pohjaiseksi O(n)-skanneriksi. `scripts/bench.py --rounds 7`: `backtick_runs_100k` `−26,2 %` (`1,35×`), `TODO.md` `−15,4 %`, `README.md` `−9,5 %`, `unclosed_runs_100k` `−78,4 %` (`4,62×`). 100 % tavutarkka pariteetti 24/24 repo-Markdown-tiedostolla.
  - Korjattu puuttuva `import pytest` tiedostossa `tests/test_report_workbench.py`.
- Seuraavaksi: odota PR #80:n yhdistämistä, jonka jälkeen tämä pinottu PR voidaan kohdistaa suoraan `main`:iin; harkitse macOS `Punakynä.app` -kytkentöjä tai laajempaa held-out-arviointiaineistoa (`ROADMAP.md` 1).

## 2026-12-30 (wave 5): interaktiivinen HTML-muokkain, `scripts/bench.py`, erä 7 (78 sääntöä) & Wikipedia-tarkistus

- Tehty 3 rinnakkaisen aliohjelma-agentin + Wikipedia-tarkistuksen avulla (`feat/workbench-bench-and-batch7`):
  - **Interaktiivinen HTML-muokkain (`punakyna/report.py`, `tests/test_report_workbench.py`):** Hyväksy/Ohita-painikkeet, päällekkäisten korjausten esto, monivaihtoehtoinen `<select>`, **Hyväksy kaikki** / **Tyhjennä**, koodipisteturvallinen esikatselu (`Array.from(text)`), **Kopioi korjattu teksti**, **Lataa .txt** ja `j`/`k`/`a`/`i`-näppäinoikotiet. Ei ulkoisia riippuvuuksia; XSS-suojattu JSON (`<`, `>`, `&`, `\u2028`, `\u2029`).
  - **Toistettava suorituskykymittari (`scripts/bench.py`, `tests/test_bench_script.py`):** korjaa PR #79:n kohdan #25. Sisältää kone/Python/`libvoikko`/git-metadatat, `libvoikko`-välimuistin tyhjennyksen kylmäajoille, lomitetut kierrokset (mediaani/IQR/min/max) sekä `--json`- ja `--quick`-tilat.
  - **Erä 7 (`tests/test_batch7_rules.py`, 78 sääntöä: 74 `verified`, 0 `chapter`, 4 `engine`):** uudet `TYPO_DOUBLE_DOT` ja `TYPO_UNIT_POWER`, laajennettu `_DEC_UNITS` (`°F`, `$`, `£`), sekä 13 Kotus-virkakielen `(verbi, substantiivi)`-paria `STYLE_OFFICIALESE`:een. Päivitetty `tests/test_rule_accuracy_matrix.py` ja `tests/test_api_logic.py`.
  - **Wikipedia-sweep (`scripts/wiki_sweep.py`, 12 artikkelia / 50 068 sanaa):** Wave 3–6 + PR #79: 1/1 tosi osuma (`TYPO_NUM_HYPHEN`: `3,5 litraisella`), 0 väärää hälytystä. Erä 7: 1/1 tosi osuma (`TYPO_DOUBLE_DOT`: `ym..`), 0 väärää hälytystä.
- Seuraavaksi: kappaletason `STYLE_REPETITION` (toisteiset virkkeiden alut, opt-in) ja `docs/style-advice.md`-päivitys LibreOffice-profiilivalikolle.

## 2026-12-30 (wave 4): erä 6 (76 sääntöä), Bolt #6, CLI `--context`/`--max-issues` & string-profiilit

- Tehty 4 rinnakkaisen aliohjelma-agentin + integraation avulla (työpuussa `feat/batch-66-rules` päällä):
  - Erä 6 (`tests/test_batch6_rules.py`, **76 sääntöä: 72 `verified`, 0 `chapter`, 4 `engine`**): uudet `STYLE_PERCENT_UNIT` ja `TYPO_UNIT_NO_DOT`; laajennukset `PERFECT_PASSIVE_PARTICIPLE` (38 → **60** verbiä), `TYPO_NUM_HYPHEN` (29 → **60** vartaloa), `TYPO_SANAPARI` (52 → **62** paria), `SV_NUMBER_NONOLLA` (`sekä...että` + ei-`olla`-yksikköverbi), `TYPO_CURRENCY_ORDER` (`£`), `TYPO_DEGREE_SPACE` (kulma-aste `90 °`). Päivitetty `tests/test_rule_accuracy_matrix.py`.
  - **⚡ Bolt #6 (`punakyna/markdown_mask.py`):** `_RE_BARE_URL` ankkuroitu `_RE_BARE_URL_GATE.finditer()`-osumille + `_RE_FOOTNOTE_DEF`-portti tiukennettu: jokainen repokansion Markdown **1,80×–5,67× nopeampi** (`README.md` −54,9 %, `TODO.md` −61,0 %), 100 % pariteetti (`tests/test_mask_perf.py`).
  - `punakyna/cli.py`: `--context` (Unicode/tab/emoji/CRLF-tarkka `^^^`-alleviivaus) ja `--max-issues N` (`--fail-on` tarkistaa silti kaikki havainnot; `tests/test_cli_ux.py`).
  - `punakyna/style.py`: `StyleProfile.from_value()` hyväksyy merkkijonoprofiilit (`"standard"`, `"writing"`, `"virkakieli"`, `"selkokieli"`).
- Seuraavaksi: aja socket-testit, tee haara/commit/PR sandboxin ulkopuolella (ei avoimia PR:iä tällä hetkellä) ja aja fi.wikipedia-sweep uusille säännöille.

## 2026-12-30 (wave 3): `libvoikko`-pituusrajan korjaus, erä 5 (74 sääntöä), API-bugikorjaukset & opas

- Tehty 4 rinnakkaisen aliohjelma-agentin + integraation avulla (työpuussa `feat/batch-66-rules` päällä):
  - `punakyna/pipeline.py`: korjattu `libvoikko 4.3.3`:n 500-tokenin ja 200-virkkeen hiljainen leikkaus (`_GC_CHUNK_THRESHOLD = 4000`, tarkat koodipistesijainnit; `README.md`: `0 → 40` osumaa; `tests/test_voikko_gc_longdoc.py`).
  - Erä 5 (`tests/test_batch5_rules.py`, **74 sääntöä: 70 `verified`, 0 `chapter`, 4 `engine`**): `TYPO_PERCENT_COMPOUND`, `STYLE_ABBR_KTS`, `POSTP_PRON_CASE` (13 → **39** postpositiota, 234 muotoa Voikko-todennettu), `NUM_NOUN_CASE` (`puolitoista`, VISK §781), `TYPO_ABBR_NO_DOT` (`psta`, `tri`), `TYPO_SANAPARI` (+3).
  - `tests/test_api_logic.py` (74 testiä ilman TCP-socketia) + `punakyna/api.py`: korjattu `min_severity` unhashable-`TypeError` (→ `400`), negatiivinen `Content-Length` (→ `400` + `close=True`), `413` `close=True` ja `_common_guards()` ennen polkutarkistusta `do_POST`:ssa.
  - `docs/cli-and-api.md`: kattava suomenkielinen CLI/API/sovitinopas (35/35 lippua todennettu `--help`:llä).
- Seuraavaksi: aja socket-testit (`test_api*.py`, `test_client.py`, `test_serve_*.py`, `test_wire_offsets.py`, `test_native_host.py`), tee haara/commit/PR sandboxin ulkopuolella ja aja fi.wikipedia-sweep uusille säännöille.

## 2026-12-30 (wave 2): Bolt #5 (`VoikkoGC` UCS-4), Markdown-maskaus & 72 säännön matriisi

- Tehty 3 rinnakkaisen aliohjelma-agentin + integraation avulla (työpuussa `feat/batch-66-rules` päällä):
  - **⚡ Bolt #5 (`punakyna/voikko_gc.py`):** `voikkoNextGrammarErrorUcs4` (automaattisella `Cstr`-varapolulla): lämmin 13 KB uniikki teksti **−91,9 % (12,4×)** puhdas / **−91,7 % (12,1×)** virheellinen; kylmä virheellinen **−35,7 % (1,55×)**; 100 % pariteetti (`tests/test_voikko_gc_perf.py`). Hylätty naivi `\n\n`-jako (rikkoi libvoikon 1-paikkaisen kappalevälimuistin).
  - `punakyna/markdown_mask.py`: peittää alaviitteet (`[^id]`), taulukoiden erotinrivit ja skeemattomat URL:t tarkat sijainnit säilyttäen (`docs/` + `eval/RESULTS.md`: **−145** väärää osumaa).
  - `tests/test_rule_accuracy_matrix.py`: kattaa kaikki **58/58** oletussääntöä + **4/4** opt-in tyylisääntöä (`64 passed`).
  - Korjattu kaksi puuttuvaa ääkköstä virheilmoituksissa (`"-päätteinen"`, `"edellä ei käytetä"`).
- Seuraavaksi: aja socket-testit, tee haara/commit/PR sandboxin ulkopuolella; tutki erillisenä asiana libvoikko 4.3.3:n yhden kappaleen pituusrajaa (`README.md[:5396]`).

## 2026-12-30 (subagenttikierros): selainsovitin, LibreOffice, stats/raportti, 7 FP-korjausta & Bolt #4

- Tehty 4 rinnakkaisen aliohjelma-agentin + integraation avulla (työpuussa `feat/batch-66-rules` päällä):
  - `adapters/browser/`: `handle_message()`, täysi `/check`-parametrien välitys, `rules`/sanalistatoiminnot, XSS-turvallinen yhteenvetopaneeli (`tests/test_browser_adapter.py`).
  - `adapters/libreoffice/xproofreader/`: `wordlist.py` mukaan `.oxt`:hen, profiilivalikko (`standard`/`writing`/`virkakieli`/`selkokieli`) + `officialese` + `max_sentence_words`, `ignore_words` HTTP 400 -varapolulla (`tests/test_lo_features.py`).
  - `punakyna/stats.py` + `punakyna/report.py`: suomenkielinen O(n)-virkkeidenjako (lyhenteet, päiväykset, kellonajat, desimaalit), sanaston monipuolisuus (`unique_words`, `type_token_ratio`), hyppylinkit `#pk-issue-N`, tasosuodattimet ja `@media print` (`tests/test_stats_report_edge.py`).
  - 7 koiraruokinta-FP-korjausta + `min_severity`-validointi ennen Voikkoa + `PROPN`-suoja `PSV_NUMBER`:iin (`tests/test_dogfood_regressions.py`).
  - **⚡ Bolt #4:** O(N log N) `_merge_spans()`/`_overlaps_any()` (`54,008 ms → 0,681 ms`, **−98,7 %, 79,3× nopeampi**); `parser_tier.py` `feats_by_id`/`children_by_id`.
- Seuraavaksi: aja socket-testit, tee haara/commit/PR sandboxin ulkopuolella ja arvioi `voikko_gc.py` kappalekohtaista tarkistusta (`skip`-silmukan O(K²)-riski).

## 2026-12-30 (jatko): API, sanalista, Markdown-maskaus, HTML-raportti & Bolt #3

- Tehty (työpuussa `feat/batch-66-rules` päällä):
  - `punakyna/api.py` + `punakyna/client.py`: `GET /rules`, `client.rules()`,
    sekä validoidut `ignore_words`, `ignore_rules`, `min_severity`,
    `include_stats` ja `include_fixed` `POST /check`:ssä.
  - `punakyna/wordlist.py` + `punakyna/cli.py`: pysyvä oma sanalista
    (`--add-word`, `--remove-word`, `--list-words`, `--no-user-wordlist`) ja
    `--rules`.
  - `punakyna/markdown_mask.py` + `punakyna/report.py`: automaattinen
    Markdown-maskaus `.md`/`.markdown`-tiedostoille (tarkat sijainnit säilyvät)
    sekä XSS-turvallinen offline-HTML-raportti (`--html`).
  - `STYLE_OFFICIALESE` (+lisää `suorittaa` + kevyet verbit),
    `TYPO_RANGE_HYPHEN` (`1995 – 2003` → `1995–2003`), `TYPO_SANAPARI`
    (+6 varmennettua paria), `apply_fixes()` lineaariseksi.
    - Korjattu `NEG_CONNEGATIVE`-FP (`"ei aidon puhujan validoima"`): `"aidon"`
      analysoituu myös verbiksi `"aitoa"`, ohitetaan nyt ei-nominatiivi/
      ei-partisiippi-homografit.
  - Dogfooding-korjaukset `README.md` + `docs/style-advice.md` (**295 → 99
    havaintoa, −66,4 %**): `\n\n`-kappaleenvaihdon suodatus `VOIKKO_GC`
    koodi 2:sta, `filter_masked_suggestions()` maskatun koodin reunoille,
    suomen sijapäätteet pois `TYPO_COLON_SPACE`:sta (`ctypes:llä`), sekä
    `BrokenPipeError`-käsittely CLI:hin.
  - **⚡ Bolt #3:** `_RE_DATE_SPACE_GATE` (`49,674 ms → 3,892 ms`, **−92,2 %**).
  - 314 ei-verkkotestiä läpi (18 ohitettu), ruff F,E9 puhdas.
- Seuraavaksi: aja socket-testit ja commit/PR sandboxin ulkopuolella; kytke
  uudet `/check`- ja `/rules`-parametrit selaimen, LibreOfficen ja macOS-apin
  käyttöliittymiin.

## 2026-12-30: muokkaustyökalut + tilastot + selkokieli + 3 uutta sääntöä (72 sääntöä)

- Tehty (työpuussa `feat/batch-66-rules` päällä):
  - `punakyna/pipeline.py`: `apply_fixes()`, `unified_diff_fixes()` sekä
    `ignore_words`/`ignore_rules`/`min_severity`-suodatus `check_text()`:ssä.
  - `punakyna/stats.py`: suomenkieliset luettavuus- ja diagnostiikkatilastot
    (`text_stats()`, `format_stats()`, ml. `>12`-merkkisten sanojen osuus).
  - `punakyna/style.py`: `writing`- ja `selkokieli`-profiilit sekä opt-in
    `STYLE_OFFICIALESE` (`suorittaa` + teonnimi → suora verbi, `puitteissa`,
    `toimesta`).
  - `punakyna/cli.py`: `--diff`, `--apply`, `--stats`, `--min-severity`,
    `--ignore-rules`, `--ignore-words`, `--wordlist`, `--officialese`,
    `--profile {standard,writing,virkakieli,selkokieli}`.
  - `punakyna/rules.py`: `TYPO_ELLIPSIS_DOTS` (`....` → `…`) ja
    `TYPO_COLON_SPACE` (`esimerkki:tämä` → `esimerkki: tämä`).
  - Rekisteri, kattavuuskartta ja README synkronoitu (**72 sääntöä: 68 verified,
    0 chapter, 4 engine**).
- Seuraavaksi: kytke `apply_fixes`/`text_stats`/`ignore_words` HTTP-API:in ja
  sovittimiin (macOS-app, selain, LibreOffice), tee commit/PR sandboxin
  ulkopuolella.

## 2026-12-30: Bolt #1 + 3 uutta sääntöä + 3 laajennusta (69 sääntöä, 65/65 verified)

- Tehty (työpuussa `feat/verify-all-sources-and-more-rules` päällä):
  - **⚡ Bolt #1 (`punakyna/rules.py`):** Koko tekstin lookbehind-regexit
    `_check_fulltext_typo()`:ssa portitettiin C-tason osamerkkijonotarkistuksilla:
    `_check_fulltext_typo` `1,203 ms → 0,765 ms` (**−36,4 %**), lämmin
    `check_text` `7,727 ms → 6,911 ms` (**−10,6 %**). Kirjattu `.jules/bolt.md`.
  - Uudet säännöt (`verified`): `TYPO_DATE_SPACE`, `TYPO_DEGREE_SPACE`,
    `TYPO_UNIT_CASE_COLON`.
  - Laajennukset: `TYPO_SANAPARI` (`yhtaikaa`, `kaikenaikaa`), `STYLE_PLEONASM`
    (`kuten esim.`, `esim. esimerkiksi`, `muun muassa mm.`), `SV_AGREEMENT`
    (`sekä X että Y on` → `ovat`, ohittaa passiivin perfektin).
  - Rekisteri, kattavuuskartta ja README synkronoitu (**69 sääntöä: 65 verified,
    0 chapter, 4 engine**).
- Seuraavaksi: Bolt #2 (`_r_attr_agreement` / `_r_comma_indirect_q` O(1)-portit)
  sekä uudet säännöt.

## 2026-12-29: 5 uutta sääntöä + 6 laajennusta (66 sääntöä, 62/62 verified)

- Tehty (`feat/batch-66-rules`, haarautettu `main` / `a3702be`):
  - Uudet säännöt (`tests/test_new_rules.py`, kaikki lähteet vahvistettu):
    `ADPOS_PRON_PART` (`VISK §692, §699, §1234`, `error`), `TYPO_CURRENCY_ORDER`
    (`rahasummat`, `warning`), `TYPO_DATE_MONTH_CASE`
    (`ajanilmaukset-paivays-ja-vuosiluku`, `warning`, koko tekstille),
    `TYPO_SLASH_SPACE` (`vinoviiva`, `warning`), `STYLE_JA_TAI`
    (`konjunktiot-merkintatapa-ja-tai`, `style`).
  - Korjattu ja laajennettu olemassa olevia sääntöjä: `NEG_CONNEGATIVE`
    (monikon ja 3. persoonan kielteinen imperatiivi `älkää`/`älköön`/`älkööt`/
    `älkäämme`, `VISK §118`), `NUM_NOUN_CASE` (monikon nominatiivi numeraalin
    jälkeen), `TYPO_DATE_FORMAT` (etunollat `03.04.2025` / `1.02.2025`, `style`),
    `TYPO_NUM_HYPHEN` (+29 johdosvartaloa), `WORD_DOUBLE_COMP` (myös
    monikon nominatiivi), `TYPO_ABBR_DOT` (`vrt`).
  - `punakyna/registry.py`, `docs/coverage-map.md` ja `README.md` synkronoitu
    (**66 sääntöä: 62 verified, 0 chapter, 4 engine**).
  - 24 artikkelin fi.wikipedia-ajo (88 274 sanaa): **0 väärää hälytystä**
    uusilla ja laajennetuilla säännöillä (1 tosi `TYPO_NUM_HYPHEN`:
    *Formula 1* `3,5 litraisella`; 2 vanhaa `NEG_CONNEGATIVE`-osumaa
    sulkujen/ellipsin reunatapauksia).
  - Stressitestattu 40 vaikealla puhtaalla lauseella (0 väärää hälytystä);
    301 ei-verkkotestiä läpi, savutesti 0/41, ruff F puhdas.
- Seuraavaksi: katkaise `NEG_CONNEGATIVE`-etsintä sulkeeseen `)` ja jatka
  seuraavalla erällä (esim. `STYLE_ABBR_KTS`, `TYPO_REPEATED_PUNCT` tai
  `eval/`-parannukset).

## 2026-12-29: NEG_NUMBER ja ääkköset

- Tehty (`claude/negation-pronouns-with-dots`, haarautettu `main` / `d3efee9`):
  pronominitaulukossa on nyt oikeat kirjaimet (`minä`, `eivät`). Pilkun jälkeinen
  vastakohta ja rinnasteinen subjekti ohitetaan. Testit: `tests/test_rules.py`.
- Seuraavaksi: Tekstityksen mukana olevassa kopiossa on vielä oma paikallinen
  korjaus. Sen voi poistaa, kun kopio päivitetään tästä repositoriosta.

## 2026-12-29: kaikki lähteet vahvistettu (57/57) + README-synkronointi

- Tehty (`feat/verify-all-sources-and-more-rules`, haarautettu `main` / `d3efee9`):
  - Viimeiset 2 `chapter`-sääntöä nostettu HTTP-200 `verified`-tasolle:
    `STYLE_PERSON` (`teitittely-oletteko-kokeillut-tata/`) ja `DOUBLE_WORD`
    (`VISK §1736`). Rekisteri nyt: **61 sääntöä (57 verified, 0 chapter, 4 engine)**.
  - Laajennettu `TYPO_PUNCT_SPACE` (`;`, ohittaa URL:t ja `&nbsp;`-entiteetit),
    `TYPO_DASH_HYPHEN` (` -- ` → ` – `) ja `TYPO_SANAPARI` (liitepartikkelit,
    esim. `"Kokoajanhan"` → `"Koko ajanhan"`).
  - `README.md` päivitetty (poistettu vanhentunut "13 kpl"-maininta, linkki
    `docs/coverage-map.md`:hen).
  - 24 artikkelin fi.wikipedia-ajo (88 274 sanaa): **6/6 totta, 0 väärää hälytystä**.
  - 294 ei-verkkotestiä läpi, savutesti 0/41, ruff F puhdas.
- Seuraavaksi: tarkista `docs/ohjepankki-candidates.md` tai jatka suorituskyky-/
  kattavuustyötä (esim. DaLA-fi / FinnGEC-evaluointi tai `eval/`-parannukset).

## 2026-12-29: VISK-lähteet vahvistettu + STYLE_ETTA_QUESTION (61 sääntöä)

- Tehty (`feat/more-rules-and-visk-sources`, haarautettu `main` / `d577c9c`):
  - `POSTP_PRON_CASE` vahvistettu (`VISK §687, §691`) ja laajennettu 13
    genetiivipostpositioon (78 muotoa tarkistettu Voikolla; ohittaa
    `mukaan lukien/luettuna`).
  - `WORD_SITA_HUOLIMATTA` vahvistettu (`VISK §696`) ja laajennettu kattamaan
    myös `riippumatta`.
  - Uusi tyylisääntö `STYLE_ETTA_QUESTION` (`konjunktiot-ihmettelin-etta-selviaako-asia`,
    verified): `"En tiedä, että tuleeko hän."` → `"En tiedä, tuleeko hän."`.
  - `TYPO_SPACE_BEFORE_PUNCT` kattaa nyt myös pisteen edeltävän välin
    (ohittaa `...` ja `.env`-nimet) ja `TYPO_ABBR_DOT` kattaa lyhenteen `ks`.
  - 24 artikkelin fi.wikipedia-ajo (88 274 sanaa): **11/11 tosia osumia,
    0 väärää hälytystä** (`Jalkapallo`: `24 joukkuetta  .` ja `MM-tasolta .`).
  - 294 ei-verkkotestiä läpi, savutesti 0/41, ruff F puhdas, `rules.py` 951 riviä.
- Seuraavaksi: tarkista `STYLE_PERSON`- ja `DOUBLE_WORD`-sääntöjen
  `chapter`-lähteet tai jatka seuraavalla tarkasti rajatulla erällä.

## 2026-12-29: lisää sääntöjä (stacked on #72)

- Tehty (`feat/more-rules-and-verified-sources`, haarautettu #72:n päältä):
  - Uudet säännöt (`tests/test_new_rules.py`, 60 sääntöä rekisterissä):
    `TYPO_NUM_HYPHEN` (verified `yhdysmerkki-eli-yhdysviiva`),
    `TYPO_PAREN_SPACE` (verified `kaarisulkeet`), `POSTP_PRON_CASE`
    (`chapter` VISK).
  - Laajennettu `PERFECT_PASSIVE_PARTICIPLE` (`päästä`, `pysyä`, `kadota`,
    `eksyä`, `nukahtaa`) ja `TYPO_SANAPARI` (+13 muotoa, mm. `ensiviikolla`,
    `viimeviikolla`, `tällähetkellä`, `tänäpäivänä`, `sitävastoin`,
    `näinollen`, `kertakaikkiaan`).
  - 24 artikkelin fi.wikipedia-ajo (88 274 sanaa): **0 väärää hälytystä**
    (1 tosi `TYPO_PAREN_SPACE`: `DOP )`).
  - 293 ei-verkkotestiä läpi, savutesti 0/41, ruff F puhdas.
- Seuraavaksi: tarkista `POSTP_PRON_CASE`- ja `WORD_SITA_HUOLIMATTA`-sääntöjen
  tarkat VISK-pykälät; ihminen yhdistää ensin #72:n ja sen jälkeen tämän PR:n.

## 2026-12-28: rules.py refactor + speedup + 10 new rules

- Tehty (`refactor/rules-speed-and-more-rules`, rebasoitu `origin/main` / `cfdbbc4`):
  - `punakyna/rules.py` tiivistetty 2 000 rivistä **882 riviin** (748 ei-tyhjää koodiriviä,
    **−56 %**) käyttäen esilaskettua `_Ctx`-lausekontekstia, kompakteja
    sanastotauluja ja yhteisiä morfologia-apufunktioita; kaikki FP-suojat ja
    ulkoiset rajapinnat säilytetty.
  - Suorituskyky (`pipeline.py` + `rules.py`): rajatut ajonaikaiset välimuistit
    oletus-Voikolle (`_ANALYZE_CACHE`, `_SPELL_CACHE`, `_SUGGEST_CACHE`,
    lukon `_ENGINE_LOCK` suojassa; #70:n `suggestion_cache`-parametri säilytetty
    ja mukautetuille moottoreille luodaan eristetty dokumenttikohtainen välimuisti),
    O(1)-avainsanaportit joka säännölle, suljetun luokan ohitus
    `ATTR_AGREEMENT`-säännössä, ylätason importit. 72 rivin dokumentti:
    24,70 ms → **10,79 ms kylmänä (2,3×)** ja **3,43 ms lämpimänä (7,2×)**;
    yksittäinen virke lämpimänä 0,490 ms → **0,096 ms (5,1×)**.
  - Muisti (`rules.py`, `pipeline.py`, `style.py`, `voikko_gc.py`,
    `backend_voikko.py`, `voikko_native.py`): käyttämättömien
    Voikko-analyysiavainten karsinta (`_slim_analyses`), avainten/arvojen
    internoiminen, `slots=True` (`Suggestion`, `_Tok`, `GcError`),
    pienemmät välimuistirajat `(4096, 8192, 1024)`, vain top-3-ehdotusten
    välimuistitus, virkkeiden suoratoisto ilman `spans`-listaa, suora
    sanakirjakomprehensio `asdict()`:n sijaan ja jaettu `NativeVoikko`-kahva
    `VoikkoGC`:lle nimetyn `get_native_handle()`-rajapinnan kautta.
    Analyysivälimuisti 142 sanaa: `211,6 KB` → **`82,5 KB`** (−61 %),
    44 KB dokumentin huippu `1 274,7 KB` → **`863,1 KB`** (−32 %), ja jaettu
    GC-kahva lisää `+1,08 MB` RSS `+4,30 MB`:n sijaan.
  - Uudet säännöt (`tests/test_new_rules.py`, 0 väärää hälytystä savutestissä):
    `TYPO_UNIT_SPACE` (ml. `ms`, `min`), `TYPO_ABBR_NO_DOT` (koko tekstille,
    lähde `lyhenteet-pisteettomat` verified), `TYPO_SPACE_BEFORE_PUNCT`
    (ml. `:=`-suoja), `TYPO_PUNCT_SPACE`, `TYPO_DASH_HYPHEN` (`style`, lähde
    `ajatusviiva` verified), `PUNCT_COMMA_SPACE`, `WORD_SITA_MUKAA` (verified),
    `WORD_SITA_HUOLIMATTA`, `WORD_DOUBLE_COMP` (VISK §633–634 verified),
    `STYLE_PLEONASM` (`style`, verified) sekä laajennettu `TYPO_SANAPARI`
    (ml. `kaiken lisäksi` ja yksisanaiset virkkeet kuten `"Itseasiassa."`).
  - `punakyna/registry.py` + `docs/coverage-map.md` päivitetty (57 sääntöä;
    9/10 uudesta säännöstä HTTP-200-vahvistettu, `WORD_SITA_HUOLIMATTA`
    rehellisesti `chapter`). 24 artikkelin fi.wikipedia-ajo (88 274 sanaa):
    0 väärää hälytystä `:=`-suojan jälkeen. Versio nostettu `0.1.32`.
- Seuraavaksi: tarkista `WORD_SITA_HUOLIMATTA`-säännön tarkka lähdesivu;
  ihminen vahvistaa `0.1.32`-version ja yhdistää PR:n.

- Done (2026-12-18): #67:n pilkkukorjausten merkkialue testattu neljällä säännöllä, neljällä välilyöntimuodolla ja UTF-16:ssa kahden koodiyksikön emojin sisältävällä etuliitteellä.
- Done (2026-12-17): Voikko-korjausehdotukset lasketaan samalle sanamuodolle kerran dokumentissa. Keinotekoinen 100 toiston näyte: 94,77 ms → 8,74 ms; verrokissa ei eroa. Ehdotukset ja merkkisijainnit säilyvät.
- Done (2026-12-05, #66): Punakynä.app + DMG for macOS (packaging/macos/)
  ja julkaisutyönkulku (.github/workflows/macos-app.yml). v0.1.29 ja v0.1.30
  (Latest) julkaistu 2026-12-05. Tarkistettu Macilla 2026-12-16: v0.1.30:n
  DMG ja sen sisältämä sovellus ovat Developer ID -allekirjoitettuja,
  notarisoituja ja nidottuja (stapled); SHA256 täsmää. Tarkistamatta:
  sovelluksen ajo DMG:ltä Postilaatikon kanssa.
- Open: Postilaatikon päivittäjä Punakynä.appille (tarkistaa allekirjoituksen
  ja attestaation) - Postilaatikon repossa.
- Done (2026-12-04): asennettavissa komennoksi: `uv tool install
  git+https://github.com/ollisulopuisto/punakyna` antaa komennon `punakyna`
  (pyproject: [project.scripts], hatchling; `package = false` poistettu).
  Postilaatikko etsii komennon ~/.local/binistä. Testit 306/14 ohitettu,
  savutesti ennallaan.
- Done (2026-12-04): sovelluksen sisäinen palvelu Postilaatikolle:
  `--serve --port 0 --token-stdin --exit-with-parent` (vapaa portti,
  JSON-valmisrivi stdoutiin, kertatunnus stdinistä ilman tunnustiedostoa,
  sammuu kun käynnistäjä sulkee stdinin). Korjattu samalla `--serve`-kaatuminen
  (cli välitti `style_profile`-argumentin, jota `serve()` ei hyväksynyt).
  Testit: tests/test_serve_embedded.py. Postilaatikon puoli on omassa repossaan.
- Open: Postilaatikon integraatio (käynnistys/sammutus, alleviivaukset
  viestinkirjoittimessa) - ei vielä testattu oikealla Macilla.
- Suorituskyky: `punakyna/pipeline.py` `_spelling_suggestions` ja span-seuranta optimoitu (`_DIGITS.isdisjoint(w)` korvasi generaattorin `any(c.isdigit()...)`, `tok.lower` korvasi toistuvan `w.lower()`-kutsun, ja `startswith` korvasi toistuvat `text.find()`-haut; monikappaletekstin latenssi -42,5 %).
- Suorituskyky: `punakyna/pipeline.py` token-luonti optimoitu käyttämään `_PipelineToken`-slots-luokkaa dynaamisen `type('T', (), ...)` luomisen sijaan (kappaletarkistuksen latenssi -58 %, savutestin kokonaisaika -29 %).
- Suorituskyky: `punakyna/rules.py` `check_olla_agreement` optimoitu varhaisella poistumisella `_OLLA_3RD_PRES`-joukon ("on", "ovat") avulla välttäen turhat `_analyze`-morfologiakutsut muille sanoille (sääntökohtainen suoritusnopeutus ~79 %).
- Suorituskyky: `punakyna/rules.py` `check_double_word` optimoitu varhaisella poistumisella `prev.lower != cur.lower` välttäen turhat virkekatkelmien osamerkkijonoviipaloinnit, `.strip()`-operaatiot ja `isupper()`-tarkistukset peräkkäisille erillisille sanoille (sääntökohtainen suoritusnopeutus ~61,7 %).
- Suorituskyky: `punakyna/rules.py` `check_attribute_agreement` optimoitu varhaisella poistumisella `if not a_num: continue` ensimmäisen sanan adjektiivitarkistuksen jälkeen välttäen toisen sanan tarpeettomat `_analyze`- ja `_only_noun_number`-kutsut (sääntökohtainen suoritusnopeutus ~26,7 %, koko oikolukuputken latenssi -6,6 %).
- Suorituskyky: `punakyna/rules.py` `check_typography` optimoitu nopeilla merkkisisältötarkistuksilla (`in`) ennen regex-hakuja `%`, `€/$ /£`, `.` ja `-` (sääntökohtainen suoritusnopeutus ~64,0 %, koko oikolukuputken latenssi -11,3 %).
- Suorituskyky: `punakyna/pipeline.py` `_spelling_suggestions` optimoitu dokumenttikohtaisella `spell_cache`-välimuistilla välttäen toistuvat `voikko.spell`-kutsut samoille sanoille tekstin sisällä (oikeinkirjoitustarkistuksen suoritusnopeutus ~60,1 %, koko oikolukuputken latenssi -11,2 %).
- Suorituskyky: `punakyna/rules.py` `check_active_perfect_passive_participle` optimoitu varhaisella TU/TY-pääteportilla, joka irrottaa ensin mahdollisen liitepartikkelin `_split_tu_clitic`-apufunktiolla ("mentykin" analysoidaan eikä ohitu), välttäen turhat `_analyze`-morfologiakutsut ei-passiivimuotoisille sanoille (mitattu sääntökohtainen suoritusnopeutus ~77,5 % koskee alkuperäistä suoraa pääteporttia; liitteiden irrotusta ei ole mitattu erikseen).
- v0.1 (2026-11-03): initial pipeline, 7 unit tests passing, smoke eval
  19 error / 20 clean sentences, 0 false alarms.
- v0.2 (2026-11-03): VOIKKO_GC-taso lisätty (ctypes-kaare, pip-sidonnan
  grammarErrors-bugin kierto, verifioitu upstream-korjepaketilla 66/68),
  SENT_START_CASE korvattu Voikon omalla tarkistuksella, CAP_COMMON_NOUN
  tarkennettu (erisnimivaraus, style-taso), 13 yksikkotestia, savutesti
  25 virhe- / 28 puhdasta lausetta, 0 vaaraa halytysta. Katso README.
- Done (2026-11-12): repo home = ollisulopuisto/punakyna; CI lisatty
  (GitHub Actions: ruff F + pytest + savutesti-eval PR:eille ja
  main-pushauksille; libvoikko ja voikko-fi apt-paketeista, ei koostetta
  lahdekoodista).
- Open: FinnGEC authors to be asked about weight/data licensing.
- v0.3 (2026-11-03): held-out eval DaLA Finnish correction/test (n=10000
  paria); omat saannot tarkennettu loydettyjen FP-luokkien osalta
  (ks. README "Erillinen arviointi"); 14 yksikkotestia.
- Open: VOIKKO_GC-koodit 8/15/17/18 eivat ole viestikartassa (info-taso,
  yleisviesti) — selvitettava libvoikkolahteista.
- Open: SPELL liputtaa latinankieliset lajinimet ja vieraskieliset nimet
  (sanastokattavuus); harkittava vieraskielten tunnistusta tai
  kayttajakohtaista sanastoa.
- Open: FinnGEC-testijakoa ei ole julkisesti; DaLA-fi on synteettinen
  valitys. Aidon puhujan validoima aineisto puuttuu edelleen.

## 2026-11-25: PUNCT_COMMA_SUBORD + PUNCT_COMMA_RELATIVE (v0.1.19)

- Kaksi uutta pilkkusaantoa ohjepankista (molemmat warning):
  - PUNCT_COMMA_SUBORD: puuttuva pilkku ennen alistuskonjunktiota (etta,
    jotta, koska, kun, kunnes, jos, vaikka, jollei, ellei, kunhan, mikali,
    joskin). Lahde: ohjepankki "Pilkku ja alistuskonjunktiolla (esim. etta,
    jos) alkava lause" (luettu 2026-11-25).
  - PUNCT_COMMA_RELATIVE: puuttuva pilkku ennen joka/mika-relativiivia
    taivutusmuotoineen. Lahde: ohjepankki "Pilkku ja joka-, mika-
    relatiivilause" (luettu 2026-11-25). jolloin/joten/milloin/miten-
    muodot rajattu pois (kysymys- ja konnektorimerkitykset).
- Overlappi tarkistettu: libvoikko GC ei liputa puuttuvaa pilkkua ennen
  ettaa lainkaan; joka-tapauksiin koodi 18 antaa vain yleisviestin
  (style-taso), oma saanto antaa tarkan viestin ja korjausehdotuksen.
- FP-suojat (SUBORD): virkkeen alku; yhden sanan paalause (pilkku
  valinnainen, "Toivon etta tulet"); konjunktioparit ("tai jos",
  "mutta vaikka", "etta kun"); korostussanat (etenkin, varsinkin,
  erityisesti, nimenomaan, juuri, vasta, heti, myos, paitsi - pilkku voi
  olla sanan edella); korrelaatti "seka ... etta"; idioomit "mita/enta
  jos"; raja-merkki tai pilkku jo valissa; isolla alkava muoto kesken
  virkkeen (erisnimi tai otsikon jalkeinen virkkeen alku).
- FP-suojat (RELATIVE): virkkeen alku; pilkku/raja-merkki valissa;
  konjunktioparit ("ja/tai/etta joka"); yleispronominit "mika/mita/mihin
  tahansa (hyvansa)"; "joka/mika" vain kun seuraava sana ei analysoidu
  nominiksi ("joka paiva" jaa pois - tarkkuusrajoitus: "auto joka mies
  osti" jaa liputtamatta); isolla alkava (esim. yritysnimi Jolla).
- Tarkkuus: fi.wikipedia-aineisto 5 artikkelia (~21k sanaa, haettu
  web-fetchilla koska wikimedia rajoitti sweep-IP:ta): 6 osumaa, 5 tosia
  + 1 raja-tapaus (sääntökirjan telegrafista tekstia "Tarkoitetaan jos").
  Ennen suojia 13 osumaa, joista 7 FP:tä (mika tahansa, paitsi jos, heti
  kun, myos mikali, Jolla-nimi, otsikko+Kun). Savutesti 0 vaaraa halytysta
  / 41 puhdasta lausetta; 139 yksikkotestia lapi, ruff F puhdas.
- Versio 0.1.19 (pyproject, __init__, description.xml, browser manifest,
  uv.lock).
- Seuraavaksi (ohjepankki Tier B): pilkku-paalauseiden-valissa,
  pilkku-kuin-ilmauksissa, pilkku-lainauksen-ja-johtolauseen-jaljessa
  (kaikki viela title-tasolla, sivut luettava ennen saantoa).

## 2026-11-25: PUNCT_COMMA_RINNASTUS + _KUIN + _JOHTOLAUSE (v0.1.20, stacked on #51)

- Kolme pilkkusaantoa ohjepankista (kaikki warning):
  - PUNCT_COMMA_RINNASTUS: puuttuva pilkku kahden kokonaisen paalauseen
    valissa (ja/tai/silla + nominatiivisubjekti + aktiivinen 3. pers.
    verbi). Lahde: ohjepankki "Pilkku paalauseiden valissa".
  - PUNCT_COMMA_KUIN: liallinen pilkku suoraan kuin-sanan edella.
    Lahde: ohjepankki "Pilkku kuin-ilmauksissa".
  - PUNCT_COMMA_JOHTOLAUSE: puuttuva pilkku lainauksen ja johtolauseen
    valissa (”...” ministeri vastasi). Lahde: ohjepankki "Pilkku
    lainauksen ja johtolauseen jaljessa".
- FP-suojat (RINNASTUS): ohjepankin valinnaisuudet (1./2. persoonan ja
  passiivin verbit, hyvin lyhyet lauseet i<3); luettelosubjekti
  ("maanviljely ja karjanhoito yleistyivat" = nominatiivi + monikko-
  verbi); ripustettu yhdyssana ("Etela- ja lounais-"); analysoimaton
  sana; konjunktioparit; sillan adessiivikaytto ("silla kynalla").
- FP-suojat (KUIN): vain suoraan edeltava pilkku; edeltavat
  ikaan/ennen/toisin/samoin/aivan/niin (valinnainen tauottava pilkku).
- FP-suojat (JOHTOLAUSE): lainaus paattyy ?/!/…/... -> ei pilkkua /
  valinnainen; tunnistus rajattu yleisimpiin johtoverbeihin +
  mahdolliseen subjektiin.
- Tarkkuus: fi.wikipedia ~21k sanaa: 23 osumaa ennen suojia (13 FP) ->
  10 osumaa, kaikki tosia. KUIN- ja JOHTOLAUSE-saannoilla 0 osumaa
  puhtaassa aineistossa (sensitivisyys varmistettu yksikkotesteilla).
  Savutesti 0 vaaraa halytysta / 41 puhdasta; 145 testia lapi; ruff F puhdas.
- Versio 0.1.20. Stacked PR:n #51 (comma-subord-relative) paalle.

## 2026-11-25: PUNCT_COMMA_LAUSEENVASTIKE (v0.1.21)

- Uusi warning-saanto: lauseenvastiketta eika ilman-/tekemalla-rakennetta
  eroteta muusta lauseesta pilkulla. Lahde: ohjepankki "Pilkku ja
  lauseenvastike: auringon noustua lahdimme" (luettu 2026-11-25).
- Tunnistus: E-/A-infinitiivi + possessiivi (soitettuaan, voidaksemme),
  ma-infinitiivin adessiivi (tekemalla), omanto-alkuinen ajanvastike
  (auringon noustua, Suomen kesän ollessa) ja ilman-rakenne; seka pilkku
  vastikkeen jalkeen etta ennen loppuvastiketta.
- FP-suojat: konjunktiota seuraava pilkku sallittu (etta-sivulause
  vastikkeen jalkeen, ja-alkuinen paalause); "ilman muuta" -idiomi;
  monitulkintaiset infinitiivi/passiivimuodot (vastata) ohitetaan
  aarellisverbin tunnistuksessa; duplikaattisuojaus R1/R3-valilla.
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa puhtaassa aineistossa;
  sensitivisyys 9 yksikkotestilla (ohjepankin omat esimerkit).
  Savutesti 0 vaaraa / 41 puhdasta; 157 testia lapi; ruff F puhdas.
- Versio 0.1.21.

## 2026-11-25: PUNCT_COMMA_LIST_JA (v0.1.22, stacked on #53)

- Uusi warning-saanto: luettelon viimeisen osan ja-/seka-/tai-sanan edessa
  ei pilkkua ("Kivea, Saarikoskea, Kilpea, Hassista ja muita").
  Lahde: ohjepankki "Pilkku rinnasteisten lauseenjasenten ja luettelon
  osien valissa" (luettu 2026-11-25).
- Rajaus tarkkuuden vuoksi: liputetaan vain >= 3 osan nimiluettelot;
  ohitetaan kun edellisen pilkun ja konjunktion valissa on aarellisverbi
  (lauseketju), kun valissa on kuten-tarkennus (pilkku sulkee tarkennuksen),
  tai kun konjunktion jalkeen tulee aarellisverbi (kokonainen lause, esim.
  eksistentiaali "ja silla oli oma hallinto").
- Tarkkuus: fi.wikipedia ~21k sanaa: 5 osumaa ennen suojia (4 vaaraa) ->
  1 osuma suojien jalkeen, tosi ("...Atlantilta, seka arktinen, kuiva
  pakkassaa pohjoisesta"). Savutesti 0 vaaraa / 41; 163 testia lapi;
  ruff F puhdas.
- Versio 0.1.22. Stacked PR:n #53 (comma-lauseenvastike) paalle.

## 2026-11-25: PUNCT_COMMA_INDIRECT_QUESTION (v0.1.23, stacked on #54)

- Uusi warning-saanto: epasuora kysymyslause erotetaan paalauseesta
  pilkulla ("En tieda, missa han asuu"). Lahde: ohjepankki "Pilkku ja
  epasuora kysymyslause" (luettu 2026-11-25).
- Rajaus tarkkuuden vuoksi: vain selkein tapaus - matriisiverbi
  (kysya/tietaa/arvata/... n. 30 lemmaa) + suoraan perassa kysymyssana
  tai -ko/-ko-verbi, ilman valissa olevaa pilkkua. "siita kuka" -tyyppiset
  valisanatapaukset jaavat tunnistamatta (recall, ei FP-riskia).
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa puhtaassa aineistossa;
  sensitivisyys ohjepankin esimerkeilla (5 testia). Savutesti 0 vaaraa
  / 41; 169 testia lapi; ruff F puhdas.
- Versio 0.1.23. Stacked PR:n #54 (comma-list-ja) paalle.

## 2026-11-25: TYPO_QUOTE_MARK (v0.1.24, stacked on #55)

- Uusi warning-saanto: suorat ASCII-lainausmerkit (") suomenkielisessa
  tekstissa -> kaarevat ”. Lahteet: ohjepankki "Lainausmerkit" ja
  "Lainausmerkit ja vuorosanaviiva" (luetut 2026-11-25).
- FP-suoja: numeron vieressa oleva merkki ohitetaan (tuumamerkki).
- Tarkkuus: fi.wikipedia ~21k sanaa: 22 osumaa, kaikki tosia
  (suoria lainausmerkkeja proosassa). Savutesti 0 vaaraa / 41;
  173 testia lapi; ruff F puhdas.
- Vuorosanaviiva-osuus jai toteuttamatta: rivinalun tunnistus vaatii
  rivikontekstia, jota virkepiiri ei valita (dokumentoitu candidates.md).
- Versio 0.1.24. Stacked PR:n #55 (comma-indirect-question) paalle.

## 2026-11-25: PUNCT_COMMA_TITLES (v0.1.25, stacked on #56)

- Uusi warning-saanto: kahden perusmuotoisen tittelin valiin tulee pilkku
  ennen nimea ("toimitusjohtaja, ekonomi Liisa Jarvinen"). Lahde:
  ohjepankki "Pilkku titteleiden valissa" (luettu 2026-11-25).
- FP-suojat: ohjeen valinnaisuustapaus (ensimmaisella tittelilla oma
  määrite, esim. "Laitoksen johtaja tohtori") ohitetaan edeltavan
  omanto-sanan tunnistuksella; vaaditaan nimi (iso alkukirjain) titteliparin
  jalkeen; FT-tyyppiset lyhennetittelit kelpaavat.
- Skippattu: pilkku-maaritteiden-valissa (pilkku muuttaa merkitysta,
  molemmat vaihtoehdot oikein -> ei deterministista saantoa; dokumentoitu).
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa puhtaassa aineistossa;
  sensitivisyys ohjepankin esimerkeilla. Savutesti 0 vaaraa / 41;
  177 testia lapi; ruff F puhdas.
- Versio 0.1.25. Stacked PR:n #56 (typo-quote-mark) paalle.

## 2026-11-26: WORD_KUN_KUIN (v0.1.29, stacked on #60)

- Uusi warning-saanto: vaihtumattoman sanaliiton kun/kuin-valinta.
  Vertailu vaatii kuin-sanan ("ennen kuin", ei "ennen kun"), aikasuhde
  kun-sanan ("aina kun", ei "aina kuin"). Lahde: ohjepankki "Konjunktiot:
  kun vai kuin?" (luettu 2026-11-25).
- Listat sivun taulukosta: kuin-suunta {aivan, ikaan, niin, samoin, sama,
  samaa, samanlainen, samanarvoinen, erilainen, ennen} + kun, kun-suunta
  {heti, silloin, sitten, asti, jalkeen, kerran} + kuin ("aina kuin" on
  myos oikea vertailu: "aina kuin lapsi", joten se poistettiin listasta
  arvostelun perusteella). Vain suorat
  sanaparit ilman valimerkkia liputetaan.
- Molempia sallivat liitot (samaan aikaan, samalla, sen aikaa, sita mukaa,
  sikali kun/kuin) ohitetaan tietoisesti; samoin "niin kauan kun/kun".
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa. Savutesti 0 vaaraa / 41;
  208 testia lapi; ruff F puhdas.
- Versio 0.1.29. Stacked PR:n #60 (typo-sanapari) paalle.

## 2026-11-26: TYPO_SANAPARI (v0.1.28, stacked on #59)

- Uusi warning-saanto: kiteytyneen sanaparin yhteen/erilleen kirjoitus.
  Lahde: ohjepankki "Yhdyssana vai ei: nurin pain vai nurinpain? -
  Kiteytyneet sanaparit" (luettu 2026-11-25).
- Erilleen-lista (10 muotoa: itseasiassa -> itse asiassa, kokoajan,
  aikalailla, kokolailla, paikanpaalla, kaupanpaalle, samantien,
  todenteolla, ensikertaa, vahanvalia) poimittu sivun listasta; Voikko
  hyvaksyy nama virheelliset yhteenkirjoitetut muodot, joten SPELL ei
  niita tavoita. Yhteen-lista (6 paria: edes takaisin -> edestakaisin,
  jalki kateen, nimen omaan, poikki pain/puolin/teloin).
- Vain parit ilman ~-merkintaa (tasavartaiset vaihtoehdot ohitetaan,
  esim. nurin pain ~ nurinpain, itsestaan selva ~ itsestaanselva).
- Skipattu tietoisesti: pikkutytto-sivu (molemmat kirjoitustavat
  sallittuja monissa tapauksissa).
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa. Savutesti 0 vaaraa / 41;
  200 testia lapi; ruff F puhdas.
- Versio 0.1.28. Stacked PR:n #59 (comma-mita-sita) paalle.

## 2026-11-25: PUNCT_COMMA_MITA_SITA (v0.1.27, stacked on #58)

- Uusi warning-saanto: tasapainoisen sanaparin (mita-sita, toisaalta-
  toisaalta, milloin-milloin, osaksi-osaksi, yhtaalla-toisaalta) jasenet
  erotetaan pilkulla ("Mita korkeammalla aurinko on, sita enemman
  altistumme"). Lahde: ohjepankki "Pilkku ja mita-sita, toisaalta-
  toisaalta" (luettu 2026-11-25).
- Rajaus: mita-sita liputetaan vain, kun ensimmaisessa jasenessa on
  komparatiivimuoto (Voikko COMPARISON=comparative), jotta tavalliset
  "mita"-alkuiset kysymykset ja "mita sita" -pronominiketjut eivat
  liputu.
- Skipattu tietoisesti: moniosaiset konjunktioilmaukset (pilkku
  valinnainen, painotusero), paitsi-myos (pilkku yleensa tarpeeton,
  valinnainen selvennys), saati (molemmat vaihtoehdot sallittuja),
  puhutteluilmaus/tarkennus (painotuksesta riippuvainen). Kaikki
  dokumentoitu candidates.md. Pilkku-ja-silla jo katettuna saannossa
  PUNCT_COMMA_RINNASTUS (v0.1.20).
- Tarkkuus: fi.wikipedia ~21k sanaa: 0 osumaa. Savutesti
  0 vaaraa / 41; 190 testia lapi; ruff F puhdas.
- Versio 0.1.27. Stacked PR:n #58 (comma-kuten) paalle.

## 2026-11-25: PUNCT_COMMA_KUTEN (v0.1.26, stacked on #57)

- Uusi warning-saanto: verbillinen kuten-jakso erotetaan paalauseesta
  pilkulla ("Sailiot ovat huonossa kunnossa, kuten kuvasta nakykin").
  Lahde: ohjepankki "Konjunktiot: kuten" (luettu 2026-11-25).
- Rajaus: 'niin kuin' -merkityksinen verbiton jakso ("Lomaile kuten
  kuninkaalliset") ei saa pilkkua, joten liputetaan vain kun kuten-sanaa
  seuraavien 5 sanan joukossa on aarellisverbi. Sama saanto kattaa myos
  'esimerkiksi'-merkityksen ("Medialaitteet, kuten TiVo, kayttavat").
- Skipattu tietoisesti: lauseenalkuinen valitettavasti/toisaalta -sivu
  (molemmat vaihtoehdot sallittuja; dokumentoitu candidates.md).
- Tarkkuus: fi.wikipedia ~21k sanaa: 6 osumaa, kaikki tosia
  (esimerkki-kuten ilman pilkkua wikipedian proosassa). Savutesti
  0 vaaraa / 41; 180 testia lapi; ruff F puhdas.
- Versio 0.1.26. Stacked PR:n #57 (comma-titles) paalle.

## Kehitysjono (TDT-löydökset 2026-11-03, ei viritetty)

- NEG_CONNEGATIVE: puhekielen "et" (=että) jäsentyy kieltoverbiksi ->
  vääriä osumia etta-sivulauseissa. Harkinta: älä liputa, jos "kieltoverbin"
  jälkeen seuraa pronominisubjekti (mä/sä/se/ne) + ei 2.pers. verbi.
- NEG_CONNEGATIVE: verbiketjut ("ei voisi maksaa") - hyväksy konditionaali/
  modaalikonnegatiivi ensimmäisenä ja pysähdytä.
- SV_AGREEMENT: eksistentiaalilauseen partitiivimonikon subjekti on oikein
  yksiköllisen verbin kanssa; sääntö parittaa joskus väärän subjektin.
  Vaatii joko tarkemman jäsennyksen tai parsituen (Turku parser -taso).
- DOUBLE_WORD: interjektiotoisto ("hip hip hurraa") - harkitse style-tasoa
  tai tunnettujen interjektioiden varausta.

## 2026-11-04: bundled extension stack recovery

- Integrated the surviving #9 merge commit from local-oxt onto current main,
  preserving #5 description/setup hints, #6 project metadata and lockfile,
  and #7 server preflight. #8 had closed without bringing the engine to main.
- Packaging workflow is now manual-only: no automatic Actions builds or
  uploads while account-wide artifact-storage cost clearance is pending.
- macOS LibreOffice integration and correction application remain unverified;
  the already-delivered bundled test package still awaits the user's test.
- See the integration PR for local test/evaluation results and environment
  limitations. No agent merge to main or replacement package release.

## 2026-11-05: Mac bundled-package crash

- Fix staged dylib signing order and reject stale signatures in final OXT.
- Added cross-platform page-hash regressions; real Mac host harness added.
- Pending: run codesign on macOS, produce the replacement only when build
  costs are cleared, run the actual LibreOffice Mac host/GUI gates, and verify
  correction application. Existing shipped OXT is a failed build, not ready.

## 2026-11-05: optional style advice

- Added opt-in actor clarity and explicit narrator/reader consistency profiles.
- Local only, no auto-rewrites; ambiguous and quoted/code-like text skipped.
- Added CLI/API profile and Writer settings dialog; grammar diagnostics win.
- Full Linux suite: 142 passed, 6 skipped (final style branch).
- Baseline smoke: unchanged detections, 0 unexpected flags / 28 clean sentences.
- Installed Linux UNO menu/dialog visually checked; Save and subsequent callback pass.
- Mac settings/menu GUI still unverified. No release or human merge performed.
- Details and deliberate gaps: docs/style-advice.md.

## 2026-11-05: token management hardening (Sentinel)

- Kovennus: `_validate_app_name` `punakyna/tokenfile.py`:ssa muutettu
  sallijalistapohjaiseksi (`^[a-zA-Z0-9](?:[a-zA-Z0-9_\-\.]{0,62}[a-zA-Z0-9])?$`).
  Torjuu ohjausmerkit (CRLF), piilotiedostot, välimerkit ja liian pitkät tunnisteet.
- Testit: `tests/test_api_hardening.py` laajennettu kattamaan sallijalistan
  rajatapaukset (134 yksikkötestiä hyväksytty).
- Seuraavaksi: sovellusten oikeuksien hienojakoisempi rajaus ja audit-loki.

## 2026-11-05: Host header validation hardening (Sentinel)

- Kovennus: `_valid_host_header` `punakyna/api.py`:ssa tarkistaa loopback-isännän
  ja portin numeerisuuden sekä arvoalueen (1-65535). Sallii oikein `[::1]` ja `::1`
  ilman porttia sekä torjuu `127.0.0.1:evil` kaltaiset vääristymät.
- Testit: `tests/test_api_hardening.py` päivitetty kattamaan rajatapaukset.

## 2026-11-07: Security response headers enhancement (Sentinel)

- Parannus: lisätty `X-Content-Type-Options: nosniff` ja `X-Frame-Options: DENY`
  HTTP-palvelimen vastauksiin (`punakyna/api.py`).
- Torjuu MIME-tyypin nuuskimisen ja selaimen kehysupotuksen / clickjacking-riskit.
- Testit: `tests/test_api_hardening.py` päivitetty kattamaan turvaotsakkeet.

## 2026-11-08: Fallback error handling & server banner hardening (Sentinel)

- Kovennus: `send_error` ylikirjoitettu `punakyna/api.py`:ssa palauttamaan JSON-virheviesti
  turvaotsakkeilla (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`) oletus-HTML-virhesivujen sijasta.
- Kovennus: `version_string` ylikirjoitettu palauttamaan vain `Punakyna/0.5` ilman alustan
  tai Python-version paljastamista `Server`-otsakkeessa.
- Testit: `tests/test_api_hardening.py` laajennettu käsittelemättömien metodien ja bannerin testauksella.

## 2026-11-09: Token loading application identifier validation (Sentinel)

- Kovennus: `load_all_tokens` `punakyna/tokenfile.py`:ssa validoi tiedostonimet
  kutsumalla `_validate_app_name`, jolloin piilotiedostot ja epäkelvot tiedostonimet
  ohitetaan automaattisesti eivätkä toimi tunnistautumisessa.
- Testit: `tests/test_api_hardening.py` laajennettu varmistamaan epäkelpojen tiedostojen ohitus.

## 2026-11-09: Client loopback destination host validation (Sentinel)

- Kovennus: `punakyna/client.py`:n `check`-funktio validoi kohteen `host`-osoitteen
  ja sallii vain loopback-osoitteet (`127.0.0.1`, `localhost`, `::1`, `[::1]`).
  Torjuu paikallisen Bearer-tunnuksen ja dokumenttitekstin vuotamisen ulkoverkkoon.
- Testit: `tests/test_client.py` päivitetty kattamaan ei-loopback-osoitteiden hylkäämisen.
## 2026-11-10: Connection close on invalid Content-Length (Sentinel)
- Kovennus: `punakyna/api.py`:ssa epäkelpo Content-Length sulkee yhteyden (`Connection: close`,
  `close_connection = True`) ja tyhjentää saapuneen puskurin (`_drain_available`).
  Torjuu HTTP-yhteyden desynkronisaation ja request smuggling -riskin pysyvillä yhteyksillä.
- Testit: `tests/test_api_hardening.py` laajennettu kattamaan yhteyden sulkeminen virheellisellä Content-Lengthilla.

- Next: keep the loopback rejection regression tests passing when changing client destination parsing or transport.
- v0.1.17 (2026-11-22): TYPO_NUMBER_GROUP (5603075 -> 5 603 075) ja ABBR_SS_VV
  (ss. -> s., vv. -> v.). Katso AGENTS.md. Seuraavaksi: pilkku mutta/vaan
  (kokonainen paalause seuraa), eaa./eKr. luettu eika ole saantoaineisto.
- v0.1.18 (2026-11-22): PUNCT_COMMA_MUTTA_VAAN (pilkku ennen mutta/vaan +
  kokonaista paalausetta). Katso AGENTS.md.
- v0.1.1 (2026-11-07): PERFECT_PASSIVE_PARTICIPLE-saanto ("olen menty" -> "olen mennyt"; VISK §1292, §530). Katso AGENTS.md.
- v0.1.2 (2026-11-07): sääntörekisteri + kattavuuskartta (docs/coverage-map.md); ei toiminnallisia muutoksia.

- LibreOffice update feed (2026-11-07): description.xml update-information, make_update_xml.py, update-feed.yml; first real check needs a published full release. Version 0.1.3.
- v0.1.4 (2026-11-07): SV_NUMBER_NONOLLA (yksikkösubjekti + monikkoverbi), PERFECT_PASSIVE_PARTICIPLE-taulukko laajennettu ja testattu Voikkoa vasten. Katso AGENTS.md.
- v0.1.5 (2026-11-07): NUM_NOUN_CASE (kolme lapsi -> kolme lasta; VISK §789, §773). Katso AGENTS.md.
- v0.1.6 (2026-11-07): STYLE_SENTENCE_LENGTH + --profile virkakieli (opt-in). Katso docs/style-advice.md, AGENTS.md.
- v0.1.7 (2026-11-07): ATTR_AGREEMENT (isot talo -> isot talot; VISK §1302, §582). Katso AGENTS.md.
- v0.1.8 (2026-11-07): TYPO_PERCENT_SPACE, TYPO_CURRENCY_SPACE, TYPO_CLOCK_FORMAT, TYPO_ABBR_DOT (ohjepankki). Katso docs/ohjepankki-candidates.md, AGENTS.md.
- v0.1.9 (2026-11-08): API: virhevastaus sulkee yhteyden, HEAD ilman runkoa (#29:n katselmoinnin korjaukset). Katso AGENTS.md.
- v0.1.10 (2026-11-08): TYPO_DECIMAL_POINT (ohjepankki, desimaaliluvut). Seuraavaksi: ajatusviiva lukuvälillä (20-30 -> 20–30), päivämäärät.
- v0.1.11 (2026-11-08): opt-in debug-loki ja virhetyyppikokeilu LibreOffice-adapteriin (smear-vika Spelling-dialogissa). Oletus ei muutu.
- v0.1.12 (2026-11-08): update-feed siirretty kiinteään update-feed-julkaisuun (releases/latest ei toimi luonnos-/esijulkaisuille).

- v0.1.13 (2026-11-08): TYPO_RANGE_HYPHEN (ohjepankki, ajatusviiva rajakohdissa). Seuraavaksi: päivämäärämuodot (12/5/2025, ISO 2025-12-24). Katso AGENTS.md.

- v0.1.14 (2026-11-08): TYPO_DATE_FORMAT (ohjepankki, päiväys pistein; ISO ja kauttaviiva liputetaan). Seuraavaksi: numeroiden ryhmittely, ss./vv. Katso AGENTS.md.

- v0.1.15 (2026-11-08): TYPO_RANGE_HYPHEN-tarkistusten tarkennukset (yhtälöt, ISSN-tunnukset). Katso AGENTS.md.

- v0.1.16 (2026-11-08): yhtälösuoja sallii muuttujatermit (x+y) ja yläindeksieksponentit (x²). Katso AGENTS.md.

## 2026-12-05: pilkkukorjauksen alue kattaa edeltävän välin (v0.1.30)

- Tehty: ", <sana>" -korjaukset (SUBORD, RELATIVE, RINNASTUS, MUTTA_VAAN)
  alkavat sanaa edeltävästä välistä (`_gap_start`), joten korjaus ei jätä
  välilyöntiä pilkun eteen.
- Seuraavaksi: julkaise 0.1.30 (tag v0.1.30 → macos-app.yml).
