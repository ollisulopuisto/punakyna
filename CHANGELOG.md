# Changelog

## Unreleased

- **5 new verified rules + 6 rule expansions (66 rules: 62 `verified`, 0 `chapter`, 4 `engine`):**
  - Added `ADPOS_PRON_PART` (`ilman minä` → `ilman minua`, `sinä varten` →
    `sinua varten`, `vailla minä` → `vailla minua`; `error`, VISK §692, §699,
    §1234).
  - Added `TYPO_CURRENCY_ORDER` (`€10` / `€ 10` / `€1 000` → `10 €` /
    `1 000 €`; `warning`, `rahasummat`).
  - Added `TYPO_DATE_MONTH_CASE` (`15. tammikuu` → `15. tammikuuta`; `warning`,
    `ajanilmaukset-paivays-ja-vuosiluku`, runs on full text because Voikko
    splits sentences after day ordinals).
  - Added `TYPO_SLASH_SPACE` (`km / h` → `km/h`, `€ / kg` → `€/kg`,
    `l / min` → `l/min`; `warning`, `vinoviiva`).
  - Added `STYLE_JA_TAI` (`ja/tai` / `ja / tai` → `tai`; `style`,
    `konjunktiot-merkintatapa-ja-tai`).
  - Fixed `NEG_CONNEGATIVE` gap for plural/jussive negative imperatives
    (`älkää`, `älköön`, `älkööt`, `älkäämme`; VISK §118): now flags
    `"Älkää tee sitä."` and `"Älkää tulkaa tänne."` while allowing
    `"Älkää tehkö"`, `"Älköön tehtäkö"`, `"Älä tee"`.
  - Expanded `NUM_NOUN_CASE` to catch plural nominative after numerals 2–19 and
    digits 2–999 (`"Kaksi talot"`, `"Kolme lapset"`, `"Hän osti 5 kirjat"`).
  - Expanded `TYPO_DATE_FORMAT` to flag leading zeros in ascending Finnish
    dates (`03.04.2025` / `1.02.2025` → `3.4.2025` / `1.2.2025`, `style`).
  - Expanded `TYPO_NUM_HYPHEN` with 29 common digit-compound adjective stems
    (`henkinen`, `kerroksinen`, `osainen`, `metrinen`, `litrainen`, `ovinen`,
    `kielinen`, etc.).
  - Expanded `WORD_DOUBLE_COMP` beyond singular nominative (skipping plural
    partitive homographs like `"enemmän parempia ideoita"`) and
    `TYPO_ABBR_DOT` with `vrt` (`vrt.`).

- `NEG_NUMBER` finds a wrong negation after `minä`, `sinä` and `hän` too
  (`"Minä ei tule"` → `en`), and corrects `"He ei"` to `eivät`; it suggested
  `eivat`. It no longer flags a contrast after a comma (`"Se olin minä, ei hän"`)
  or a coordinated subject (`"Sinä ja minä emme"`).
- **100% verified non-engine rule sources (61 rules: 57 `verified`, 0 `chapter`, 4 `engine`):**
  - Promoted `STYLE_PERSON` (`teitittely-oletteko-kokeillut-tata/`) and
    `DOUBLE_WORD` (`VISK §1736`) to HTTP-200 `verified`.
  - Expanded `TYPO_PUNCT_SPACE` to catch missing space after `;` (skipping
    URLs and HTML entities like `&nbsp;`).
  - Expanded `TYPO_DASH_HYPHEN` to catch spaced double hyphens (` -- ` → ` – `).
  - Expanded `TYPO_SANAPARI` to preserve clitics (e.g. `"Kokoajanhan"` →
    `"Koko ajanhan"`).
  - Synced `README.md` rule-layer summary and test count.

## Unreleased (merged in #74)

- **Verified sources & expansions (61 rules total; 0 FP on 24-article fi.wikipedia sweep):**
  - Promoted `POSTP_PRON_CASE` to `verified` (VISK §687, §691) and expanded it
    from 2 to **13 genitive postpositions** (`kanssa`, `mielestä`, `luona`,
    `luokse`, `puolella`, `puolesta`, `takia`, `vuoksi`, `jälkeen`, `edessä`,
    `takana`, `mukaan`, `alla`; all 78 generated forms Voikko-verified; skips
    `mukaan lukien/luettuna`).
  - Promoted `WORD_SITA_HUOLIMATTA` to `verified` (VISK §696) and expanded it
    to cover `riippumatta` alongside `huolimatta`.
  - Added `STYLE_ETTA_QUESTION` (`"En tiedä, että tuleeko hän."` →
    `"En tiedä, tuleeko hän."`, `style`; verified
    `konjunktiot-ihmettelin-etta-selviaako-asia`).
  - Expanded `TYPO_SPACE_BEFORE_PUNCT` to catch stray spaces before `.`
    (skips `...` and `.env`-style names) and `TYPO_ABBR_DOT` to include `ks`.

