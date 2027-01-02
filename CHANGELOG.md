# Changelog

## Unreleased

- **Grammar findings carry the fix when the fix is mechanical:** a dangling
  conjunction at the end of a sentence is reported with the correction that deletes it
  (`Osta maitoa, ja.` → `Osta maitoa.`), when a comma or a word comes before it. After
  other punctuation the deletion would leave that mark dangling (`Tämä on loppu. Ja.` →
  `Tämä on loppu..`), so those stay explanation-only. The other grammar codes keep the correction
  libvoikko already gives (capitalisation, extra space, repeated word). Codes with no
  mechanical correction (verb form, negation, the structure heuristics) still give the
  explanation only.
- **No fix that would break a token:** a URL, an email address or a path is never
  offered a correction that changes its letter case (`https://...` is not "fixed" to
  `Https://...`). The finding itself stays; only the suggestion is withheld.
- **`PERFECT_PASSIVE_PARTICIPLE` expanded (`hiihtää`, `liikkua`, `pyöriä`):** catches
  passive perfect participles after personal `olla` on three more intransitive motion
  verbs (`Minä olen liikuttu kotiin.` → `Minä olen liikkunut kotiin.`, VISK §1292, §530).

## 2027.1.1 (2027-01-01)

- **LibreOffice extension works out of the box (macOS):** the Extension Manager
  description no longer tells users to start a server or enroll a token (the
  bundled OXT never needed that). If the bundled engine fails to load, the
  in-document error now tells bundled users to reinstall the latest OXT instead
  of installing Voikko or Homebrew. The CI host test now runs in auto mode with
  no environment variables, proving the out-of-the-box path in real LibreOffice.

## 0.1.33 (2026-12-31)

- **LibreOffice extension is now part of every release.** Install
  `punakyna-full-macos.oxt` once; LibreOffice then finds new versions through
  its own extension update check. This is the first public release with a working
  update feed.
- **Capitalised typos:** a word with the same letter three times in a row
  (`Sielllä`, `Itävalllan`) is now reported as a spelling error, not as a possible name.
- **Fewer false alarms:** no comma is suggested before `sillä` when it is a pronoun
  (`Lisäksi sillä oli...`), and `esimerkiksi mm` is accepted when `mm` means millimetres.
- **`--ignore-words`:** the help now says that it also covers Kotus compound findings.
- **Releases are automatic (`.github/workflows/release.yml`, `scripts/release.py`):**
  merging a version change tests, builds, publishes and updates the feed. Fixed the second
  build that started after publishing, and a dead LibreOffice download link.

## 0.1.32 (2026-12-31)

