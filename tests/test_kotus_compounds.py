"""Tests for CC BY 4.0 Kotus Nykysuomen sanalista importer and compound prototype.

Uses only tiny synthetic fixtures — no third-party Kotus data is committed.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from punakyna import kotus

ROOT = Path(__file__).resolve().parent.parent

SYNTH_TSV = '\ufeff' + '\n'.join([
    'Hakusana\tHomonymia\tSanaluokka\tTaivutustiedot',
    'suomen kieli\t\t\t',
    'englannin kieli\t\t\t',
    'ajan mittaan\t\t\t',
    'alun perin\t\t\t',
    'alla oleva\t\t\t',
    'à la carte ‑annos\t\t\t',  # non-breaking hyphen + 3+ words: excluded
    'tieto\t\tsubstantiivi\t1',
    'kone\t\tsubstantiivi\t48',
    'tietokone\t\tsubstantiivi\t',
    'jää\t\tsubstantiivi\t18',
    'kiekko\t\tsubstantiivi\t1',
    'jääkiekko\t\tsubstantiivi\t',
    'suomenkielinen\t\tadjektiivi\t38',
    'auto\t\tsubstantiivi\t1',
    'tie\t\tsubstantiivi\t18',
    'autotie\t\tsubstantiivi\t',
    'ja\t\tkonjunktio\t99',
    'ensi sijassa\t\t\t',
    'ensisijassa\t\tadverbi\t99',  # exists joined in Kotus -> must NOT be flagged!
]) + '\n'


def test_parse_kotus_tsv_extracts_headwords_and_safe_apart_map():
    lex = kotus.parse_kotus_tsv(SYNTH_TSV)
    assert 'tietokone' in lex.headwords
    assert 'suomen kieli' in lex.headwords
    assert lex.apart_from_joined['suomenkieli'] == 'suomen kieli'
    assert lex.apart_from_joined['englanninkieli'] == 'englannin kieli'
    assert lex.apart_from_joined['ajanmittaan'] == 'ajan mittaan'
    # Joined form exists as headword in Kotus -> must NOT be flagged as apart.
    assert 'ensisijassa' not in lex.apart_from_joined
    # 3-word / NBH entry excluded.
    assert not any('carte' in k for k in lex.apart_from_joined)
    assert 'suomenkielinen' in lex.headwords
    assert 'suomenkielinen' not in lex.apart_from_joined


def test_parse_kotus_tsv_rejects_bad_header():
    with pytest.raises(ValueError, match='otsake'):
        kotus.parse_kotus_tsv('väärä\totsikko\nfoo\tbar\n')


def test_import_from_file_writes_attribution_and_verifies_sha256(tmp_path):
    src = tmp_path / 'sample.txt'
    src.write_text(SYNTH_TSV, encoding='utf-8')
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    out_dir = tmp_path / 'out'

    meta = kotus.import_kotus(
        target_dir=out_dir,
        source_file=src,
        expected_sha256=sha,
        verify_sha256=True,
    )
    assert meta['sha256'] == sha
    assert meta['license'] == 'CC BY 4.0'
    assert meta['headword_count'] > 0
    assert meta['apart_pair_count'] == 5

    attr = (out_dir / 'ATTRIBUTION.txt').read_text(encoding='utf-8')
    assert 'CC BY 4.0' in attr
    assert 'Kotimaisten kielten keskus' in attr
    assert kotus.KOTUS_2024_URL in attr

    loaded = kotus.load_kotus_index(out_dir)
    assert loaded.apart_from_joined['suomenkieli'] == 'suomen kieli'
    assert 'tietokone' in loaded.headwords

    # SHA mismatch fails loudly without replacing existing output.
    bad_out = tmp_path / 'bad_out'
    with pytest.raises(ValueError, match='SHA-256'):
        kotus.import_kotus(
            target_dir=bad_out,
            source_file=src,
            expected_sha256='0' * 64,
            verify_sha256=True,
        )
    assert not (bad_out / 'kotus_index.json').exists()


def test_import_refuses_inside_git_repo_by_default(tmp_path):
    fake_repo = tmp_path / 'repo'
    (fake_repo / '.git').mkdir(parents=True)
    src = tmp_path / 'sample.txt'
    src.write_text(SYNTH_TSV, encoding='utf-8')
    out_inside = fake_repo / 'data' / 'kotus'

    with pytest.raises(ValueError, match='git'):
        kotus.import_kotus(
            target_dir=out_inside,
            source_file=src,
            verify_sha256=False,
        )
    assert not (out_inside / 'kotus_index.json').exists()


def test_load_kotus_index_missing_gives_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError, match='import_kotus'):
        kotus.load_kotus_index(tmp_path / 'missing')


def test_check_compounds_kotus_apart_and_case_preservation():
    lex = kotus.parse_kotus_tsv(SYNTH_TSV)
    text = 'Suomenkieli on kaunista, ja opiskelen myös englanninkieli alunperin.'
    suggs = kotus.check_compounds_kotus(text, lex)
    rules = [(s.rule, text[s.start:s.end], s.replacements) for s in suggs]
    assert rules == [
        ('COMPOUND_KOTUS_APART', 'Suomenkieli', ['Suomen kieli']),
        ('COMPOUND_KOTUS_APART', 'englanninkieli', ['englannin kieli']),
        ('COMPOUND_KOTUS_APART', 'alunperin', ['alun perin']),
    ]
    assert all(s.severity == 'info' and s.category == 'style' for s in suggs)

    # Already-separate and valid headword forms produce zero findings.
    clean = 'Suomen kieli on suomenkielinen. Alun perin tämä toimi ajan mittaan ensisijassa.'
    assert kotus.check_compounds_kotus(clean, lex) == []


def test_check_compounds_kotus_split_prototype_and_guards():
    lex = kotus.parse_kotus_tsv(SYNTH_TSV)
    text = 'Uusi tieto kone ja auto tie. Lisäksi jää kiekko ja suomen kieli.'
    # Default include_splits=False only checks closed joins.
    assert kotus.check_compounds_kotus(text, lex, include_splits=False) == []

    suggs = kotus.check_compounds_kotus(text, lex, include_splits=True)
    got = [(s.rule, text[s.start:s.end], s.replacements) for s in suggs]
    assert got == [
        ('COMPOUND_KOTUS_JOIN', 'tieto kone', ['tietokone']),
        ('COMPOUND_KOTUS_JOIN', 'auto tie', ['autotie']),
        ('COMPOUND_KOTUS_JOIN', 'jää kiekko', ['jääkiekko']),
    ]
    # 'suomen kieli' is an official multiword entry -> MUST NOT be joined!
    assert not any('suomen' in text[s.start:s.end].lower() for s in suggs)


def test_import_kotus_cli_file_and_check_text(tmp_path):
    src = tmp_path / 'sample.txt'
    src.write_text(SYNTH_TSV, encoding='utf-8')
    out_dir = tmp_path / 'kotus_data'

    res = subprocess.run(
        [
            sys.executable, str(ROOT / 'scripts' / 'import_kotus.py'),
            '--file', str(src),
            '--out-dir', str(out_dir),
            '--no-verify-sha256',
            '--json',
        ],
        capture_output=True, text=True, check=False,
    )
    assert res.returncode == 0, res.stderr
    meta = json.loads(res.stdout)
    assert meta['license'] == 'CC BY 4.0'
    assert meta['apart_pair_count'] == 5

    chk = subprocess.run(
        [
            sys.executable, str(ROOT / 'scripts' / 'import_kotus.py'),
            '--out-dir', str(out_dir),
            '--check-text', 'Tämä suomenkieli toimii.',
            '--json',
        ],
        capture_output=True, text=True, check=False,
    )
    assert chk.returncode == 0, chk.stderr
    findings = json.loads(chk.stdout)['findings']
    assert len(findings) == 1
    assert findings[0]['rule'] == 'COMPOUND_KOTUS_APART'
    assert findings[0]['replacements'] == ['suomen kieli']
