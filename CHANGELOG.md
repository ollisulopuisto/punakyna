# Changelog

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
