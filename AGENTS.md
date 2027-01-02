# Agent instructions

## Development principles

### Architecture
- One source of truth per piece of data. Everything else is a projection of it. Never require the same data to be maintained in two places.
- Use infrastructure and subscriptions already paid for before adding a service with a new recurring cost.
- Use APIs, CLIs or MCP for integrations. Do not automate a browser when an interface exists.

### Scope
- Build for the main use case first. Name what is out of the MVP and leave it out.
- Plan before implementing when the work involves architecture. Write decisions down, including rejected options.
- Do not build tooling that frontier models or existing products will soon make redundant.
- Prefer small things that launch fast and can be thrown away over platforms.
- No ballast: every feature must serve the actual workflow.

### Security and privacy
- Minimise surfaces exposed to the internet. The HTTP API stays on loopback.
- Do not invent authentication.
- Grant least privilege to devices, users and tokens.
- Keep secrets in macOS Keychain or environment variables. Never in the repo, logs or output.
  Exception (Olli, 2027-01-02): the app's own API tokens stay in owner-only (0600) files under `~/.config/punakyna`.
- Process sensitive material locally when a local model is good enough.

### Determinism and AI
- Do not use an LLM where an algorithm can do the job. Optimisation and calculation must be deterministic; a random seed is opt-in only.
- Use LLMs for recognition, extraction and drafting. Run them as batch jobs on local models when quality allows.
- Check sources and figures produced by a model before they ship.

### Data integrity
- Mark rounded or incomplete values as such. Do not combine metrics that are not comparable.

### Interfaces and workflow
- Optimise for the iteration loop: adjust, export, inspect, adjust again.
- Expose tuning values as settings instead of hard-coding them.
- Output editable, native formats that go back into the user's tool, not only a finished render.
- Prefer CLI tools and scheduled jobs (cron, launchd) for operations, scripts and helpers. This does not limit the product: some apps are GUI apps.

### Language and stack
- Use memory-safe languages.
- Choose languages, frameworks and structure that an LLM can read easily: explicit code, conventional layout, little hidden magic.
- Prefer what is easy to validate by machine: types, schemas, linters, fast tests.

### Dependencies and licences
- Add development dependencies freely.
- Justify every runtime dependency in the pull request.
- Check licences and terms of use before building on someone else's data or file format.

### Testing and review
- Test everything. A change without tests is not done.
- Deliver every change as a pull request; the human merges.
- Write code comments, docs and commit messages mostly in English.

### Accessibility
- Always required, in every app: it must work with a screen reader and be legible to an LLM.
- Use semantic markup, real labels, full keyboard access and a logical heading order. Never convey information by colour or image alone.
- Test accessibility like any other behaviour.

### Internationalisation
- Build i18n into every app from the start, even when it launches in one language.
- Keep user-facing strings in translation files, never hard-coded. This includes errors, emails, alt text and screen-reader labels.
- Format dates, numbers, currencies and plurals by locale. Set the page language correctly.
- Make missing translation keys fail the tests.
- This always applies here, to existing UI as well as new (Olli, 2027-01-02). Not met yet: the CLI's strings are hard-coded Finnish.
- Only the UI is translated, e.g. into English. The rules and their messages are always in Finnish.

### Working with Olli
- He is technically deep in networking, software and hardware. Skip the basics.
- He is a one-person company with no backup. Choose boring, documented solutions he can repair alone.
- Do the work end to end. Do not hand him commands to copy and paste if you can run them.
- State problems and disagreement directly.

### Commands

Run on 2027-01-02:
- Lint: `uv run --frozen --extra dev ruff check .`
- CLI: `uv run --frozen punakyna --help`
- Release helper: `python3 scripts/release.py --help`

Copied from `.github/workflows/`, not run when this list was written:
- Install: `uv sync --frozen --extra dev` (needs libvoikko; macOS: `brew install libvoikko`)
- Test: `uv run python -m pytest tests/ -q -rs`
- Smoke evaluation: `uv run python eval/evaluate.py`
- Build the app: `python3 packaging/macos/build_app.py --no-dmg`
- Build the LibreOffice extension: `python3 adapters/libreoffice/xproofreader/ci_collect_macos.py`, then
  `python3 adapters/libreoffice/xproofreader/make_oxt.py dist/punakyna-full-macos.oxt`

Deploy: none by hand. Merging a version change to main publishes it (see Releasing below).

### Permissions
**Go ahead without asking** when the action stays inside the repo and can be undone with git: edit, test, build, branch, commit, open a PR.

**Ask first** when the action does any of these:
- cannot be undone
- reaches other people (email, publishing, releases)
- costs money
- changes production, DNS or a live database
- writes outside the repo
- changes the state of physical hardware
- reads or changes secrets or signing keys

"Boundaries in this repo" overrides this list. If a case is still unclear, ask once. Then add the answer there as a rule, so it is never asked again.

### Boundaries in this repo

Approved by Olli 2027-01-02.

- Allowed: run the CLI and `--serve` on loopback; local builds into `dist/`; push feature branches and open PRs.
- Ask first:
  - start `release.yml`, `macos-app.yml`, `build-full-oxt.yml` or `update-feed.yml` by hand (signing secrets, GitHub releases, the feed installed LibreOffice extensions read)
  - install or replace Punakynä.app, the LibreOffice extension, the browser extension or its native host on this Mac
  - change `~/.config/punakyna` (app tokens, user word list), including `--enroll-app`, `--revoke-app`, `--add-word` and `--remove-word`
  - change GitHub secrets or repository settings
- Never: push to main, merge a PR, push tags, publish or edit a public release by hand, print tokens, send checked text off the machine, add third-party model weights or datasets to the repo.

## Repo rules and work log

- 2027-01-02 (`feat/intransitive-nut-verbs`): audited recent unpushed local commits, dropped
  defective rules/scripts that caused false positives and lint errors, salvaged 3 verified
  intransitive verbs (`hiihtää`, `liikkua`, `pyöriä`; 122 total in `PERFECT_PASSIVE_PARTICIPLE`),
  and marked the already-tested v0.4.1 API limits item complete in `ROADMAP.md`.
  Next: valid-word errors (`form`: 2/78), UI i18n (`ROADMAP.md` 7), and macOS LO GUI check.
- 2027-01-01 (autofix): grammar findings carry a mechanical fix where one exists
  (`punakyna/autofix.py`): a trailing conjunction after a comma or a word is deleted
  (`, ja.` → `.`), and a
  missing capitalisation / extra space / repeated word gets a fallback when libvoikko
  gives none; a URL, email or path is never offered a case fix (`tests/test_autofix.py`).
  Next: F7/underline GUI validation on a real Mac (unchanged).
- 2027-01-01 (lo/out-of-box): the LO extension's user-facing texts (package-description.txt,
  setup error, README) no longer mention the obsolete server flow; the CI host test runs in
  auto mode with no env vars. One legitimate user step remains: text language must be Finnish.
  Next: F7/underline GUI validation on a real Mac.
- **Releasing:** log changes under `## Unreleased` in `CHANGELOG.md`, run
  `python3 scripts/release.py prepare X.Y.Z` and open a PR. **Merging a version change
  to main publishes it** (`.github/workflows/release.yml`: tests, app, OXT, publish,
  LibreOffice feed). Never merge one without the human's explicit approval. Do not push tags.
- 2026-12-31 (0.1.33): release automation, public OXT + update feed, and fixes found on
  the dev split of `eval/score_wikiedits.py` (`tests/test_real_error_followups.py`).
  Tune only on dev, never on test. Next: valid-word errors (`form`: 2/78 found).

