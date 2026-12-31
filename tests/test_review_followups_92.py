"""Regression tests for PR #81-#91 review follow-ups (PR #92)."""
import json
from pathlib import Path
import sys
import urllib.request

import pytest

from punakyna import cli, kotus, pipeline
from punakyna.pipeline import check_text

REPO = Path(__file__).resolve().parent.parent


# PR #85: literal "yli päätään" must not be rewritten to "ylipäätään".
def test_yli_paataan_literal_not_flagged():
    suggs = check_text('Vesi nousi yli päätään.', use_gc=False, use_spelling=False)
    assert not any(s.rule == 'TYPO_SANAPARI' for s in suggs)


# PR #91: compound noun built on language stem must stay clean.
def test_suomenkielioppi_and_compounds_not_flagged():
    for text in ('Suomenkielioppi on mielenkiintoista.', 'Tämä on suomenkielinen teos.'):
        suggs = check_text(text, use_gc=False, use_spelling=False)
        assert not any(s.rule == 'TYPO_SANAPARI' for s in suggs), text


# PR #89: kotus.import_kotus caps download size before SHA-256 verification.
def test_kotus_download_exceeds_size_cap(monkeypatch, tmp_path):
    monkeypatch.setattr(kotus, 'MAX_KOTUS_BYTES', 64)

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n=-1):
            assert n == 65
            return b'x' * 65

    monkeypatch.setattr(urllib.request, 'urlopen', lambda req, timeout=60: _FakeResp())
    with pytest.raises(ValueError, match='ylittää'):
        kotus.import_kotus(target_dir=tmp_path / 'out', verify_sha256=False)


# PR #90: --ignore-words must also silence COMPOUND_KOTUS_* findings.
def test_cli_kotus_respects_ignore_words(tmp_path, capsys):
    src = tmp_path / 'sample_kotus.tsv'
    src.write_text(
        'Hakusana\tHomonymia\tSanaluokka\tTaivutustiedot\n'
        'harvinainen kieli\t\t\t\n',
        encoding='utf-8',
    )
    kotus_dir = tmp_path / 'kotus_idx'
    kotus.import_kotus(target_dir=kotus_dir, source_file=src, verify_sha256=False)

    doc = tmp_path / 'doc.txt'
    doc.write_text('Opiskelen harvinaisenkieli? Ei, harvinainenkieli toimii.\n', encoding='utf-8')

    # Baseline: flagged without --ignore-words
    assert cli.main([
        str(doc), '--no-user-wordlist', '--no-spelling', '--no-rules',
        '--kotus', '--kotus-dir', str(kotus_dir), '--json',
    ]) == 0
    base = json.loads(capsys.readouterr().out)
    assert any(d['rule'] == 'COMPOUND_KOTUS_APART' for d in base)

    # Filtered with --ignore-words
    assert cli.main([
        str(doc), '--no-user-wordlist', '--no-spelling', '--no-rules',
        '--ignore-words', 'harvinainenkieli',
        '--kotus', '--kotus-dir', str(kotus_dir), '--json',
    ]) == 0
    filtered = json.loads(capsys.readouterr().out)
    assert not any(d['rule'] == 'COMPOUND_KOTUS_APART' for d in filtered)


# PR #90: public merge_suggestion_spans / overlaps_any helpers.
def test_public_span_helpers_exported_and_used():
    assert callable(pipeline.merge_suggestion_spans)
    assert callable(pipeline.overlaps_any)
    cli_src = (REPO / 'punakyna' / 'cli.py').read_text(encoding='utf-8')
    assert '_merge_spans' not in cli_src
    assert '_overlaps_any' not in cli_src


# PR #88: build_app.py filters staging dir to regular/symlinked .dylib files only.
def test_build_app_filters_staged_dylibs(tmp_path):
    sys.path.insert(0, str(REPO / 'packaging' / 'macos'))
    import build_app

    (tmp_path / 'libvoikko.1.dylib').write_bytes(b'fake')
    (tmp_path / 'libhfstospell.dylib').write_bytes(b'fake')
    (tmp_path / '.DS_Store').write_bytes(b'junk')
    (tmp_path / 'LICENSE.txt').write_text('GPL', encoding='utf-8')
    (tmp_path / 'subdir.dylib').mkdir()
    assert build_app._list_staged_dylibs(str(tmp_path)) == [
        'libhfstospell.dylib',
        'libvoikko.1.dylib',
    ]


# PR #88: macos-app.yml corresponding-sources step must fail on missing files.
def test_macos_workflow_corresponding_sources_no_silent_skip():
    wf = (REPO / '.github' / 'workflows' / 'macos-app.yml').read_text(encoding='utf-8')
    step = wf.split('- name: Package corresponding sources', 1)[1].split('\n      - name:', 1)[0]
    assert 'if [ -f "$f" ]; then\n              cp "$f" "$SRC_DIR/build-recipe/"\n            fi' not in step
    assert 'missing+=("$f")' in step


# PR #82: ci.yml checks out full history so baseline-pinned parity tests run in CI.
def test_ci_workflow_fetches_full_history():
    wf = (REPO / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    assert 'fetch-depth: 0' in wf


# PR #87: --no-default-token startup message guides user to --enroll-app.
def test_no_default_token_message_mentions_enroll_app():
    api_src = (REPO / 'punakyna' / 'api.py').read_text(encoding='utf-8')
    msg_lines = [ln for ln in api_src.splitlines() if 'Jaettu perus-tunnus pois käytöstä' in ln]
    assert msg_lines and '--enroll-app' in msg_lines[0]