## Unreleased (stacked on #72)

- **New rules (60 total in registry; 0 FP on 24-article fi.wikipedia sweep):**
  - `TYPO_NUM_HYPHEN` (`1990 luvulla` → `1990-luvulla`, `20 vuotias` →
    `20-vuotias`; skips `"10 lukua"` / `"5 luvun"` and `"10 vuotta vanha"`;
    verified against `yhdysmerkki-eli-yhdysviiva`).
  - `TYPO_PAREN_SPACE` (`( esimerkki )` → `(esimerkki)`; verified against
    `kaarisulkeet`).
  - `POSTP_PRON_CASE` (`minä kanssa` → `minun kanssani`, `hän mielestä` →
    `hänen mielestään`; `chapter` pending exact VISK section).
  - Expanded `PERFECT_PASSIVE_PARTICIPLE` (`päästä`, `pysyä`, `kadota`,
    `eksyä`, `nukahtaa`).
  - Expanded `TYPO_SANAPARI` (+13 entries: `ensiviikolla`, `ensiviikon`,
    `ensivuonna`, `viimeviikolla`, `tänäpäivänä`, `tällähetkellä`,
    `sitävastoin`, `yhtälailla`, `ennenpitkää`, `näinollen`, `senverran`,
    `kertakaikkiaan`, `tarkalleenottaen`).

## 0.1.32 (2026-12-29)

- **Refactor (`punakyna/rules.py`):** Cut `rules.py` from 2,000 to **865 lines**
  (748 non-blank, **−56.8%**) using a precomputed per-sentence `_Ctx` (shared
  lowercase tokens, word set, gaps, whitespace flags, and `add()` emitter),
  compact frozenset tables, and unified morphology predicates while preserving
  all existing guards, public exports, and test contracts.
- **Performance (`punakyna/pipeline.py`, `punakyna/rules.py`):**
  - Added bounded cross-call caches (`_ANALYZE_CACHE`, `_SPELL_CACHE`,
    `_SUGGEST_CACHE`) for the default singleton Voikko instance under
    `_ENGINE_LOCK` (caller-supplied Voikko instances stay isolated).
  - Gated every trigger-dependent rule with O(1) word-set / punctuation checks,
    skipped closed-class non-adjectives in `ATTR_AGREEMENT`, moved hot-path
    imports to module level, and skipped `VoikkoGC` on blank text.
  - Benchmark (72-line, 2,187-char doc): 24.70 ms → **10.79 ms cold** (2.3×)
    and **3.38 ms warm** (7.3×); warm single sentence 0.490 ms → **0.096 ms**
    (5.1×).
- **Memory (`punakyna/rules.py`, `punakyna/pipeline.py`, `punakyna/style.py`,
  `punakyna/voikko_gc.py`):**
  - Stripped unused Voikko analysis keys (`WORDBASES`, `STRUCTURE`, etc.) in
    `_slim_analyses()`, interned keys and repeated morphological values, and
    stored immutable tuples instead of lists (also routed `style.py` through
    `_analyze()` so it stays slim).
  - Lowered cache caps to `(4096, 8192, 1024)` and cached only top-3
    suggestions per misspelled word as a tuple (including empty results).
    Note on #70 reconciliation: for the default singleton engine
    (`voikko is None`), `_SUGGEST_CACHE` deliberately widens #70's per-document
    `suggestion_cache` to a bounded cross-call cache (evicting the oldest
    quarter past 1,024 entries) while keeping caller-supplied engines isolated
    with fresh per-call caches and preserving independent `replacements` lists
    and the `suggestion_cache` parameter name.
  - Added `slots=True` to `Suggestion`, `_Tok`, and `GcError`.
  - Streamed `voikko.sentences(text)` directly (no upfront `sentences`/`spans`
    lists), skipped `own_spans` when empty, and replaced `dataclasses.asdict()`
    with a direct dict comprehension in `suggestions_as_dicts()`.
  - Allowed `VoikkoGC` to borrow the `NativeVoikko` handle/library via the
    named `backend_voikko.get_native_handle()` accessor (avoids a duplicate
    `voikkoInit()` in `ctypes-native` mode; `close()` never terminates a
    borrowed handle).
  - Measured (`tracemalloc`): analyze cache for 142 words `211.6 KB` →
    **`82.5 KB`** (**−61%**; worst-case cap `~24.5 MB` → **`~2.4 MB`**);
    10× doc `331.1 / 387.5 KB` → **`194.0 / 234.2 KB`** (**−41% current,
    −40% peak**); 44 KB doc peak `1,274.7 KB` → **`863.1 KB`** (**−32%**);
    `NativeVoikko` + shared `VoikkoGC` adds `+1.08 MB` RSS instead of `+4.30 MB`.