- 2026-12-31 (Bolt, `bolt/perf-text-stats`): `text_stats()` (`punakyna/stats.py`) scans each
  sentence with one `findall` instead of one `Match` per word (README −30 %, TODO −31 % CPU time).
  Parity and batch guard: `tests/test_stats_perf.py`. Next: other bottlenecks outside open PRs.

- 2026-12-30 (PR #80 review fixes, red-first on top of `2d3815b`):
  - **`TYPO_UNIT_POWER` vs `TYPO_UNIT_SPACE` (`punakyna/rules.py`):** `m2|m3` removed from `_RE_UNIT_SP`; tight `50m2` yields exactly one suggestion and accept-all converges in one pass (`50 m²`).
  - **`_check_fulltext_typo` linear (`punakyna/rules.py`):** per-match `_RE_BLANK_BEFORE.search(text[:m.start()])` (O(n²), 616.6 ms / 8000 matches) replaced by the bounded `_blank_before()` backward scan (13.4 ms / 8000).
  - **`scripts/bench.py`:** `_read_repo_md_files()` reports missing corpus files (`metadata.warnings` + stderr) and `_detect_git_state()` records `metadata.git_dirty`.
  - **Workbench (`punakyna/report.py`):** **Tyhjennä** no longer dead-ends when every span is invalid; `j`/`k`/`a`/`i` no longer fire while a button or link has focus.
  - **Tests:** `tests/test_report_workbench.py` imports `pytest` (the `F821` that reddened CI); every fix above has a red-first test.

- 2026-12-30 (wave 4 parallel subagent build on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **Batch 6 verified rules (`tests/test_batch6_rules.py`, 76 rules: 72 `verified`, 0 `chapter`, 4 `engine`):** added `STYLE_PERCENT_UNIT`, `TYPO_UNIT_NO_DOT`; expanded `PERFECT_PASSIVE_PARTICIPLE` (38 → **60** verbs), `TYPO_NUM_HYPHEN` (29 → **60** stems), `TYPO_SANAPARI` (52 → **62** pairs), `SV_NUMBER_NONOLLA` (`sekä...että` + non-`olla` sg3), `TYPO_CURRENCY_ORDER` (`£`), `TYPO_DEGREE_SPACE` (angle degrees). Synced `test_rule_accuracy_matrix.py`.
  - **Bolt #6 (`punakyna/markdown_mask.py`, `tests/test_mask_perf.py`):** anchored `_RE_BARE_URL` on `_RE_BARE_URL_GATE.finditer()` + tightened `_RE_FOOTNOTE_DEF` gate (`1.80×–5.67×` faster across repo Markdown files; 100% parity).
  - **CLI UX (`punakyna/cli.py`, `tests/test_cli_ux.py`):** `--context` (Unicode/tab/emoji/CRLF-aware `^^^` carets) and `--max-issues N` (`--fail-on` still evaluates full findings).
  - **Style preset strings (`punakyna/style.py`, `tests/test_style.py`, `tests/test_api_logic.py`):** `StyleProfile.from_value()` accepts `"standard"`, `"writing"`, `"virkakieli"`, `"selkokieli"`.

- 2026-12-30 (wave 3 parallel subagent build on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **Long-doc `VOIKKO_GC` cliff (`punakyna/pipeline.py`, `tests/test_voikko_gc_longdoc.py`):** fixed `libvoikko 4.3.3`'s undocumented 500-token GC sentence cliff and 200-sentence cap via `_GC_CHUNK_THRESHOLD = 4000` chunking with exact codepoint offsets (`README.md` `0 → 40` hits; short docs stay unsplit).
  - **Batch 5 verified rules (`tests/test_batch5_rules.py`, 74 rules: 70 `verified`, 0 `chapter`, 4 `engine`):** added `TYPO_PERCENT_COMPOUND`, `STYLE_ABBR_KTS`; expanded `POSTP_PRON_CASE` (13 → **39** postpositions, 234 Voikko-verified forms), `NUM_NOUN_CASE` (`puolitoista`, VISK §781), `TYPO_ABBR_NO_DOT` (`psta`, `tri`), `TYPO_SANAPARI` (+3). Updated `test_rule_accuracy_matrix.py`.
  - **API tests & fixes (`tests/test_api_logic.py`, `punakyna/api.py`):** 74 socket-less tests; fixed unhashable `min_severity` `TypeError` (→ `400`), negative `Content-Length` (→ `400` + `close=True`), `413` `close=True`, and `do_POST` `_common_guards()` ordering.
  - **Docs (`docs/cli-and-api.md`):** Finnish CLI/API/adapter guide (35/35 flags verified against `--help`).

- 2026-12-30 (wave 2 parallel subagent build on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **Bolt #5 (`punakyna/voikko_gc.py`, `tests/test_voikko_gc_perf.py`):** switched `VoikkoGC.check()` to `voikkoNextGrammarErrorUcs4` (with `Cstr` fallback on 16-bit `wchar_t`): warm 13 KB unique docs `4.294 → 0.346 ms` (−91.9%, 12.4×) clean / `28.336 → 2.339 ms` (−91.7%, 12.1×) dirty; cold dirty `64.503 → 41.494 ms` (−35.7%, 1.55×); 100% parity. Rejected `\n\n` splitting (thrashed libvoikko's 1-slot paragraph cache).
  - **Markdown masker (`punakyna/markdown_mask.py`):** added footnote def/ref, GFM table delimiter row, and bare URL masking (`docs/` + `eval/RESULTS.md` `3858 → 3713`, `-145`; avoided `libvoikko` bailout on table delimiters).
  - **Rule accuracy matrix (`tests/test_rule_accuracy_matrix.py`):** 58/58 default-on rules + 4/4 opt-in style rules verified (`64 passed`).
  - **Diacritic polish (`punakyna/rules.py`):** fixed `"-päätteinen vastike"` and `"edellä ei käytetä"`.

- 2026-12-30 (parallel subagent build on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **Browser adapter (`adapters/browser/`):** validated `handle_message()` with full check param pass-through, `rules`/`add_word`/`remove_word`/`list_words`, spoof resistance, XSS-safe floating summary panel (`tests/test_browser_adapter.py`, 47 passed).
  - **LibreOffice adapter (`adapters/libreoffice/xproofreader/`):** `make_oxt.py` bundles `wordlist.py`; dialog adds presets (`standard`/`writing`/`virkakieli`/`selkokieli`), `officialese`, `max_sentence_words`; proofreader passes `ignore_words` with HTTP 400 legacy fallback (`tests/test_lo_features.py`).
  - **Stats & HTML report (`punakyna/stats.py`, `punakyna/report.py`):** O(n) Finnish sentence splitter (abbreviations, dates, clock times, decimals), lexical diversity (`unique_words`, `type_token_ratio`), `#pk-issue-N` jump links, offline severity filters, `@media print` (`tests/test_stats_report_edge.py`).
  - **Dogfooding FP & bug fixes (`tests/test_dogfood_regressions.py`):** `PUNCT_COMMA_LAUSEENVASTIKE` (`_REL_ALL`, `pois lukien`), `NEG_CONNEGATIVE` (quote/paren/asterisk bounds + contrastive `, ei <A-inf>`), `ATTR_AGREEMENT` (`+-/` joiners), `PUNCT_COMMA_SUBORD` (`vain jos`), `_url_or_email()` bare URLs, `TYPO_DASH_HYPHEN` (`| - |`), `check_text()` early `min_severity` validation, `parser_tier.py` `PSV_NUMBER` `PROPN` guard.
  - **Bolt #4** (`.jules/bolt.md`): O(N log N) `_merge_spans()`/`_overlaps_any()` (`54.008 → 0.681 ms`, −98.7%, 79.3×); `parser_tier.py` precomputed `feats_by_id`/`children_by_id`.

- 2026-12-30 (continuous build on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **API & client (`punakyna/api.py`, `punakyna/client.py`):** added
    `GET /rules` (+ `client.rules()`) and validated `ignore_words`,
    `ignore_rules`, `min_severity`, `include_stats`, `include_fixed` on
    `POST /check`.
  - **Persistent wordlist (`punakyna/wordlist.py`):** atomic user dictionary
    respecting `PUNAKYNA_CONFIG`, CLI `--add-word`/`--remove-word`/
    `--list-words`/`--no-user-wordlist` and `--rules`.
  - **Markdown & HTML report:** `punakyna/markdown_mask.py` (auto-enabled on
    `.md`/`.markdown`, exact codepoint offsets preserved) and
    `punakyna/report.py` (`--html`, offline, XSS-safe, dark/light CSS).
  - **Rules & style:** expanded `STYLE_OFFICIALESE` (`suorittaa` + light-verb
    pairs), `TYPO_RANGE_HYPHEN` (spaced en dash `1995 – 2003`), `TYPO_SANAPARI`
    (+6 verified pairs), linear-time `apply_fixes()`.
  - **Dogfood fixes** (`README.md` + `docs/style-advice.md`: **295 → 99
    findings, −66.4%**, only the 2 intentional example errors remain): fixed
    real `NEG_CONNEGATIVE` FP (`"ei aidon puhujan validoima"` where `"aidon"`
    homographs with verb `"aitoa"`), skipped `VOIKKO_GC` code 2 on `\n\n` paragraph breaks,
    added `mask_markdown_with_spans()` / `filter_masked_suggestions()` for
    masked-span border false alarms, excluded Finnish case suffixes
    (`ctypes:llä`, `libvoikko:ssa`) from `TYPO_COLON_SPACE`, added multi-file /
    recursive directory CLI (`--format {text,json,compact,github}`, `--fail-on`),
    and handled `BrokenPipeError` cleanly.
  - **Bolt #3** (`.jules/bolt.md`): gated `_RE_DATE_SPACE` behind
    `_RE_DATE_SPACE_GATE = re.compile(r'\d\.[ \t]+\d')` (interleaved A/B
    `49.674 → 3.892 ms`, −92.2%).
  - **314 non-socket tests pass (18 skipped)**, smoke eval 0/41 FP, ruff F,E9 clean.

- 2026-12-30 (editing suite on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - Added `punakyna/stats.py` (`text_stats()`, `format_stats()`), safe
    `apply_fixes()` / `unified_diff_fixes()` and `ignore_words`/`ignore_rules`/
    `min_severity` in `punakyna/pipeline.py`, CLI flags (`--diff`, `--apply`,
    `--stats`, `--min-severity`, `--ignore-rules`, `--ignore-words`,
    `--wordlist`, `--officialese`, `--profile {standard,writing,virkakieli,selkokieli}`),
    `writing`/`selkokieli` presets + opt-in `STYLE_OFFICIALESE` in `style.py`,
    and `TYPO_ELLIPSIS_DOTS` + `TYPO_COLON_SPACE` in `rules.py`.
  - **72 rules total: 68 `verified`, 0 `chapter`, 4 `engine`**. Tests in
    `tests/test_editing_features.py`.

- 2026-12-30 (working tree on top of `feat/batch-66-rules`; `.git` read-only in sandbox):
  - **Bolt #1 & #2** (`.jules/bolt.md`):
    - Gated full-text lookbehind regexes in `_check_fulltext_typo()` behind
      C-level substring checks (`1.203 → 0.765 ms`, −36.4%; warm `check_text`
      `7.727 → 6.911 ms`, −10.6%).
    - Suffix-gated `_lv_marker()` with `_LV_END` (interleaved A/B
      `25.764 → 13.464 ms`, −47.7%), removed duplicate `_lv_first_fin()` call
      in `_r_comma_lauseenvastike()`, and localized attributes in
      `_r_attr_agreement()`. Reverted `_r_comma_indirect_q()` reorder (+4.8%).
  - **Batch 3 (69 rules: 65 `verified`, 0 `chapter`, 4 `engine`):**
    Added `TYPO_DATE_SPACE`, `TYPO_DEGREE_SPACE`, `TYPO_UNIT_CASE_COLON`;
    expanded `TYPO_SANAPARI` (`yhtaikaa`, `kaikenaikaa`), `STYLE_PLEONASM`
    (`kuten esim.`, `esim. esimerkiksi`, `muun muassa mm.`), and `SV_AGREEMENT`
    (`sekä X että Y on` → `ovat`, skipping passive perfect ahead).
  - 303 non-socket tests pass (18 skipped), smoke eval 0/41 FP, ruff F,E9 clean.

- 2026-12-29 (`feat/batch-66-rules`, off `main` `a3702be`):
  Added 5 verified rules (**66 rules: 62 verified, 0 chapter, 4 engine**):
  `ADPOS_PRON_PART` (`VISK §692, §699, §1234`, `error`), `TYPO_CURRENCY_ORDER`
  (`rahasummat`, `warning`), `TYPO_DATE_MONTH_CASE`
  (`ajanilmaukset-paivays-ja-vuosiluku`, `warning`, full-text because Voikko
  splits after `15.`), `TYPO_SLASH_SPACE` (`vinoviiva`, `warning`), and
  `STYLE_JA_TAI` (`konjunktiot-merkintatapa-ja-tai`, `style`). Expanded 6
  existing rules: `NEG_CONNEGATIVE` (fixed plural/jussive imperative gap
  `älkää`/`älköön`/`älkööt`/`älkäämme`, `VISK §118`), `NUM_NOUN_CASE` (plural
  nominative after numerals), `TYPO_DATE_FORMAT` (leading zeros `03.04.2025` /
  `1.02.2025`, `style`), `TYPO_NUM_HYPHEN` (+29 adjective stems),
  `WORD_DOUBLE_COMP` (plural nominative; other cases are often correct), and
  `TYPO_ABBR_DOT` (`vrt`, also added to `pipeline._ABBREV`). Synced
  `registry.py`, `docs/coverage-map.md`, `README.md`, `CHANGELOG.md`, and
  `TODO.md`.
  Next: verify Wikipedia sweep results and continue with the next batch.

- 2026-12-29 (`claude/negation-pronouns-with-dots`, off `main` `d3efee9`):
  `NEG_NUMBER` now matches `minä`/`sinä`/`hän` and suggests `eivät`, not `eivat`;
  it skips a contrast after a comma and a coordinated subject. See TODO.md.

- 2026-12-29 (`feat/verify-all-sources-and-more-rules`, off `main` `d3efee9`):
  Promoted the last 2 `chapter`-status rules (`STYLE_PERSON`, `DOUBLE_WORD`) to
  HTTP-200 `verified` (**61 rules: 57 verified, 0 chapter, 4 engine**). Expanded
  `TYPO_PUNCT_SPACE` (`;`, skipping URLs/`&...;`), `TYPO_DASH_HYPHEN` (` -- `),
  and `TYPO_SANAPARI` (clitics, e.g. `Kokoajanhan` → `Koko ajanhan`). Synced
  `README.md`. 24-article fi.wikipedia sweep (88,274 words): 6/6 true hits,
  0 FP. 294 non-socket tests pass, smoke eval 0/41 false alarms, ruff F clean.
  Next: evaluate on a larger clean/error corpus or continue targeted polish.

- 2026-12-29 (`feat/more-rules-and-visk-sources`, off `main` `d577c9c`):
  Promoted last 2 `chapter`-status new rules to HTTP-200 `verified`:
  `POSTP_PRON_CASE` (VISK §687, §691; expanded to 13 genitive postpositions,
  all 78 generated forms Voikko-verified, skipping `mukaan lukien/luettuna`)
  and `WORD_SITA_HUOLIMATTA` (VISK §696; also covers `riippumatta`). Added
  `STYLE_ETTA_QUESTION` (`"En tiedä, että tuleeko hän."`, verified
  `konjunktiot-ihmettelin-etta-selviaako-asia`). Expanded
  `TYPO_SPACE_BEFORE_PUNCT` (stray space before `.`, skipping `...`/`.env`)
  and `TYPO_ABBR_DOT` (`ks`). 61 rules total; `rules.py` 951 lines.
  24-article fi.wikipedia sweep (88,274 words): 11/11 true hits, 0 FP.
  294 non-socket tests pass, smoke eval 0/41 false alarms, ruff F clean.
  Next: verify older `chapter` sources (`STYLE_PERSON`, `DOUBLE_WORD`) or pick
  the next high-precision batch.

- 2026-12-29 (`feat/more-rules-and-verified-sources`, stacked on #72):
  Added `TYPO_NUM_HYPHEN` (`1990 luvulla` → `1990-luvulla`, `20 vuotias` →
  `20-vuotias`, verified), `TYPO_PAREN_SPACE` (`( esimerkki )` →
  `(esimerkki)`, verified), and `POSTP_PRON_CASE` (`minä kanssa` →
  `minun kanssani`, `hän mielestä` → `hänen mielestään`, `chapter` VISK).
  Expanded `PERFECT_PASSIVE_PARTICIPLE` (+5 intransitive verbs: `päästä`,
  `pysyä`, `kadota`, `eksyä`, `nukahtaa`) and `TYPO_SANAPARI` (+13 entries).
  Registry & coverage map updated (60 rules). 24-article fi.wikipedia sweep
  (88,274 words): 0 FP (1 true `TYPO_PAREN_SPACE`). 293 non-socket tests pass,
  smoke eval 0/41 false alarms, ruff F clean.
  Next: verify exact VISK sections for `POSTP_PRON_CASE` and
  `WORD_SITA_HUOLIMATTA`; human merges #72 then this stacked PR.

- 2026-12-29 (`refactor/rules-speed-and-more-rules`, rebased on `origin/main`):
  Refactored `punakyna/rules.py` 2,000 → **882 lines** (748 non-blank, **−56%**)
  with `_Ctx`, compact tables, and unified morphology helpers. Bounded singleton
  caches (`_ANALYZE_CACHE`, `_SPELL_CACHE`, `_SUGGEST_CACHE`, caps `(4096, 8192, 1024)`)
  in `pipeline.py` (keeping `#70`'s `suggestion_cache` param and per-call
  isolation for caller-supplied engines; doc: `24.70 ms` → **10.79 ms cold /
  3.43 ms warm**, sent: `0.490` → **0.096 ms warm**). Memory: `_slim_analyses()`
  + interned tags (`211.6 KB` → `82.5 KB` / 142 words), top-3 tuple suggest
  cache, `slots=True` on `Suggestion`/`_Tok`/`GcError`, streaming `sentences()`,
  direct dict serialization, and shared `NativeVoikko` handle in `VoikkoGC` via
  named `backend_voikko.get_native_handle()` (`44 KB` peak `1,274.7 KB` →
  `863.1 KB`, −32%). Added 10 rules + expanded `TYPO_SANAPARI` (57 rules;
  9/10 HTTP-200 verified, `WORD_SITA_HUOLIMATTA` `chapter`; 24-article
  fi.wikipedia sweep 88,274 words: 0 FP after `:=` guard). Version `0.1.32`.
  Next: verify source URL for `WORD_SITA_HUOLIMATTA`; human confirms `0.1.32`
  and merges PR #72.

- Bolt (2026-12-18): `tests/test_comma_replacement_spans.py` verifies the exact comma quick-fix span for #67 across all four affected rules.
- Read README.md, ROADMAP.md and TODO.md before starting work.
- All changes as PRs. Never push to main directly. Never merge; the human merges.
- Run `python -m pytest tests/` and `python eval/evaluate.py` before opening a PR.
  Evaluate.py output goes into the PR description; note it is a smoke test,
  not a held-out benchmark.
- Document your work here and in TODO.md (what was done, what is next).
- Bolt (2026): Suorituskykyoptimointi tehty `punakyna/pipeline.py`:ssa token-luonnille (_PipelineToken slots-luokka korvasi dynaamisen type()-kutsun).
- Bolt (2026-11-05): Suorituskykyoptimointi tehty `punakyna/pipeline.py`:ssa `_spelling_suggestions`- ja span-seurannalle (`_DIGITS.isdisjoint`, `tok.lower`-uudelleenkäyttö ja `startswith`-offset-seuranta korvasivat generaattori- ja `.find()`-kutsut; monikappaletekstin latenssi -42,5 %).
- Bolt (2026-11-05): Suorituskykyoptimointi tehty `punakyna/rules.py`:ssa säännölle `check_olla_agreement` (varhainen poistuminen `_OLLA_3RD_PRES`-tarkistuksella ennen kalliita `_analyze`-kutsuja; sääntökohtainen suoritusnopeutus ~79 %).
- Bolt (2026-11-06): Suorituskykyoptimointi tehty `punakyna/rules.py`:ssa säännölle `check_double_word` (varhainen poistuminen `prev.lower != cur.lower` ennen merkkijonoviipalointia, `.strip()`-kutsua ja `isupper()`-tarkistuksia; sääntökohtainen suoritusnopeutus ~61,7 %).
- Bolt (2026-11-07): Suorituskykyoptimointi tehty `punakyna/rules.py`:ssa säännölle `check_attribute_agreement` (varhainen poistuminen `if not a_num: continue` ennen toisen sanan `_analyze`- ja `_only_noun_number`-kutsuja; sääntökohtainen suoritusnopeutus ~26,7 %, koko putken latenssi -6,6 %).
- Bolt (2026-11-08): Suorituskykyoptimointi tehty `punakyna/rules.py`:ssa säännölle `check_typography` (merkkisisältötarkistukset `in` ennen regex-hakuja `%`, `€/$ /£`, `.` ja `-`; sääntökohtainen suoritusnopeutus ~64,0 %, koko putken latenssi -11,3 %).
- Bolt (2026-11-09): Suorituskykyoptimointi tehty `punakyna/pipeline.py`:ssa oikeinkirjoitustarkistukselle (`_spelling_suggestions` tallentaa ja lukee `voikko.spell`-tulokset dokumenttikohtaiseen `spell_cache`-sanakirjaan; sääntökohtainen suoritusnopeutus ~60,1 %, koko putken latenssi -11,2 %).
- Bolt (2026-11-10): Suorituskykyoptimointi tehty `punakyna/rules.py`:ssa säännölle `check_active_perfect_passive_participle` (varhainen poistuminen TU/TY-pääteportilla ennen `_analyze`- ja `_passive_only_participle_verb`-kutsuja; portti irrottaa ensin mahdollisen liitepartikkelin `_split_tu_clitic`-apufunktiolla, jotta "mentykin"-muodot eivät karkaa tarkistukselta. Mitattu sääntökohtainen suoritusnopeutus ~77,5 % on alkuperäisestä suorasta pääteportista; liitteiden irrotuksen vaikutusta ei ole mitattu).
- Bolt (2026-12-17): `pipeline.py` caches the first three Voikko spelling alternatives per exact token within a document, including empty results. Keep per-occurrence offsets and independently owned replacement lists.
- Precision first: a new rule must not add false alarms on eval/smoke_clean.jsonl.
  If a rule cannot be made clean-set-safe, leave it out or mark it severity=info.
- Finnish user-facing strings are checked against Kielitoimiston sanakirja
  (kielitoimistonsanakirja.fi); do not invent "corrections" without a source.
- Do not add third-party model weights or datasets to the repo. License
  status of FinnGEC weights/data is unresolved; see README section Neurotaso.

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

## 2026-11-22: PUNCT_COMMA_MUTTA_VAAN (v0.1.18, stacked on v0.1.17)

- Uusi saanto (warning): puuttuva pilkku ennen mutta/vaan-konjunktiota, kun
  sen jalkeen seuraa kokonainen paalause ("Mies tuli kotiin mutta nainen
  lahti toihin."). Lahde: ohjepankki "Pilkku ja mutta, vaan"
  (luettu 2026-11-22): kokonaiset paalauseet -> aina pilkku; jos mutta-jakso
  ei ole kokonainen paalause, pilkku on uuden saannon mukaan valinnainen.
- Tarkkuustunnistus: heti konjunktion jalkeen nominatiivinen subjekti-
  ehdokas (nimisana/asemosana/nimi, ei partisiippia) ja suoraan sen jalkeen
  finiittiverbi (tai kieltoverbi, joka kattaa "mutta kukaan ei kuunnellut").
  Ohitetaan: pilkku jo paikallaan, konjunktiota suoraan seuraava kieltoverbi
  ("mutta eivat ginsengjuurta" = yhteinen subjekti), virkkeen alku.
- Tietoiset recall-railot: "mutta viikonloppuisin siella kay" (subjekti ei
  suoraan konjunktion jalkeen) ja muut valissa olevat sanat.
- Adverbiaali/adjektiivi-FP:t estetty vaatimalla subjekti+verbi-pari
  ("Hidas mutta varma tie vie" ei liputu).
- Tarkkuus: wiki sweep 12 artikkelia (~50k sanaa): 1 osuma, tosi
  ("...eivat sijaitse pisteessa vaan ne sijaitsevat..." - paalause vaan-sanan
  jalkeen); savutesti 0 vaaraa halytysta / 41 puhdasta lausetta. Versio 0.1.18.

## 2026-11-22: TYPO_NUMBER_GROUP + ABBR_SS_VV (v0.1.17)

- TYPO_NUMBER_GROUP (warning): numeroiden ryhmittely kolmen ryhmiin lopusta
  ("5603075" -> "5 603 075"). Lähde: ohjepankki "Luvut ja numerot: numeroiden
  ryhmittely" (luettu 2026-11-22): neli- ja useampinumeroiset ryhmitellaan;
  vuosiluvut, tunnukset, puhelin- ja postinumerot poikkeuksia.
- Rajoitettu tarkoituksella: vahintaan 5-numeroinen aina; 4-numeroinen vain
  yksikon edessa ("4000 euroa"). Ohitetaan etunollalliset (puhelinnumerot),
  10+ numeroiset (tilinumerot), tunnuskontekstit (#, =, +, *, /, (, ^, piste/
  kaksoispiste/viiva + numero), yhdyssanajatkeet ("80387-matematiikkasuoritin"),
  isokirjaimisen lyhenteen perassa ("ISO 26262") ja postinumerot
  ("33100 Tampere"). Yksikkotarkistus on aakkoskoosta riippuvainen, jottei
  "1938 MM-kisoissa" liputu (mm-yksikko vs MM-kisat).
- ABBR_SS_VV (style): "ss." -> "s.", "vv." -> "v." (vanhentuneet).
  Lahteet: ohjepankin lyhenteet-pisteelliset-sivun Tiesitko-ohje ja
  Kielikello "Vanhentunut vv." (luetut 2026-11-22). 'ss'/'vv' lisatty
  pipeline._ABBREV-joukkoon, jottei SPELL liputa kahta kertaa.
- Ryhmittely ajetaan koko tekstille (_check_numgroup, kuten kello/paivays),
  koska libvoikko katkaisee virkkeen kaksoispisteeseen ("30:12345").
- Tarkkuus: wiki sweep 24 artikkelia (~88k sanaa): 1 osuma, tosi
  ("7000 vuotta sitten"); savutesti 0 vaaraa halytysta / 38 puhdasta.
- Versio 0.1.17 (pyproject, __init__, description.xml, browser manifest, uv.lock).
- Seuraavaksi (sivussa): eaa./eKr. luettu - molemmat muodot kelpaavat
  ohjepankin mukaan, ei saantoa; pilkku + mutta/vaan -tyon alla erillisessa PR:ssa.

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

## 2026-11-05: bundled Mac crash investigation

- Shipped OXT failed on Mac: CODESIGNING Invalid Page during native dlopen.
  All eleven shipped dylibs have a stale page-zero CodeDirectory hash after
  install_name_tool. Sign final staged bytes and verify before packing.
- Added final-OXT signature-page verification and an opt-in actual arm64
  LibreOffice.app/UNO host harness. The harness must not count Linux/unit
  passes as Mac validation. F7/underline/UI correction remain a GUI gate.
- No replacement package built or uploaded during the artifact-cost hold.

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

- Replaced blocklist with strict allowlist regex validation for application
  identifiers in tokenfile.py (`^[a-zA-Z0-9](?:[a-zA-Z0-9_\-\.]{0,62}[a-zA-Z0-9])?$`).
- Rejects control characters (CRLF), leading/trailing dots, spaces, and length > 64.
- Added comprehensive regression tests in `tests/test_api_hardening.py`.
- Full suite (134 passed, 15 skipped) and smoke evaluation (0 false alarms) pass.

## 2026-11-05: Host header validation hardening (Sentinel)

- Hardened `_valid_host_header` in `punakyna/api.py` with strict regex and port range check (`1..65535`).
- Fixes handling of standard IPv6 loopback `[::1]` and `::1` without ports.
- Rejects malformed host headers with non-numeric ports (e.g. `127.0.0.1:evil`), out-of-range ports, and userinfo.
- Added regression tests in `tests/test_api_hardening.py`.

## 2026-11-07: Security response headers enhancement (Sentinel)

- Added defense-in-depth HTTP security headers (`X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`) to all server responses in `punakyna/api.py`.
- Protects clients and browsers from MIME type sniffing and iframe framing / UI redressing.
- Added regression tests in `tests/test_api_hardening.py`.

## 2026-11-08: Fallback error handling & server banner hardening (Sentinel)

- Overrode `send_error` in `punakyna/api.py` to return JSON error responses with defense-in-depth security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`) instead of default HTML error responses.
- Overrode `version_string` in `Handler` to emit only `Punakyna/0.5` without disclosing backend runtime platform/Python version.
- Added regression tests in `tests/test_api_hardening.py`.

## 2026-11-09: Token loading application identifier validation (Sentinel)

- Enforced `_validate_app_name` in `load_all_tokens` (`punakyna/tokenfile.py`) so token files in `tokens/` whose names fail application identifier validation (e.g. hidden files, non-allowlist filenames) are safely ignored.
- Prevents unrevocable or hidden token files from authenticating API requests.
- Added regression tests in `tests/test_api_hardening.py`.

## 2026-11-09: Client loopback destination host validation (Sentinel)

- Enforced loopback host validation in `punakyna/client.py` (`check`): rejects non-loopback destination hosts with `ValueError`.
- Ensures bearer authentication tokens and document content are never dispatched to external network endpoints.
- Added regression tests in `tests/test_client.py`.
- Next: keep the loopback rejection regression tests passing when changing client destination parsing or transport.

## 2026-11-10: Connection close on invalid Content-Length (Sentinel)

- When `Content-Length` header in `punakyna/api.py` fails numeric parsing, the server now drains available input bytes, sets `self.close_connection = True`, and sends `Connection: close` with the 400 Bad Request response.
- Prevents HTTP connection desynchronization / request smuggling where unparsed body bytes poison subsequent HTTP requests on persistent connections.
- Added regression test in `tests/test_api_hardening.py`.

## 2026-11-07: PERFECT_PASSIVE_PARTICIPLE (v0.1.1)

- Miss reported by Olli in LibreOffice: "Minä olen menty kotiin." was not flagged
  (Voikko GC and existing rules do not check the participle type after olla).
- New rule PERFECT_PASSIVE_PARTICIPLE: olen/olet/olemme/olette/ovat (and past
  forms; "en ole" after a person negation) + a word analysed only as a passive
  TU participle of a listed intransitive verb -> suggest the NUT participle.
  Sources: VISK §1292 (passive perfect: auxiliary in 3rd person singular),
  VISK §530 (intransitive passive participles occur only in compound forms).
- Deliberately limited to a fixed intransitive verb list: transitive TU
  participles are valid predicatives ("olen kiusattu", "olemme tehty puusta").
  "on menty", "kotiin on menty", "ei ole menty" are not flagged.
- Tests: tests/test_perfect_passive_participle.py; smoke eval 26 error / 30 clean, 0 false alarms.
- Env note: test_lo_writer_gui and test_lo_xproofreader fail in this Linux sandbox
  (unopkg install fails; also fails on unmodified main for the GUI test).
- Version bumped to 0.1.1 (pyproject, __init__, description.xml, browser manifest, uv.lock). No OXT built.

## 2026-11-07: rule registry (v0.1.2, stacked on PR #19)

- Added punakyna/registry.py (id, category, layer, severity, sources, source
  status, tests per rule) and scripts/gen_coverage_map.py -> docs/coverage-map.md.
- tests/test_registry.py: every emitted rule id is registered, sourced and has
  an existing test module; map must be regenerated when the registry changes.
- No behaviour change. Source status 'chapter' (DOUBLE_WORD) and in-code VISK
  citations older than this registry (e.g. §1581, §1284c in rules.py) are not
  yet re-verified. Next: generalise participle/agreement rules (inventory cat. 1-2).
- New rules must add a RuleSpec with a verified source before merging.

## 2026-11-07: LibreOffice extension update feed (Olli: "native Libre office way")

- description.xml now has update-information pointing at
  https://github.com/ollisulopuisto/punakyna/releases/latest/download/punakyna.update.xml
  (LibreOffice's own extension updater; Sparkle does not apply to an OXT).
- make_update_xml.py writes the feed from description.xml's version and a release tag.
  .github/workflows/update-feed.yml attaches it to published full releases that carry
  punakyna-full-macos.oxt. Draft and pre-release candidates (what build-full-oxt makes)
  never reach /releases/latest, so testers are not auto-updated. Free: ubuntu runner on a
  public repo, one small release asset.
- A new OXT version must raise the version in description.xml, or LibreOffice sees no update.
- Not verified on a Mac: LibreOffice's Check for Updates against a real published release.
- Version bumped to 0.1.3 (pyproject, __init__, description.xml, browser manifest, uv.lock); chain: 0.1.1 #19, 0.1.2 #21, 0.1.3 this PR.

## 2026-11-07: participle/agreement generalisation (v0.1.4, inventory step 2)

- PERFECT_PASSIVE_PARTICIPLE: verb table widened from 21 to 33 intransitives.
  tests/test_sg_subject_plural_verb.py checks every table entry against Voikko
  (sg and pl NUT forms exist and belong to the verb), so the table cannot rot.
- New SV_NUMBER_NONOLLA (severity `warning`, VISK §1267, §1270, §1272): singular
  nominative-only noun immediately before a 3rd-person plural finite verb that is
  not olla ("Lapsi leikkivät"). Only this direction: plural subject + singular
  verb ("lapset leikkii") is common speech and is deliberately not flagged.
  Guards: coordination (also across ordinal-dot sentence splits, via new
  `before` context passed to run_rules), possessive suffix (Voikko POSSESSIVE),
  collective proper names, kaikki/moni/jokainen, olla (copula agrees with predicative).
- Precision check: unmodified Wikipedia sweep of 16+8 fi.wikipedia articles
  (~77k words, 2026-11-07): 0 flags from both rules after fixing three false
  positives found on the first pass (ordinal coordination x2, copula). Not a
  held-out benchmark. Smoke eval: 0 false alarms on 32 clean sentences.
- Not done (needs parser or contested norm): plural subject + singular verb,
  predicative agreement (cat. 4), numeral + noun (cat. 8): next steps.
- Version 0.1.4 (pyproject, __init__, description.xml, browser manifest, uv.lock).

## 2026-11-07: numeral + noun case (v0.1.5, inventory step 3a)

- New NUM_NOUN_CASE (warning, VISK §789, §773): cardinal 2-19 as a separate
  nominative word + noun analysed only as singular nominative common noun
  ("kolme lapsi" -> "kolme lasta"). No automatic replacement (no generator).
- Skipped on purpose: digits (years, model numbers: "2020 syksy"), kuusi (also
  the tree), sata/tuhat/miljoona, capitalised nouns, kello/klo/numero/luku/sivu/
  kohta/vuonna + numeral, coordination (ja/tai/sekä), possessive suffix, names.
- Precision: 0 flags on the ~77k-word fi.wikipedia sweep; smoke eval 0 false alarms
  on 34 clean sentences. Not a held-out benchmark; recall on real writer errors unknown.
- Version 0.1.5. Next: predicative agreement (cat. 4), style profile config.
## 2026-11-07: style profile: sentence length, virkakieli preset (v0.1.6, inventory S1)

- StyleProfile.max_sentence_words (0 off), STYLE_SENTENCE_LENGTH, preset('virkakieli'),
  CLI --max-sentence-words / --profile. Sources: Kotus virkakielivinkki and
  Kielitoimiston ohjepankki "Pitkät virkkeet" (read 2026-11-07): 15 words, no
  absolute limit. Opt-in only; never `error`.
- Style rule ids (STYLE_*) now in the registry; test_registry also scans
  positional Suggestion('ID', ...) constructors. STYLE_PERSON has only a chapter-level source.
- Not done: LibreOffice settings dialog field, selkokieli preset (Selkokeskus gives
  no numeric threshold I could verify), nominal style / wordiness rules.
- Version 0.1.6.

## 2026-11-07: attribute agreement (v0.1.7, inventory step 4a)

- ATTR_AGREEMENT: adjective attribute and noun in nominative disagree in number
  ("isot talo" -> "isot talot"). Sources: VISK §1302 (etumääritteet kongruoivat
  luvussa ja sijassa), §582. No automatic replacement.
- Skipped on purpose: participles (Voikko tags nähnyt/ollut as adjectives), names,
  quantifier-like words (moni, useat, muut, eri ...), "itse", non-nominative cases,
  anything with ambiguous analyses, punctuation between the words.
- Found while building: a first version flagged "nähneensä sävelet" and "suomalaiset itse"
  on the wiki sweep; both fixed. Now 0 flags on the ~77k-word sweep and 0/34 on the clean smoke set.
- Predicative (post-copula) agreement stays with the parser tier (PRED_NUM).
- Version 0.1.7.

## 2026-11-07: typography rules from the ohjepankki (v0.1.8)

- New: TYPO_PERCENT_SPACE, TYPO_CURRENCY_SPACE, TYPO_CLOCK_FORMAT (style), TYPO_ABBR_DOT.
  Sources are the four ohjepankki pages in the registry (read directly). Page text is not
  copied; docs/ohjepankki-candidates.md has our paraphrased candidate list for the whole site.
- Licence: the ohjepankki footer says CC BY-NC-ND 4.0, so the repo holds links and our own
  paraphrase only. The crawled datasets (ohjepankki 729 pages, VISK partial) are private.
- libvoikko splits sentences at "9:" in "klo 9:15", so the clock check runs on the whole text
  in the pipeline instead of per sentence.
- Precision: 1 hit on the ~77k-word Wikipedia sweep ("Kello 10:45", a true instance of the
  style advice), 0 on the clean smoke set.
- This PR is stacked on #26 (ATTR_AGREEMENT, v0.1.7). Version 0.1.8.

## 2026-11-08: API fallback fixes after review of #29 (v0.1.9)

- send_error override (from #29) left HTTP/1.1 connections open with the request body unread, so
  leftover bytes became the next request ("junkGET" -> a second 501). It now sets
  close_connection and sends Connection: close, like the standard handler.
- HEAD with no handler wrote the JSON body. _send now skips the body for HEAD, keeping Content-Length.
- Raw-socket regression tests in tests/test_api_hardening.py (fail on unfixed code).

## 2026-11-08: opt-in debug logging for the LibreOffice adapter (v0.1.11)
- punakyna/debuglog.py: off by default. ~/.config/punakyna/debug.json (read per call) or PUNAKYNA_DEBUG=1. Options: log (JSONL to <tmpdir>/punakyna-debug.log, 5 MB cap, includes the document text), error_type ("proofreading" default | "spelling" experiment), drop_suggestions.
- Purpose: diagnose the blue smear in LibreOffice's Spelling dialog on macOS (hypothesis: grammar-type error rendering; unproven). Default behaviour unchanged.
## 2026-11-08: TYPO_DECIMAL_POINT (v0.1.10)
- New rule TYPO_DECIMAL_POINT (warning): `3.5 kg` -> `3,5 kg`. Source: https://kielitoimistonohjepankki.fi/ohje/luvut-ja-numerot-desimaaliluvut/ (read directly; SFS 4175, "desimaalipistettä ei suositella suomenkielisiin teksteihin").
- Deliberately narrow: fires only on `N.N` (1-3 digits, 1-2 decimals) directly followed by a unit (%, °C, kg, km, euroa, ...). Dates, clock times, section numbers, versions, IPs, thousands grouping (1.000) and the sports-time form 2.19,03 are not flagged.
- Tests in tests/test_typography.py; wiki sweep (~77k words): 0 hits.

## 2026-11-08: Update feed moved to a fixed release (v0.1.12)
- Olli's LibreOffice "Check for Updates" showed "releases/latest/download/punakyna.update.xml does not exist": every release here is a draft or pre-release, and /releases/latest never resolves to those.
- description.xml now points at https://github.com/ollisulopuisto/punakyna/releases/download/update-feed/punakyna.update.xml (fixed tag `update-feed`).
- update-feed.yml: on a published (non-draft, pre-releases included) release that carries punakyna-full-macos.oxt, regenerate the feed for that tag and upload it to the `update-feed` release, creating it on first run. Drafts do not fire the event, so nothing updates until Olli publishes a release.
- Already-installed OXTs (0.1.11 and older) keep the old URL; only an OXT built from this version on checks the new one. Needs a version bump in each new OXT or LibreOffice sees no update.
- Not verified on a Mac: the real Check for Updates against a published release.

## 2026-11-08: TYPO_RANGE_HYPHEN (v0.1.13)

- New rule TYPO_RANGE_HYPHEN (warning): `20-30` -> `20–30` (ajatusviiva). Source:
  ohjepankki "Ajatusviiva: rajakohdat ja osapuolet" (read 2026-11-08):
  ajatusviiva lukujen rajakohdissa ja osapuolten tuloksissa ("9–12", "2–1").
- Deliberately narrow: flags only pairs where either number is 1-2 digits
  ("16-20", "2-1") or a 4-digit year 1800-2199 ("1853-1862"). Skipped on
  purpose: 3+3-digit pairs (model numbers "737-800" vs ranges "305-310 km" -
  the latter is a known recall gap), "56-3" series models, letter-adjacent
  codes (UTF-8), URL-encoded filenames (%28...), chain identifiers
  (ISBN 978-951-..., ISO dates 2026-11-08) and ISSN/ISBN/DOI contexts.
- Precision: wiki sweep (24 fi.wikipedia articles, ~80k words): 9 hits, all
  true instances of hyphen-for-en-dash (year ranges, page spans, placements).
  Smoke eval: 0 false alarms on 34 clean sentences.
- Version 0.1.13 (pyproject, __init__, description.xml, browser manifest, uv.lock).

## 2026-11-08: TYPO_DATE_FORMAT (v0.1.14)

- New rule TYPO_DATE_FORMAT (warning): ISO date `2025-12-24` -> `24.12.2025`
  and slash date `24/12/2025` -> `24.12.2025`. Source: ohjepankki
  "Ajanilmaukset: päiväys ja vuosiluku" (read 2026-11-08): Finnish uses the
  ascending dotted date; ISO is standard but not recommended in Finnish text,
  slashes are a foreign convention.
- Slash dates: automatic replacement only when the order is unambiguous
  (one group > 12); `3/4/2025` is flagged without a replacement.
  ISO dates run on the whole text (libvoikko splits at "12:") and skip
  timestamps ("2025-04-03 12:30").
- Precision: wiki sweep (24 articles, ~80k words): 2 hits, both ISO
  access-dates in citations ("Viitattu 2024-05-06") - the ohjepankki form
  would be dotted, but references are a borderline register. Smoke eval:
  0 false alarms / 34 clean sentences.
- Version 0.1.14. Stacked on the TYPO_RANGE_HYPHEN PR (v0.1.13).

## 2026-11-08: TYPO_RANGE_HYPHEN guard fixes after #35/#36 review rounds (v0.1.15)

- Equation guards (Devin rounds): pairs inside arithmetic are skipped both
  sides ("2-1=1", "1=2-1", "2-1=x", "1+(2-1)"); assignments and explanations
  still flagged ("Ikä=20-30 vuotta", "Tulos 2-1 = kotijoukkueen voitto").
- Identifier guard: prev labels starting with issn/isbn/ismn/doi skip only
  4+4-digit identifier-shaped pairs; small ranges after inflected labels
  ("ISBN-numeron 5-8 merkkiä") are flagged.
- Regression tests for all cited cases. Version 0.1.15.

## 2026-11-08: TYPO_RANGE_HYPHEN equation guard - variable operands (v0.1.16)

- Devin finding on merged #37: "2-1=x+y" and "2-1=x²" got false range
  suggestions. Equation-RHS variable token now allows single-letter
  variable operands after operators and trailing superscript exponents.
- Prose labels still flagged ("kotijoukkueen voitto", "A-joukkueen",
  "U17-joukkueen", "A/B-testin tulos").
- Regression tests for x+y and x² plus all prior cited cases. Full suite
  213 passed (2 LO sandbox deselects); smoke eval 0 false alarms / 34
  clean. Version 0.1.16.

## 2026-11-12: GitHub Actions CI (ruff + pytest + savutesti)

- Uusi `.github/workflows/ci.yml`: PR- ja main-push-triggeri, ubuntu-latest,
  `permissions: contents: read`, SHA-pinatut actionit, ei artefakteja eika valimuistia.
  Vaiheet: apt (libvoikko1, voikko-fi, python3-uno, xvfb) -> uv sync --frozen
  -> ruff (F-kategoria) -> pytest tests/ -> eval/evaluate.py (informatiivinen).
- Ruff lisatty dev-riippuvuuteen ja lukittu uv.lock:iin; portti F-kategoriaan
  (pyflakes). E-tyyliluokat (E401/E402/E701/E702/E741) eivat viela portaa.
- F-korjaukset erillisessa commitissa: 28 turhaa importtia poistettu,
  3 F841-kasinkorjausta, 1 F541; `punakyna/api.py`:n TokenError-re-export
  sailytetty eksplisiittisena aliaksena (testit tuovat sen punakyna.api:sta).
- Paikallinen ajo (sandbox-Linux, libvoikko 4.3.1 + voikko-fi 2.4 deb-paketeista):
  226 passed, 6 skipped. Savutesti: 0 vaaraa halytysta / 34 puhdasta lausetta.
- CI:n ensimmainen ajo paljasti kolme ymparistovikaa, kaikki korjattu:
  (1) unopkg/soffice kaatui std::bad_alloc:iin kun PATH:in ensimmainen python
  oli virtualenvin (uv run) - LO-apuprosesseille puhdistettu LO_ENV
  (tests/test_lo_xproofreader.py, tests/test_lo_writer_gui.py); tama oli myos
  aiemmin AGENTS.md:ssa mainittu "unopkg fails in Linux sandbox" -ongelman juuri.
  (2) test_oversized_413: Python 3.12+:ssa asiakas nakee BrokenPipen kun
  palvelin hylkaa ylisuuren rungon ennen lukemista; testi hyvaksyy molemmat.
  (3) test_browser_e2e: allekirjoittamaton tilapainen laajennos latautuu vain
  Firefox ESR:ssa; CI asentaa ESR:n mozilla.org:sta.
  CI-ajo 43312317082 vihrea: 226 passed, 6 skipped, ruff siisti, eval 0 FP.
- Ei versiobumpia: CI-muutos ei muuta sovellusta eika mene OXT-pakettiin.

## 2026-12-04: embedded service for Postilaatikko

- `--serve --port 0 --token-stdin --exit-with-parent`: free port, JSON ready
  line on stdout, one-run token from stdin (no token file), exits when stdin
  closes. Fixed `--serve` crashing (cli passed `style_profile`, `serve()`
  did not accept it). Tests: tests/test_serve_embedded.py (need libvoikko).
- Full suite 306 passed, 14 skipped; smoke eval unchanged (0 false alarms / 41).

## 2026-12-04: installable as a command

- pyproject now builds a package (hatchling) with a `punakyna` console script,
  so `uv tool install git+https://github.com/ollisulopuisto/punakyna` gives a
  `punakyna` command. `uv run` from the source tree still works.
- Verified with an isolated `uv tool run --from .`; suite 306 passed / 14
  skipped; smoke eval unchanged (0 false alarms / 41).

## 2026-12-04: Punakynä.app for macOS

- packaging/macos/build_app.py builds a self-contained app: uv-managed
  relocatable CPython 3.13, Punakynä, libvoikko + dependency closure (reuses
  the OXT collector and @loader_path fixups), the voikko-fi dictionary, and a
  compiled launcher (Python runs with -I -B: bytecode is precompiled before
  signing, so running never alters the signed bundle). Signs inside-out last.
- tests/test_macos_app.py (opt-in via PUNAKYNA_APP): empty environment works,
  no library points outside the app, signature valid after running,
  Postilaatikko handshake. Local ad-hoc build: 4/4; app 110 MB, DMG 63 MB.
- .github/workflows/macos-app.yml: manual or tag only; Developer ID signing,
  notarization, stapling, provenance attestation, GitHub Release with the
  corresponding sources. First run 2026-12-05 (see below); signing secrets
  are in the repo.

## 2026-12-05: macOS release workflow and collector fixes

- Fixed `.github/workflows/macos-app.yml` 0 s workflow-file failure on GitHub
  Actions: `runner.temp` is not available in `jobs.<id>.env` (moved
  `KEYCHAIN_PATH` setup into `$GITHUB_ENV` during certificate import, with
  fallback in the `always()` cleanup step).
- Fixed two downstream blockers that would have failed the release build once
  the workflow started:
  1. `adapters/libreoffice/xproofreader/ci_collect_macos.py` called
     `sys.exit(r.returncode)` unconditionally at the end of `main()`, raising
     `SystemExit(0)` inside `packaging/macos/build_app.py` (when run without
     `--skip-sources`) before building the launcher, `Info.plist`, signature,
     and DMG; also matched `icu4c@<major>` dynamically from the linked
     `libicu*.dylib` instead of hardcoding `icu4c@79`.
  2. `Publish the release` step expanded `"${FLAGS[@]}"` on an empty array under
     `set -euo pipefail` in macOS `/bin/bash` (Bash 3.2), which crashes with
     `FLAGS[@]: unbound variable` when `DRAFT=false`; replaced with explicit
     `if [ "$DRAFT" = true ]` branches, `--target "$GITHUB_SHA"`, `--latest`,
     and a tag-vs-`pyproject.toml` version guard.
- Added regression tests in `tests/test_macos_packaging.py` and updated
  `README.md`, `ROADMAP.md`, `CHANGELOG.md`, and `TODO.md`.
- Merged as #66. The workflow then ran green and published v0.1.29 and
  v0.1.30 (Latest) on 2026-12-05.
- 2026-12-16: v0.1.30 checked on a Mac: SHA256.txt matches; the DMG and the
  app inside are Developer ID signed, notarized and stapled (`spctl`
  accepted, `stapler validate`, `codesign --verify --deep --strict`).
  Not checked: running the app from the DMG with Postilaatikko.

## 2026-12-05: pilkkukorjauksen alue kattaa edeltävän välin (v0.1.30)

- ", <sana>" -korvaukset (SUBORD, RELATIVE, RINNASTUS, MUTTA_VAAN) jättivät
  välilyönnin pilkun eteen, kun editori korvasi vain sanan. Alku on nyt
  `_gap_start` (sanaa edeltävät välilyönnit mukaan, ei muita merkkejä).
- 309 testiä läpi; eval: 0 väärää hälytystä / 41.
- Seuraavaksi: julkaise 0.1.30 (macos-app.yml, tag v0.1.30), jotta
  Postilaatikon päivittäjä hakee sen.