- **Evaluation on real mistakes (PR #95: `eval/wikiedits.py`, `eval/score_wikiedits.py`):**
  corrections by Finnish Wikipedia editors, scored for precision, recall and F0.5
  (`eval/RESULTS.md`). `eval/evaluate.py` now counts `warning` findings; earlier
  "0 / 41 false alarms" figures covered only `error` and `style`.
- **Speed (PR #93, #94):** `text_stats()` uses about 30 % and HTML reports about 12 %
  less CPU time.
- **PR #92 (Wave 14 + PR #81–#91 review follow-ups):**
  - **PR #81–#91 review follow-ups (`tests/test_review_followups_92.py`):**
    - **#81 (`CHANGELOG.md`):** Removed duplicate #80 `import pytest` bullet and corrected `24/24` → `22/22` repo `.md` files.
    - **#82 (`.github/workflows/ci.yml`):** Added `fetch-depth: 0` so baseline-pinned parity tests run in CI instead of skipping.
    - **#83 (`kokopäivän`):** Verified against Kotus 2024 (`kokopäivä` is not a headword; kept `kokopäivän → koko päivän`).
    - **#84 (`punakyna/pipeline.py`):** Verified all symbols outside `_FAST_TOK_RE` group 3 tokenize as `Token.UNKNOWN (4)` in `libvoikko 4.3.3`; documented `use_shared_cache` gate and non-word `lower` behavior.
    - **#85 (`punakyna/rules.py`, `tests/test_review_followups_92.py`):** Removed `('yli', 'päätään') → 'ylipäätään'` (can match literal *"vesi nousi yli päätään"*); verified `todenperään` is not a Kotus 2024 headword while *toden perään* is a standard idiom.
    - **#87 (`punakyna/api.py`):** Updated `--no-default-token` startup message to guide users to `--enroll-app <nimi>` (`_skip_suggest` 28-char cap intentionally kept; pinned by `test_cold_suggest.py`).
    - **#88 (`.github/workflows/macos-app.yml`, `packaging/macos/build_app.py`):** `corresponding-sources` step now collects missing files and exits `1` instead of silently skipping; added `_list_staged_dylibs()` filtering `STAGING_LIBS` to regular/symlinked `.dylib` files only.
    - **#89 (`punakyna/kotus.py`):** Added `MAX_KOTUS_BYTES = 64 * 1024 * 1024` bounded download read before SHA-256 verification.
    - **#90 (`punakyna/cli.py`, `punakyna/pipeline.py`):** `--ignore-words` now filters `COMPOUND_KOTUS_*` findings; exported public `merge_suggestion_spans` and `overlaps_any` (aliases kept for compatibility) and switched `cli.py` to use them.
    - **#91 (`tests/test_review_followups_92.py`):** Added compound-noun guard tests for `suomenkielioppi` / `suomenkielinen` (`drag show` confirmed open in Kotus 2024).
  - **Wave 14 content expansion (`tests/test_content_wave14.py`, `tests/test_style_wave14.py`):**
    - **`TYPO_SANAPARI` (`punakyna/rules.py`):** `_SANAPARI_APART` 153 → **198** (+45 remaining Kotus 2024 + Voikko verified language-name compounds; **100% of unambiguous Kotus 2024 multiwords where Voikko accepts the closed join are now built-in** — only the 8 `~` dual-form variants remain). `_SANAPARI_JOIN` 17 → **16** (after removing `('yli', 'päätään')`).
    - **`PERFECT_PASSIVE_PARTICIPLE` (`punakyna/rules.py`):** `_INTRANSITIVE_NUT` 104 → **119** (+15 Voikko-verified strictly intransitive verbs).
    - **`STYLE_PLEONASM` (`punakyna/rules.py`):** Expanded 6 → **21** (+15 unambiguous pleonasms).
    - **`STYLE_OFFICIALESE` (`punakyna/style.py`):** `_SUORITTAA_VERB` 33 → **49** unique target verbs (99 nom+gen keys, +16 pairs), `_LIGHT_VERB_NOUN` 28 → **42** pairs (84 nom+gen keys, +14 pairs; 41 unique `(verb, target)`), `_IDIOMATIC_TOIMESTA_VERBS` 4 → **6** (`erota`, `luopua` added — fixes live FPs on *"Hän erosi/luopui toimesta"*).
    - **Test update (`tests/test_kotus_cli_and_nosuggest.py`):** Switched synthetic Kotus fixture word to `näin päin` / `näinpäin` (one of the 8 `~` variants permanently excluded from `TYPO_SANAPARI` and clean under `VOIKKO_GC`).
    - **Wikipedia sweep (12 articles / 50,068 words):** `standard`: `TYPO_SANAPARI` 0 hits, `PERFECT_PASSIVE_PARTICIPLE` 0 hits, `STYLE_PLEONASM` 0 hits; `virkakieli`: `STYLE_OFFICIALESE` 0 hits (0 FP across all four). `eval/evaluate.py` 0 / 41 false alarms.

- **PR #91 (Wave 13): Kotus-verified `TYPO_SANAPARI` (+53), `PERFECT_PASSIVE_PARTICIPLE` (+14), `STYLE_OFFICIALESE` (+22 pairs), and `"siinä missä"` comma guard:**
  - **`TYPO_SANAPARI` (`punakyna/rules.py`, `tests/test_content_wave13.py`):**
    Expanded `_SANAPARI_APART` from 100 → **153** (+53 Kotus 2024 + Voikko verified
    pairs, skipping `~` variants): +14 fixed expressions (`itsekukin`, `kiikunkaakun`,
    `kipinkapin`, `mullinmallin`, `nippanappa`, `tillintallin`, `paikkapaikoin`,
    `vuoronperään`, `yksintein`, `autuaaksitekevä`, `ihmeitätekevä`,
    `merkillepantava`, `sanoinkuvaamaton`, `dragshow`) and +39 language names
    (`suomenkieli`, `ruotsinkieli`, `englanninkieli`, ..., `iirinkieli`; derived
    adjectives like `suomenkielinen` and true compounds like `äidinkieli` remain
    unguarded/clean).
  - **`PERFECT_PASSIVE_PARTICIPLE` (`punakyna/rules.py`, `tests/test_content_wave13.py`):**
    Expanded `_INTRANSITIVE_NUT` from 90 → **104** (+14 Voikko-verified strictly
    intransitive verbs: `vilustua`, `uupua`, `hengästyä`, `ikääntyä`, `sokeutua`,
    `kuuroutua`, `halvaantua`, `lamaantua`, `kuihtua`, `lakastua`, `kovettua`,
    `taantua`, `kehittyä`, `vakiintua`).
  - **`PUNCT_COMMA_RELATIVE` (`punakyna/rules.py`, `tests/test_content_wave13.py`):**
    Fixed `"siinä missä"` false positive in `_r_comma_relative()`.
  - **`STYLE_OFFICIALESE` (`punakyna/style.py`, `tests/test_style_wave13.py`):**
    Expanded opt-in officialese rules by +22 pairs (44 entries, all targets
    Voikko-verified `teonsana` baseforms): +11 `_SUORITTAA_VERB` pairs and +11
    `_LIGHT_VERB_NOUN` pairs (`tehdä`/`antaa`/`asettaa`). Skipped and guarded
    `antaa todistus` → `todistaa` due to semantic mismatch.
  - **Registry & coverage map (`punakyna/registry.py`, `docs/coverage-map.md`):**
    Linked `test_content_wave13.py` to the 3 updated rule specs and regenerated
    the coverage map (81 rules: 77 verified, 0 chapter, 4 engine).
  - **Test update (`tests/test_kotus_cli_and_nosuggest.py`):** Switched synthetic
    Kotus fixture from `englanninkieli` (now caught directly by default-on
    `TYPO_SANAPARI`) to `albaniankieli`.
  - **Verification:** `fi.wikipedia` sweep (12 articles / 50,068 words):
    `TYPO_SANAPARI` 0 hits (0 FP), `PERFECT_PASSIVE_PARTICIPLE` 0 hits (0 FP),
    `PUNCT_COMMA_RELATIVE` 7/7 true positives (0 FP, `"siinä missä"` eliminated).
    `eval/evaluate.py` 0 / 41 false alarms.

- **PR #90: `--kotus`/`--no-suggest` CLI & API wiring, Roadmap #4 negated subordinate commas, and `PunakynaSpellServer.swift` loopback client:**
  - **CLI/API/client wiring (`punakyna/cli.py`, `punakyna/api.py`, `punakyna/client.py`, `docs/cli-and-api.md`, `tests/test_kotus_cli_and_nosuggest.py`):**
    Added opt-in `--kotus`, `--kotus-splits`, `--kotus-dir DIR` (loads once per
    run, exit `2` on missing/corrupt index, respects Markdown masking and span
    dedup), `--no-suggest` (`use_suggest=False`), and validated API/client
    `use_suggest` bool (`400` on invalid value; omitted when `True` in client).
  - **Roadmap #4 comma expansions (`punakyna/rules.py`, `tests/test_comma_wave12.py`):**
    Added 30 unambiguous negated subordinate conjunctions (`ettei`/`jottei`/`vaikkei`/`koskei`/`elleivät`/`jolleivät`
    paradigms) to `_SUBORD`, 4 homograph-guarded forms (`kosken`/`kosket`/`koskemme`/`koskette`)
    in `_SUBORD_KOSKEI_AMB` with `_is_koskei_conneg()`, and `jona`/`joksi` to
    `_REL_PLAIN`. Wikipedia sweep (12 articles / 50,068 words): 0 false
    positives from any new form.
  - **macOS `Punakyna.service` loopback client (`adapters/macos/Punakyna.service/PunakynaSpellServer.swift`, `README.md`, `tests/test_macos_spellserver.py`):**
    Replaced `TODO(Mac)` stubs with `OffsetMap` (O(n) UTF-16 `NSRange` ↔
    Unicode scalar conversion), `TokenStore` (`lstat` + `O_NOFOLLOW` + `fstat`,
    exact `0o600`, min len 32), `LoopbackClient` (strict `127.0.0.1`, ephemeral
    session, no proxies/cookies, 2.0 s timeout, 4 MiB cap, redirect blocker),
    and real `findMisspelledWordIn` / `suggestGuessesForWord` / `checkGrammarIn`
    delegate methods. Passes Swift 6.1.2 `-warnings-as-errors` and 11 live
    loopback/offset/security pytest tests.
  - **Test fix (`tests/test_repetition_style.py`):** Changed hardcoded `== 79` /
    `== 75` assertions to `>= 79` / `>= 75` (matching `test_batch7_rules.py`).

- **Roadmap #3: CC BY 4.0 Kotus *Nykysuomen sanalista* external importer & compound-error prototype:**
  - **`punakyna/kotus.py`, `scripts/import_kotus.py`, `tests/test_kotus_compounds.py`:**
    External-only importer for `https://kaino.kotus.fi/lataa/nykysuomensanalista2024.txt`
    (CC BY 4.0, SHA-256 verified: `bfa3d6a6…4473cb3`; writes `kotus_index.json` +
    `ATTRIBUTION.txt` to `$PUNAKYNA_DATA/kotus` or `~/.cache/punakyna/kotus`,
    refusing git repo paths by default; zero third-party data committed).
  - **Opt-in compound prototype (`check_compounds_kotus()`):**
    - `COMPOUND_KOTUS_APART` (default on in prototype, `severity='info'`):
      297 official 2-word Kotus multiword entries whose closed join is not a
      Kotus headword (113 wrongly accepted by `voikko.spell()`, e.g.
      `suomenkieli` → `suomen kieli`, `englanninkieli` → `englannin kieli`,
      `niinkuin` → `niin kuin`).
    - `COMPOUND_KOTUS_JOIN` (`include_splits=True`, opt-in advisory): flags
      space-separated pairs forming a Kotus headword (`tieto kone` → `tietokone`),
      skipping stopwords, short words, and official multiword entries.
  - **Measured precision on real Kotus 2024 (104,261 headwords, 297 apart pairs):**
    - `eval/smoke_clean.jsonl` (41 sentences): `0` apart, `0` join hits.
    - `fi.wikipedia` (12 articles / 50,068 words): `COMPOUND_KOTUS_APART` **1/1
      true positive** (`niinkuin` → `niin kuin` in *Matematiikka*), **0 false
      positives**; `COMPOUND_KOTUS_JOIN` 14 hits (mix of true catches like
      `Kaupungin osa` → `Kaupunginosa` and ambiguous/proper-name cases like
      `Lapuan liike` and `Suomen ruotsalainen`, confirming why join mode stays
      opt-in advisory).

- **App-side #5 (native integrations, packaging & CI) + #3/#6 doc refresh:**
  - **macOS `Punakyna.service` (`adapters/macos/Punakyna.service/`, `tests/test_macos_spellserver.py`):**
    Added `@objc(PunakynaSpellDelegate)` + `NSSpellServerDelegate` conformance,
    matched `NSSpellServer.h` signatures, kept `delegate` alive via
    `withExtendedLifetime(delegate)`, added valid `Info.plist` (`plutil -lint: OK`),
    and documented compile/typecheck steps. Passes
    `swiftc -parse-as-library -typecheck -warnings-as-errors` (Apple Swift 6.1.2,
    zero warnings). Interactive Spelling-panel runtime check still pending.
  - **Browser packaging (`adapters/browser/`, `tests/test_browser_manifest.py`):**
    Set `chmod +x` on `native_host.py`, added stdlib-only
    `install_manifest.py` (separate Chrome/Chromium `allowed_origins` vs
    Firefox `allowed_extensions`, strict ID validation, dry-run stdout default,
    exclusive-create `--install` / atomic `--force`), and updated stale READMEs.
  - **macOS packaging/CI & docs (`.github/workflows/macos-app.yml`, `.github/workflows/build-full-oxt.yml`, `packaging/macos/build_app.py`, `adapters/libreoffice/xproofreader/README.md`, `docs/macos-integration.md`, `docs/research.md`, `tests/test_macos_packaging_fixes.py`):**
    Added `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true` to both workflows, passed
    `--no-dmg` before notarization, included `build-recipe/`/`SOURCES-README.md`/`licenses/`
    in `Punakyna-corresponding-sources.tar.gz`, cleaned up unused `glob` and
    unclosed `open()`, bumped `build-full-oxt.yml` to `actions/checkout@v6`,
    removed redundant `collect.stage_dylibs()` call in `build_app.py`, added
    `voikko-fi 2.6` source build docs, refreshed `docs/macos-integration.md`,
    and recorded Kotus *Nykysuomen sanalista* **CC BY 4.0** licensing in
    `docs/research.md`.

- **App-side #7 (cold `voikko.suggest()`) & #6 (per-app enrollment proper):**
  - **Cold `voikko.suggest()` (`punakyna/pipeline.py`, `tests/test_cold_suggest.py`, `tests/test_pipeline_perf.py`):**
    Added `_skip_suggest(w)` skipping `voikko.suggest()` (not `voikko.spell()`)
    for dotted domains/filenames, `snake_case`, multi-hump CamelCase,
    leading/trailing hyphen fragments, and `>28`-char tokens. Added
    `use_suggest=True` on `check_text()` (`False` skips all `voikko.suggest()`
    calls without poisoning `_SUGGEST_CACHE`). Cold `README.md` (5-run median):
    default `1545.07 → 1312.13 ms` (`−15.1%`, calls `220 → 168`, `−23.6%`);
    `use_suggest=False` `1545.07 → 202.58 ms` (`−86.9%`, `7.6×`). All 453
    findings preserved.
  - **Per-app enrollment proper (`punakyna/tokenfile.py`, `punakyna/client.py`, `punakyna/api.py`, `punakyna/cli.py`, `ROADMAP.md`, `tests/test_enrollment_proper.py`):**
    Added `load_all_tokens(include_default=...)`, `client.check(app=...)`
    (reads via `read_app_token()` without auto-creating; Finnish `--enroll-app`
    hint on missing/invalid token), `--no-default-token` strict mode wired to
    `serve(allow_default_token=...)` and `--list-apps`, and clean `TokenError`
    exit `2` handling in CLI. Updated stale `api.py` `HUOM_TURVAMALLI` and
    `ROADMAP.md` enrollment status.

- **Wave 11: Browser extension UX polish & `ignore_words` fast-path:**
  - **Browser extension (`adapters/browser/extension/background.js`, `tests/test_browser_adapter.py`):**
    Displayed up to 3 replacement chips (`→ ...`) and `Pitkät (>15): X` in the
    floating summary panel (strictly via `textContent`, zero `innerHTML`; DOM
    & XSS tests run via `node`, skipping cleanly if absent).
  - **Pipeline `ignore_words` fast-path (`punakyna/pipeline.py`, `tests/test_pipeline_ignore_fastpath.py`):**
    Precomputed `ignore_words_lower` once as a `frozenset` (handling single-use
    generators) and skipped `voikko.spell()` / `voikko.suggest()` for ignored
    tokens immediately (spy-verified `ignored: 3 → 0` calls; also prevents
    suppressed `SPELL`/`SPELL_UNKNOWN` spans from accidentally masking
    overlapping `VOIKKO_GC`/style/grammar diagnostics).

- **Wave 10: Batch 9 rules (100 apart + 17 joined + 90 verbs), `client.py` hardening, and workbench filter recovery:**
  - **Batch 9 rules (`punakyna/rules.py`, `punakyna/registry.py`, `docs/coverage-map.md`, `tests/test_batch9_rules.py`):**
    Expanded `_SANAPARI_JOIN` (5 → **17**, +12), `_SANAPARI_APART` (86 → **100**,
    +14), and `PERFECT_PASSIVE_PARTICIPLE` / `_INTRANSITIVE_NUT` (78 → **90**,
    +12). All entries verified with `libvoikko` and screened against Kotus
    `~` variants / valid compound ambiguities.
  - **Client hardening (`punakyna/client.py`, `tests/test_client_hardening.py`):**
    Added `MAX_RESPONSE = 4 MiB` bounded reads (`_read_json()`) in `check()`
    and `rules()`, and `_base_url()` IPv6 bracket formatting (`::1` →
    `http://[::1]:<port>`).
  - **HTML workbench filter recovery (`punakyna/report.py`, `tests/test_report_workbench.py`):**
    Added `#pk-filter-count` (`Näytetään X / Y havaintoa`, `aria-live="polite"`)
    and `#pk-no-matches` with **Näytä kaikki** (`#pk-reset-filters`) reset
    button (hidden in `@media print`, zero `innerHTML`).

- **Wave 9: HTML workbench long-sentence `.stats` chip, docs sync, `virkakieli` sweep, and Bolt #9 (`pipeline.py`):**
  - **HTML workbench `.stats` chip & docs sync (`punakyna/report.py`, `tests/test_report_workbench.py`, `docs/cli-and-api.md`, `TODO.md`):**
    Surfaced `long_sentences_gt15`, `long_sentence_pct_gt15`, and
    `long_sentences_gt22` inside `.stats`, and documented Wave 8 workbench
    controls (**Hyväksy näkyvät**, **Vertaa muutoksia** diff, `#pk-rule-filter`,
    `#pk-search`, clickable `<mark>` ↔ `.issue`) and new `stats` JSON fields.
  - **`virkakieli` Wikipedia sweep (`scripts/wiki_sweep.py --profile virkakieli --json`, 12 articles / 50,068 words):**
    **0 hits / 0 false positives** across `ABBR_SS_VV`, `STYLE_ABBR_KTS`,
    `STYLE_ETTA_QUESTION`, `STYLE_JA_TAI`, `STYLE_OFFICIALESE`,
    `STYLE_PERCENT_UNIT`, and `STYLE_PLEONASM`.
  - **⚡ Bolt #9 (`punakyna/pipeline.py`, `tests/test_pipeline_perf.py`, `.jules/bolt.md`):**
    Added `_fast_tokenize_sentence()` (pure-Python compiled regex fast path for
    the safe ASCII/Finnish subset, skipping `.lower()` on non-WORD tokens)
    when `voikko is None`, falling back to `voikko.tokens()` on tricky Unicode
    or punctuation sequences. 11-round single-process interleaved A/B vs
    `3ca0443` (M1 Max, Python 3.13.11, `libvoikko 4.3.3`): `tok_readme`
    `19.36 → 10.08 ms` (`−47.9%`, `1.92×`), `tok_dirty` `3.97 → 1.54 ms`
    (`−61.1%`, `2.57×`), `check_readme_warm` `132.07 → 110.28 ms` (`−16.5%`,
    `1.20×`), `check_dirty_warm` `30.88 → 27.96 ms` (`−9.4%`, `1.10×`). Parity
    pinned to commit `3ca0443` plus frozen golden sanity checks.

- **Batch 8 rule expansions, interactive HTML workbench diff/accept-visible, and stats/`wiki_sweep.py` upgrades:**
  - **Batch 8 rules (`punakyna/rules.py`, `punakyna/registry.py`, `docs/coverage-map.md`, `tests/test_batch8_rules.py`):**
    Fixed `_NUM_HY_HINT` missing `'sien'` (`3 bittisien` → `3-bittisien`),
    expanded `PERFECT_PASSIVE_PARTICIPLE` (60 → **78** Voikko-verified
    strictly intransitive verbs, +18), and expanded `TYPO_SANAPARI` (62 → **86**
    Voikko-accepted always-separate Kotus pairs, +24).
  - **HTML workbench upgrades (`punakyna/report.py`, `tests/test_report_workbench.py`):**
    Added bidirectional `<mark>` ↔ `.issue` click navigation, **Hyväksy
    näkyvät** (`#pk-accept-visible`, accepts only currently filtered items),
    and codepoint-safe inline diff view (**Vertaa muutoksia**, `<del>`/`<ins>`,
    strictly `createElement`/`textContent`, zero `innerHTML`).
  - **Stats & Wikipedia sweep (`punakyna/stats.py`, `scripts/wiki_sweep.py`, `tests/test_stats_wave8.py`):**
    Added `long_sentences_gt15`, `long_sentences_gt22`, and
    `long_sentence_pct_gt15` to `text_stats()` / `format_stats()`; added
    `--json`, `--profile`, and `--samples` to `scripts/wiki_sweep.py`.
  - **Wikipedia sweep (12 articles / 50,068 words):**
    `PERFECT_PASSIVE_PARTICIPLE`, `TYPO_SANAPARI`, `TYPO_NUM_HYPHEN`: **1/1 true
    positive** (`3,5 litraisella` → `3,5-litraisella`), **0 false positives**.

- **Adapter `detect_repetition` parity, HTML workbench rule filter/search, and Bolt #8 (`rules.py` hot-path):**
  - **Adapter parity (`adapters/browser/native_host.py`, `adapters/libreoffice/xproofreader/punakyna_style_settings.py`, `tests/test_browser_adapter.py`, `tests/test_lo_features.py`):**
    Added `detect_repetition` (`STYLE_REPETITION`) validation and pass-through
    to the browser native host, plus the checkbox and backwards-compatible
    `build_profile()`/`resolve_dialog_profile()` support in the LibreOffice
    style settings dialog (non-overlapping widget geometry verified; preset
    switches consistently reset all style rule toggles including
    `detect_repetition` while preserving `narrator`/`reader`).
  - **HTML workbench filters & search (`punakyna/report.py`, `tests/test_report_workbench.py`):**
    Added frequency-sorted rule-ID dropdown (`#pk-rule-filter`), live text
    search (`#pk-search`, `/` focus, `Escape` clear+blur), and compact
    keyboard shortcut hint (`.wb-shortcuts`). AND-composes across severity,
    rule ID, and search for both `.issue` cards and `<mark>` dimming (hidden
    in `@media print`, zero `innerHTML`, zero external deps).
  - **⚡ Bolt #8 (`punakyna/rules.py`, `tests/test_rules_perf.py`, `.jules/bolt.md`):**
    Replaced leading-lookbehind full-text regexes with `str.find()`-anchored
    scanners (`_iter_colon_sp`, `_iter_sp_before`, `_iter_paren_r`,
    `_iter_anchored_digits`), stripped leading lookbehinds with 1-char guards,
    and tightened `_RE_NUM_HY` / `_RE_ABBR` / `_RE_PERCENT` / `_RE_UNIT_NODOT`
    gates (retaining `_blank_before()` O(1) backward scan from PR #80).
    11-round single-process interleaved A/B (M1 Max, Python 3.13.11,
    `libvoikko 4.3.3`): `_check_fulltext_typo(README.md)` `12.2657 → 3.4780 ms`
    (`−71.6%`, `3.53×`), `TODO.md` `54.9017 → 21.1262 ms` (`−61.5%`, `2.60×`),
    `dirty_20p` `1.0128 → 0.5367 ms` (`−47.0%`, `1.89×`),
    `check_typography(README.md)` `5.2963 → 4.0490 ms` (`−23.6%`, `1.31×`),
    `check_text(README.md)` `111.3106 → 102.3889 ms` (`−8.0%`, `1.09×`). Parity
    tests pinned to pre-Bolt #8 commit `9576f94` plus frozen golden cases.

- **PR #80 review fixes (Round 2, `2d3815b`):**
  - **CI red fixed:** `tests/test_report_workbench.py` calls `pytest.skip('node puuttuu')`
    but never imported `pytest` (ruff `F821`), which is the step that failed run
    `52775967592`; on a machine without `node` the test raised `NameError` instead
    of skipping.
  - **One suggestion per span for `m2`/`m3`:** `m2|m3` left `_RE_UNIT_SP`, so tight
    `50m2` no longer produces both `TYPO_UNIT_SPACE` (`50 m2`) and `TYPO_UNIT_POWER`
    (`50 m²`). Accept-all now converges in a single pass.
  - **Linear prefix check in `_check_fulltext_typo`:** the per-match
    `_RE_BLANK_BEFORE.search(text[:m.start()])` slice (O(n²): 616.6 ms for 8000 `..`
    matches) is replaced by a bounded backward scan (`_blank_before`), 13.4 ms for
    the same input.
  - **`scripts/bench.py` reproducibility:** missing corpus files are reported
    (`metadata.warnings` + stderr) instead of dropped silently, and
    `metadata.git_dirty` marks runs made on an uncommitted tree.
  - **Workbench dead ends:** **Tyhjennä** is enabled whenever there is something to
    reset, including rows whose span is invalid, and `j`/`k`/`a`/`i` no longer fire
    while a button or link has focus.
- **Paragraph-level `STYLE_REPETITION` (79 total: 75 `verified`), CLI `--version`/`--only-rules`/`--detect-repetition`, docs sync, and Bolt #7:**
  - **`STYLE_REPETITION` (`punakyna/style.py`, `punakyna/pipeline.py`, `punakyna/registry.py`, `tests/test_repetition_style.py`):**
    Opt-in (`detect_repetition: bool = False`) paragraph-level rule flagging 3+
    consecutive sentences in the same paragraph starting with the same content
    word (min length 3, skipping 56 Finnish stopwords, digits, and
    quoted/code sentences; yields to grammar/spelling diagnostics). Registry:
    **78 → 79 rules** (`75 verified`, `0 chapter`, `4 engine`).
  - **CLI UX & docs (`punakyna/cli.py`, `docs/style-advice.md`, `docs/cli-and-api.md`, `tests/test_cli_wave6.py`):**
    Added `-V`/`--version`, `--only-rules` allowlist filter, and
    `--detect-repetition`. Fixed stale LibreOffice preset note in
    `docs/style-advice.md` and documented interactive HTML workbench features
    and new CLI flags in `docs/cli-and-api.md`.
  - **⚡ Bolt #7 (`punakyna/markdown_mask.py`, `tests/test_mask_perf.py`):**
    Replaced `_scan_inline_code()` with a strict O(n) line-anchored scanner
    (fast-paths backtick-free lines and single-backtick lines via C-level
    `str.find`, uses `_RE_BACKTICK_RUN` for multi-backtick lines). Verified
    with `scripts/bench.py --rounds 7 --json` (M1 Max, Python 3.13.11,
    `libvoikko 4.3.3`): `backtick_runs_100k` `13.7205 → 10.1285 ms` (`−26.2%`,
    `1.35×`), `TODO.md` `1.8990 → 1.6065 ms` (`−15.4%`), `README.md`
    `0.6886 → 0.6230 ms` (`−9.5%`), `unclosed_runs_100k` `4.3194 → 0.9348 ms`
    (`−78.4%`, `4.62×`, 11-round A/B), `sparse_prose_50k` `0.4241 → 0.3914 ms`
    (`−7.7%`). 100% byte-for-byte parity on 22/22 repo `.md` files + edge cases.

- **Interactive HTML editing workbench, reproducible `scripts/bench.py`, and Verified Rules Batch 7 (78 total: 74 `verified`):**
  - **Interactive offline HTML workbench (`punakyna/report.py`, `tests/test_report_workbench.py`):**
    Upgraded `--html` output into a zero-dependency, XSS-safe editing workbench
    with per-issue Accept/Ignore toggles, automatic overlap conflict disabling,
    multi-replacement `<select>`, bulk **Hyväksy kaikki** / **Tyhjennä**,
    codepoint-safe live preview (**Alkuperäinen** / **Korjattu teksti**, using
    `Array.from(text)`), **Kopioi korjattu teksti** (Clipboard API +
    `execCommand` fallback), **Lataa .txt**, and `j`/`k`/`a`/`i` keyboard
    shortcuts.
  - **Reproducible benchmark harness (`scripts/bench.py`, `tests/test_bench_script.py`):**
    Addresses PR #79 review item #25 with machine/OS/CPU/Python/`libvoikko`/git-SHA
    metadata, explicit `libvoikko` 1-slot paragraph cache flushing for cold runs,
    interleaved rounds (median/IQR/min/max), deterministic corpora, repo `.md`
    and 100 KB adversarial ReDoS inputs, `apply_fixes` scaling, and `--json`/`--quick`.
  - **Batch 7 rules & officialese expansion (78 rules: 74 `verified`, 0 `chapter`, 4 `engine`; `tests/test_batch7_rules.py`):**
    Added `TYPO_DOUBLE_DOT` (`warning`, `kolme-pistetta`) and `TYPO_UNIT_POWER`
    (`style`, `lyhenteet-pisteettomat`), expanded `_DEC_UNITS` (`°F`, `$`, `£`),
    and added 13 Kotus virkakieli `(verb, noun)` pairs to `STYLE_OFFICIALESE`
    (with `_LIGHT_VERB_NOUNS` derived dynamically).
  - **Wikipedia sweep (`scripts/wiki_sweep.py`, 12 articles / 50,068 words):**
    Recent Wave 3–6 + PR #79 rules: 1/1 true positive (`TYPO_NUM_HYPHEN`:
    `3,5 litraisella` → `3,5-litraisella`), 0 false positives. Batch 7 rules:
    1/1 true positive (`TYPO_DOUBLE_DOT`: `ym..` → `ym.`), 0 false positives.

- **Wave 4: Verified Rules Batch 6 (76 total: 72 `verified`), Bolt #6, CLI `--context`/`--max-issues`, string style presets:**
  - **Batch 6 rules & expansions (76 rules: 72 `verified`, 0 `chapter`, 4 `engine`; `tests/test_batch6_rules.py`):**
    - Added `STYLE_PERCENT_UNIT` (`2%-yksikköä` → `2 prosenttiyksikköä`,
      `style`, `prosenttimerkki`) and `TYPO_UNIT_NO_DOT` (`5 kg. ja` →
      `5 kg ja`, `warning`, `lyhenteet-pisteettomat`, full-text).
    - Expanded `PERFECT_PASSIVE_PARTICIPLE` (38 → **60** Voikko-verified
      strictly intransitive verbs, +22), `TYPO_NUM_HYPHEN` (29 → **60** stems,
      +31 + missing `_NUM_HY_HINT` entries), `TYPO_SANAPARI` (52 → **62**
      Voikko-accepted always-separate pairs, +10), `SV_NUMBER_NONOLLA`
      (`sekä X että Y <sg3 non-olla verb>`), `TYPO_CURRENCY_ORDER` (`£`), and
      `TYPO_DEGREE_SPACE` (angle degrees `90 °` → `90°`).
    - Updated `tests/test_rule_accuracy_matrix.py` (**62/62** default-on +
      **4/4** opt-in style rules verified).
  - **⚡ Bolt #6 (`punakyna/markdown_mask.py`, `tests/test_mask_perf.py`):**
    Anchored `_RE_BARE_URL` on `_RE_BARE_URL_GATE.finditer()` and tightened
    `_RE_FOOTNOTE_DEF` gate to `'[^' in text and ']:' in text`: every repo
    Markdown file **1.80×–5.67× faster** (e.g. `README.md` `−54.9%`, `TODO.md`
    `−61.0%`, `docs/threat-model.md` `−82.4%`, `synth_50k` `−34.2%`), 100%
    parity.
  - **CLI UX (`punakyna/cli.py`, `tests/test_cli_ux.py`):** Added `--context`
    (line + Unicode/tab/emoji/CRLF-aware `^^^` caret underline) and
    `--max-issues N` (truncates display after `--fail-on` evaluates all
    findings).
  - **Style preset strings (`punakyna/style.py`, `tests/test_style.py`,
    `tests/test_api_logic.py`):** `StyleProfile.from_value()` now accepts
    `"standard"`, `"writing"`, `"virkakieli"`, and `"selkokieli"` directly in
    Python and `POST /check` (unknown strings return `400`).

- **Wave 3: `libvoikko` long-doc cliff fix, Batch 5 rules (74 total: 70 `verified`), API bug fixes & docs:**
  - **Long-doc `VOIKKO_GC` cliff fix (`punakyna/pipeline.py`, `tests/test_voikko_gc_longdoc.py`):**
    Discovered two undocumented `libvoikko 4.3.3` single-paragraph limits
    (500-token GC sentence cliff causing silent `0` errors; 200-sentence cap
    truncating tail errors). Above `_GC_CHUNK_THRESHOLD = 4000`,
    `_voikko_gc_suggestions()` now chunks on blank-line breaks and safe
    sentence/whitespace boundaries with exact codepoint offsets: `README.md`
    recovered `0 → 40` hits, synthetic >15 KB docs catch tail errors cleanly,
    and short docs stay on the unsplit fast path.
  - **Batch 5 verified rules (74 rules: 70 `verified`, 0 `chapter`, 4 `engine`; `tests/test_batch5_rules.py`):**
    - Added `TYPO_PERCENT_COMPOUND` (`10-%:inen` → `10-prosenttinen`, 22
      Voikko-verified forms, `prosenttimerkki`).
    - Added `STYLE_ABBR_KTS` (`kts.` → `ks.`, `style`, skips `KTS`,
      `lyhenneluettelo-k`, `lyhenteet-pisteelliset`).
    - Expanded `POSTP_PRON_CASE` from 13 → **39** strictly genitive
      postpositions (+26, all 234 generated forms pass `voikko.spell()`).
    - Expanded `NUM_NOUN_CASE` with `puolitoista` + nominative noun (VISK §781).
    - Expanded `TYPO_ABBR_NO_DOT` (`psta.`, `tri.`) and `TYPO_SANAPARI`
      (`käsikädessä`, `mukaanlukien`, `lukuunottamatta`).
  - **Socket-less API tests & bug fixes (`tests/test_api_logic.py`, `punakyna/api.py`):**
    Added 74 in-memory handler tests; fixed crash bug where unhashable
    `min_severity` (list/dict) raised `TypeError` instead of `400`, returned
    `400` + `Connection: close` on negative `Content-Length` (and `close=True`
    on `413`), and ran `_common_guards()` before path check in `do_POST`.
  - **Documentation (`docs/cli-and-api.md`):** Complete Finnish CLI/API/adapter
    guide (35/35 flags verified against `--help`).

- **Wave 2: Bolt #5 (`VoikkoGC` UCS-4), Markdown masker upgrades & 72-rule accuracy matrix:**
  - **⚡ Bolt #5 (`punakyna/voikko_gc.py`):** Switched `VoikkoGC.check()` to
    `voikkoNextGrammarErrorUcs4` with a single `create_unicode_buffer(text)`
    (with automatic `Cstr` fallback on 16-bit `wchar_t`): warm 13 KB unique
    docs **4.294 → 0.346 ms (−91.9%, 12.4×)** clean / **28.336 → 2.339 ms
    (−91.7%, 12.1×)** dirty; cold dirty **64.503 → 41.494 ms (−35.7%,
    1.55×)**; 100% parity verified (`tests/test_voikko_gc_perf.py`). Rejected
    naive `\n\n` splitting after disproving it on unique paragraphs.
  - **Markdown masker (`punakyna/markdown_mask.py`):** Masked footnote
    definitions/references (`[^id]`), GFM table delimiter rows, and bare
    domain/path URLs while keeping exact codepoint offsets and border-rule
    filtering (`docs/` + `eval/RESULTS.md` findings `3858 → 3713`, `-145`, and
    fixed a `libvoikko` table-delimiter bailout on `eval/RESULTS.md`).
  - **Rule accuracy matrix (`tests/test_rule_accuracy_matrix.py`):** Verified
    all **58/58** default-on `rules` rules (positive, negative, severity match,
    span invariants, and single-replacement elimination) plus all **4/4** opt-in
    `style` rules (`64 passed`).
  - Fixed missing Finnish diacritics in two user-facing messages
    (`_r_comma_lauseenvastike`: `"-päätteinen"`, `_r_comma_list_ja`:
    `"edellä ei käytetä"`).

- **Parallel adapter, stats/report, dogfooding FP fixes & Bolt #4:**
  - **Browser adapter (`adapters/browser/`):** extracted validated
    `handle_message()` in `native_host.py` with full check parameter
    pass-through, `rules` / `add_word` / `remove_word` / `list_words` actions,
    and spoof resistance; added XSS-safe floating summary panel with stats and
    severity badges in `background.js` (`47` tests in `test_browser_adapter.py`).
  - **LibreOffice adapter (`adapters/libreoffice/xproofreader/`):** bundled
    `punakyna/wordlist.py` in `make_oxt.py`; added preset dropdown
    (`standard`/`writing`/`virkakieli`/`selkokieli`), `officialese` checkbox,
    and `max_sentence_words` field in `punakyna_style_settings.py`; wired
    `ignore_words` pass-through with HTTP 400 legacy-server fallback in
    `punakyna_proofreader.py` (`test_lo_features.py`).
  - **Stats & HTML report (`punakyna/stats.py`, `punakyna/report.py`):**
    single-pass O(n) Finnish sentence splitter (handles abbreviations, dates,
    clock times, decimals, ordinals), `chars_no_spaces`, `unique_words`, and
    `type_token_ratio`; clickable `#pk-issue-N` jump links, offline severity
    filter buttons, and `@media print` CSS (`test_stats_report_edge.py`).
  - **Dogfooding FP & bug fixes (`docs/`, `eval/RESULTS.md`):**
    - `PUNCT_COMMA_LAUSEENVASTIKE`: skip relative pronouns (`_REL_ALL`) and
      `pois lukien`/`mukaan lukien`.
    - `NEG_CONNEGATIVE`: break scan on `,()"”*[]` and skip contrastive
      `, ei <A-inf>`.
    - `ATTR_AGREEMENT`: treat joiners (`+`, `-`, `/`) as transparent in
      head-noun lookahead (`vierekkäiset pronomini+verbi-tapaukset`).
    - `PUNCT_COMMA_SUBORD`: added `vain` to `_SUBORD_SKIP` (`vain jos`).
    - `_url_or_email()`: recognize schemeless domain/path URLs.
    - `TYPO_DASH_HYPHEN`: ignore markdown table separator cells (`| - |`).
    - `check_text()`: validate `min_severity` before running Voikko (was
      raising `KeyError` after checking).
    - `parser_tier.py`: added `PROPN` / collective proper-noun guard to
      `PSV_NUMBER`.
  - **⚡ Bolt #4 (`punakyna/pipeline.py`, `punakyna/parser_tier.py`,
    `punakyna/rules.py`):** O(N log N) `_merge_spans()`/`_overlaps_any()`
    overlap filtering (**54.008 ms → 0.681 ms, −98.7%, 79.3× faster** at
    N=400, Q=800); precomputed `feats_by_id`/`children_by_id` in
    `parser_tier.py`; avoided `c.before + c.text` concat when `prev.start >= 8`.

- **API/Client, persistent dictionary, Markdown masking, HTML report & Bolt #3:**
  - Dogfooded on `README.md` and `docs/style-advice.md`, cutting noise from
    **295 → 99 findings (−66.4%)**:
    - Fixed a real `NEG_CONNEGATIVE` false positive (`"ei aidon puhujan validoima"`)
      caused by `"aidon"` being homonymous with the 1st-person verb `"aitoa"`:
      `_r_negation()` now skips non-nominative, non-participle noun/adjective
      homographs.
    - Suppressed `VOIKKO_GC` code 2 on blank paragraph breaks (`\n\n`).
    - Added `mask_markdown_with_spans()` + `filter_masked_suggestions()` to
      drop punctuation/space false alarms bordering masked code/URL spans.
    - Filtered Finnish case suffixes (`ctypes:llä`, `libvoikko:ssa`, etc.) in
      `TYPO_COLON_SPACE`.
    - Handled `BrokenPipeError` cleanly when piping CLI output (e.g. `head`).
  - Added multi-file & recursive directory checking (`.txt`, `.md`,
    `.markdown`, skipping hidden dirs), `--format {text,json,compact,github}`
    with `bisect`-based 1-indexed `(line, col)` positions, `--fail-on` CI
    exit code, and aggregate multi-file `--stats`.
  - Wired editing suite into `punakyna/api.py` and `punakyna/client.py`:
    `POST /check` accepts validated `ignore_words`, `ignore_rules`,
    `min_severity`, `include_stats`, and `include_fixed`; added read-only
    `GET /rules` (plus `client.rules()`).
  - Added `punakyna/wordlist.py` (atomic persistent dictionary respecting
    `PUNAKYNA_CONFIG`) and CLI flags `--add-word`, `--remove-word`,
    `--list-words`, `--no-user-wordlist`, and `--rules`.
  - Added `punakyna/markdown_mask.py` (`--markdown` / `--no-markdown`,
    auto-enabled on `.md`/`.markdown`, masks YAML frontmatter, fenced code,
    inline code, HTML comments/tags, autolinks, and link/image URL targets
    while preserving exact codepoint offsets).
  - Added `punakyna/report.py` (`--html`): self-contained offline HTML report
    with XSS-safe escaping, light/dark CSS, readability summary bar, inline
    highlights, and clickable rule source links.
  - Expanded `STYLE_OFFICIALESE` with additional `suorittaa` nominalizations
    and light-verb pairs (`tehdä päätöksen` → `päättää`, `antaa suosituksen` →
    `suositella`, `antaa vastauksen` → `vastata`, `antaa hyväksynnän` →
    `hyväksyä`).
  - Expanded `TYPO_RANGE_HYPHEN` to catch spaced en dashes between bare numbers
    (`1995 – 2003` → `1995–2003`, skipping dates like `ma 10.4. – pe 21.4.`).
  - Expanded `TYPO_SANAPARI` (`jonkinverran`, `vähänaikaa`, `siltäosin`,
    `tämäntakia`, `silläaikaa`, `tälläkertaa`).
  - Switched `apply_fixes()` to linear-time chunked `''.join(parts)`.
  - **⚡ Bolt #3 (`punakyna/rules.py`):** Gated `_RE_DATE_SPACE` behind
    lookbehind-free `_RE_DATE_SPACE_GATE = re.compile(r'\d\.[ \t]+\d')`:
    interleaved A/B **49.674 ms → 3.892 ms (−92.2%, 12.8× faster)**.

- **Editing & readability suite + 3 verified rules (72 rules: 68 `verified`, 0 `chapter`, 4 `engine`):**
  - Added safe non-destructive auto-fix helpers `apply_fixes()` and
    `unified_diff_fixes()` in `punakyna/pipeline.py` (severity-ordered overlap
    resolution, single-replacement default, right-to-left codepoint-safe edits).
  - Added personal dictionary & filtering params (`ignore_words`,
    `ignore_rules`, `min_severity`) to `check_text()`.
  - Added `punakyna/stats.py` with Finnish readability metrics (`text_stats()`,
    `format_stats()`: words, sentences, paragraphs, avg/max sentence length,
    `>12`-char word ratio, LIX, reading time, severity/rule counts).
  - Extended `punakyna/cli.py` with `--diff`, `--apply`, `--stats`,
    `--min-severity`, `--ignore-rules`, `--ignore-words`, `--wordlist`,
    `--officialese`, and `--profile {standard,writing,virkakieli,selkokieli}`.
  - Added `writing` and `selkokieli` presets plus opt-in `STYLE_OFFICIALESE`
    (`suorittaa maksu` → `maksaa`, `puitteissa`, `toimesta`) in
    `punakyna/style.py` (`virkakieli` & `selkokieli`).
  - Added `TYPO_ELLIPSIS_DOTS` (`....` → `…`, `warning`, `kolme-pistetta`) and
    `TYPO_COLON_SPACE` (`esimerkki:tämä` → `esimerkki: tämä`, `warning`,
    `kaksoispiste`).

- **3 more verified rules + Bolt #1 + 3 expansions (69 rules: 65 `verified`, 0 `chapter`, 4 `engine`):**
  - Added `TYPO_DATE_SPACE` (`1. 2. 2025` → `1.2.2025`, `24. 12.` → `24.12.`;
    `warning`, `ajanilmaukset-paivays-ja-vuosiluku`).
  - Added `TYPO_DEGREE_SPACE` (`20° C` / `20 ° C` → `20 °C`, `68° F` →
    `68 °F`; `warning`, `asteen-ja-tuuman-merkit`).
  - Added `TYPO_UNIT_CASE_COLON` (`10 %n` → `10 %:n`, `5 €lla` → `5 €:lla`;
    `warning`, `prosenttimerkki`, `rahasummat`).
  - Expanded `TYPO_SANAPARI` (`yhtaikaa` → `yhtä aikaa`, `kaikenaikaa` →
    `kaiken aikaa`; both accepted by Voikko).
  - Expanded `STYLE_PLEONASM` (`kuten esim.`, `esim. esimerkiksi`,
    `muun muassa mm.`).
  - Expanded `SV_AGREEMENT` for `sekä X että Y on` → `ovat` (skipping passive
    perfect ahead).
  - **⚡ Bolt #1 & #2 (`punakyna/rules.py`):**
    - Gated full-text lookbehind regexes in `_check_fulltext_typo()` behind
      C-level substring checks (`_SP_BEFORE_TRIG`, `'( '`, `' )'`, `'0'`,
      `_MONTH_NOMS`): `_check_fulltext_typo` **1.203 ms → 0.765 ms (−36.4%)**,
      warm `check_text` **7.727 ms → 6.911 ms (−10.6%)**.
    - Added `_LV_END` suffix gate in `_lv_marker()` and eliminated duplicate
      `_lv_first_fin()` call in `_r_comma_lauseenvastike()`; interleaved A/B:
      `_lv_marker` **25.764 ms → 13.464 ms (−47.7%)**. Also bound local
      attributes in `_r_attr_agreement()` (total calls −207k / −5.3%).
      Reverted an `_r_comma_indirect_q()` reorder that regressed +4.8%.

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
  - Expanded `WORD_DOUBLE_COMP` to the plural nominative (other cases are often
    correct: `"maksan enemmän paremmasta laadusta"`) and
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

Not published separately; first released in 0.1.32.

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