- **New rules (10 added, 57 total in registry, 0 false alarms on smoke clean set):**
  - `TYPO_UNIT_SPACE` (`10kg` → `10 kg`, incl. `ms`, `min`, SI/measurement units)
  - `TYPO_ABBR_NO_DOT` (`klo.` / `nro.` / `hlö.` → `klo` / `nro` / `hlö`,
    full-text pass because Voikko splits sentences at the dot; verified against
    `lyhenteet-pisteettomat`)
  - `TYPO_SPACE_BEFORE_PUNCT` (no space before `?`, `!`, `;`, `:`; skips
    emoticons and math ratios)
  - `TYPO_PUNCT_SPACE` (missing space after `?` or `!`; skips URLs/emails)
  - `TYPO_DASH_HYPHEN` (`" - "` → `" – "`, `style`; skips bullets and math;
    verified against `ajatusviiva`)
  - `PUNCT_COMMA_SPACE` (`tuli,ja` → `tuli, ja`; skips decimals, URLs, emails)
  - `WORD_SITA_MUKAA` (`sitä mukaan kuin/kun` → `sitä mukaa kuin/kun`)
  - `WORD_SITA_HUOLIMATTA` (`sitä huolimatta` → `siitä huolimatta`)
  - `WORD_DOUBLE_COMP` (`enemmän parempi` → `parempi`)
  - `STYLE_PLEONASM` (`kuten esimerkiksi`, `siksi koska`,
    `siinä tapauksessa jos`, `siitä huolimatta vaikka`, `style`)
  - Expanded `TYPO_SANAPARI` (`ylipäänsä`, `kaiken lisäksi`, `totta kai`,
    `alun perin`, `suurin piirtein`, `muun muassa`, `sen sijaan`,
    `joka tapauksessa`, `viime kädessä`, `niin sanottu`, `viime aikoina`,
    `samaan aikaan`, `siitä huolimatta`, `sen takia`, `sitä paitsi`,
    `kaiken kaikkiaan`, `ennen kaikkea`, `niin ikään`, `loppujen lopuksi`).
    Also fixed single-word sentences (e.g. `"Itseasiassa."`) to run
    `TYPO_SANAPARI`.

## 0.1.31 (2026-12-14)

- `NUM_NOUN_CASE` huomauttaa nyt myös numeroilla kirjoitetun määrän jälkeen
  olevasta nominatiivista (esim. "osti 5 kirja"). Tarkistus koskee irrallisia
  kokonaislukuja 2–999 tavallisissa määrää ilmaisevissa yhteyksissä,
  ei esimerkiksi järjestyslukuja tai yksikkölyhenteitä.

## 0.1.30 (2026-12-05)

- **Pilkkukorjaukset (`PUNCT_COMMA_SUBORD`, `_RELATIVE`, `_RINNASTUS`,
  `_MUTTA_VAAN`):** ehdotuksen alue alkaa nyt sanaa edeltävästä välistä,
  joten ", koska" -korjauksen hyväksyminen tuottaa "kanssa, koska" eikä
  "kanssa , koska" (jonka Voikko liputti ylimääräisenä välinä). Löytyi
  Postilaatikosta. Alue ottaa mukaan vain välilyönnit, ei lainausmerkkiä
  tai sulkua. Regressiotesti: `tests/test_comma_fix_applies_cleanly.py`.

## 0.1.29 (2026-12-05)

- **macOS (`Punakynä.app`):** Self-contained Apple Silicon app bundle and DMG
  (`packaging/macos/`) with relocatable Python 3.13, `libvoikko` dependency
  closure, Finnish dictionary (`voikko-fi`), compiled Mach-O launcher,
  Developer ID signing, Apple notarization, stapling, provenance attestation,
  and GPL corresponding sources.
- **Release CI (`.github/workflows/macos-app.yml`):** Fixed GitHub Actions
  workflow-file rejection (`runner.temp` in job-level `env`), macOS Bash 3.2
  `set -u` empty-array crash when publishing non-draft releases, `SystemExit(0)`
  in `ci_collect_macos.py` aborting `build_app.py` during full release builds,
  and hardcoded `icu4c@79` source lookup when Homebrew links another ICU major
  version.
- **Postilaatikko integration:** Added embedded service mode
  (`--serve --port 0 --token-stdin --exit-with-parent`) and `punakyna` console
  entry point (`uv tool install`).
- **Rules:** Added `WORD_KUN_KUIN` (`ennen kuin` / `heti kun` fixed pairs).
  Earlier 0.1.x rule history is documented in `TODO.md` and `AGENTS.md`.
