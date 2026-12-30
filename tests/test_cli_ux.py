"""CLI UX -testit: --context (rivinäkymä + ^-osoitin) ja --max-issues."""
import json
import unicodedata

import pytest

from punakyna.cli import _line_starts, _print_context_suggestion, main
from punakyna.pipeline import Suggestion


def _display_width(s):
    width = 0
    for ch in s:
        if unicodedata.combining(ch) or unicodedata.category(ch) == 'Cf':
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
    return width


def test_context_single_line_and_default_unchanged(tmp_path, capsys):
    doc = tmp_path / 'single.txt'
    doc.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')

    # Default text output must remain unchanged when --context is omitted
    assert main([str(doc), '--no-spelling']) == 0
    default_out = capsys.readouterr().out
    assert '[warning/TYPO_UNIT_SPACE] merkit 6-10: "10kg"' in default_out
    assert '    ehdotukset: 10\xa0kg' in default_out
    assert '^^^^' not in default_out

    # --context prints header, source line, caret underline, message, replacements
    assert main([str(doc), '--no-spelling', '--context']) == 0
    ctx_lines = capsys.readouterr().out.splitlines()
    assert ctx_lines[0] == f'{doc}:1:7: [warning/TYPO_UNIT_SPACE]'
    assert ctx_lines[1] == '  Ostin 10kg omenaa.'
    assert ctx_lines[2] == '        ^^^^'
    assert ctx_lines[2].index('^') == ctx_lines[1].index('10kg')
    assert ctx_lines[3].startswith('  ') and len(ctx_lines[3].strip()) > 0
    assert ctx_lines[4] == '  ehdotukset: 10\xa0kg'


def test_context_multiline_file(tmp_path, capsys):
    doc = tmp_path / 'multi.txt'
    doc.write_text('Tämä on hyvä rivi.\nOstin 10kg omenaa.\nKolmas rivi on puhdas.\n', encoding='utf-8')

    assert main([str(doc), '--no-spelling', '--context']) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f'{doc}:2:7: [warning/TYPO_UNIT_SPACE]'
    assert lines[1] == '  Ostin 10kg omenaa.'
    assert lines[2] == '        ^^^^'
    assert lines[2].index('^') == lines[1].index('10kg')


def test_context_tab_indented_line(tmp_path, capsys):
    doc = tmp_path / 'tabs.txt'
    doc.write_text('\tOstin 10kg omenaa.\n', encoding='utf-8')

    assert main([str(doc), '--no-spelling', '--context']) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f'{doc}:1:8: [warning/TYPO_UNIT_SPACE]'
    assert lines[1] == '  \tOstin 10kg omenaa.'
    assert lines[2] == '  \t      ^^^^'
    assert lines[2].index('^') == lines[1].index('10kg')


def test_context_emoji_prefixed_line(tmp_path, capsys):
    doc = tmp_path / 'emoji.txt'
    doc.write_text('😀 Ostin 10kg omenaa.\n', encoding='utf-8')

    assert main([str(doc), '--no-spelling', '--context']) == 0
    lines = capsys.readouterr().out.splitlines()
    # 1-indexed codepoint column: 😀(1) ' '(2) Ostin(3-7) ' '(8) -> 10kg starts at col 9
    assert lines[0] == f'{doc}:1:9: [warning/TYPO_UNIT_SPACE]'
    assert lines[1] == '  😀 Ostin 10kg omenaa.'
    caret_prefix = lines[2][:lines[2].index('^')]
    line_prefix = lines[1][:lines[1].index('10kg')]
    assert _display_width(caret_prefix) == _display_width(line_prefix)
    assert lines[2].strip() == '^^^^'


def test_context_multiline_span_clamped_and_zero_width_and_crlf(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'span.txt'
    text = 'Eka rivi tässä\nToinen rivi\nKolmas rivi\n'
    doc.write_text(text, encoding='utf-8')

    fake = [
        Suggestion(
            rule='TEST_MULTILINE',
            category='typography',
            start=4,
            end=text.index('Kolmas'),
            message='Monirivinen havainto.',
            replacements=[],
            severity='warning',
        ),
        Suggestion(
            rule='TEST_ZERO',
            category='typography',
            start=0,
            end=0,
            message='Nollalevyinen havainto.',
            replacements=[],
            severity='info',
        ),
    ]
    monkeypatch.setattr('punakyna.cli.check_text', lambda *a, **kw: fake)

    assert main([str(doc), '--context']) == 0
    lines = capsys.readouterr().out.splitlines()

    # Multi-line span clamped strictly to the first line
    assert lines[0] == f'{doc}:1:5: [warning/TEST_MULTILINE]'
    assert lines[1] == '  Eka rivi tässä'
    assert lines[2] == '      ^^^^^^^^^^'
    assert lines[3] == '  Monirivinen havainto.'
    assert not any('ehdotukset:' in ln for ln in lines[:5])

    # Zero-width span gets min width 1
    assert lines[4] == f'{doc}:1:1: [info/TEST_ZERO]'
    assert lines[5] == '  Eka rivi tässä'
    assert lines[6] == '  ^'
    assert lines[7] == '  Nollalevyinen havainto.'

    # Direct CRLF test: trailing \r stripped and span clamped before \r\n
    crlf = 'Eka rivi tässä\r\nToinen rivi\r\n'
    s_crlf = Suggestion(
        rule='TEST_CRLF',
        category='typography',
        start=4,
        end=len(crlf) - 2,
        message='CRLF-testi.',
        replacements=[],
        severity='warning',
    )
    _print_context_suggestion('crlf.txt', crlf, _line_starts(crlf), s_crlf)
    crlf_lines = capsys.readouterr().out.splitlines()
    assert crlf_lines[0] == 'crlf.txt:1:5: [warning/TEST_CRLF]'
    assert crlf_lines[1] == '  Eka rivi tässä'
    assert '\r' not in crlf_lines[1]
    assert crlf_lines[2] == '      ^^^^^^^^^^'


def test_max_issues_text_compact_json_and_multifile(monkeypatch, tmp_path, capsys):
    f1 = tmp_path / 'a.txt'
    f2 = tmp_path / 'b.txt'
    f3 = tmp_path / 'c.txt'
    f1.write_text('Virhe yksi tässä.\n', encoding='utf-8')
    f2.write_text('Virhe kaksi ja kolme.\n', encoding='utf-8')
    f3.write_text('Puhdas.\n', encoding='utf-8')

    per_file = {
        'Virhe yksi tässä.\n': [
            Suggestion(rule='R1', category='typography', start=0, end=5, message='m1', replacements=['a'], severity='warning'),
        ],
        'Virhe kaksi ja kolme.\n': [
            Suggestion(rule='R2', category='typography', start=0, end=5, message='m2', replacements=['b'], severity='warning'),
            Suggestion(rule='R3', category='grammar', start=6, end=11, message='m3', replacements=['c'], severity='error'),
        ],
        'Puhdas.\n': [],
    }
    monkeypatch.setattr('punakyna.cli.check_text', lambda text, *a, **kw: per_file[text])

    # Single-file text with --context
    assert main([str(f2), '--context', '--max-issues', '1']) == 0
    out_ctx = capsys.readouterr().out
    assert '[warning/R2]' in out_ctx
    assert '[error/R3]' not in out_ctx
    assert '... (näytettiin 1/2 havaintoa)' in out_ctx

    # Single-file compact
    assert main([str(f2), '--format', 'compact', '--max-issues', '1']) == 0
    out_cmp = capsys.readouterr().out
    assert '[R2]' in out_cmp and '[R3]' not in out_cmp
    assert '... (näytettiin 1/2 havaintoa)' in out_cmp

    # Single-file json (valid JSON, no trailing text note)
    assert main([str(f2), '--format', 'json', '--max-issues', '1']) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 1 and data[0]['rule'] == 'R2'

    # Multi-file text caps across the run and does not lie about hidden errors
    assert main([str(f1), str(f2), str(f3), '--max-issues', '2']) == 0
    out_multi = capsys.readouterr().out
    assert '[warning/R1]' in out_multi
    assert '[warning/R2]' in out_multi
    assert '[error/R3]' not in out_multi
    assert f'=== {f3} ===\nEi havaittuja virheitä.' in out_multi
    assert '... (näytettiin 2/3 havaintoa)' in out_multi

    # Multi-file text when cap reached before f2: f2 must NOT say clean or empty header
    assert main([str(f1), str(f2), '--max-issues', '1']) == 0
    out_cap1 = capsys.readouterr().out
    assert '[warning/R1]' in out_cap1
    assert f'=== {f2} ===' not in out_cap1
    assert 'Ei havaittuja virheitä.' not in out_cap1
    assert '... (näytettiin 1/3 havaintoa)' in out_cap1

    # Multi-file json caps total across files
    assert main([str(f1), str(f2), str(f3), '--json', '--max-issues', '2']) == 0
    multi_data = json.loads(capsys.readouterr().out)
    total = sum(len(v) for v in multi_data['files'].values())
    assert total == 2
    assert len(multi_data['files'][str(f1)]) == 1
    assert len(multi_data['files'][str(f2)]) == 1
    assert len(multi_data['files'][str(f3)]) == 0

    # --max-issues 0 means unlimited
    assert main([str(f1), str(f2), '--json', '--max-issues', '0']) == 0
    all_data = json.loads(capsys.readouterr().out)
    assert sum(len(v) for v in all_data['files'].values()) == 3


def test_max_issues_does_not_hide_fail_on(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'ci.txt'
    doc.write_text('Ensimmäinen ja toinen.\n', encoding='utf-8')
    fake = [
        Suggestion(rule='S1', category='style', start=0, end=5, message='tyylihuomio', replacements=[], severity='style'),
        Suggestion(rule='E1', category='grammar', start=12, end=14, message='selvä virhe', replacements=[], severity='error'),
    ]
    monkeypatch.setattr('punakyna.cli.check_text', lambda *a, **kw: fake)

    rc = main([str(doc), '--max-issues', '1', '--fail-on', 'error'])
    out = capsys.readouterr().out
    assert rc == 1
    assert '[style/S1]' in out
    assert '[error/E1]' not in out
    assert '... (näytettiin 1/2 havaintoa)' in out


def test_max_issues_negative_rejected(capsys):
    with pytest.raises(SystemExit) as exc:
        main(['--max-issues', '-1'])
    assert exc.value.code == 2
    assert '--max-issues' in capsys.readouterr().err


def test_context_does_not_affect_github_format(tmp_path, capsys):
    doc = tmp_path / 'gh.txt'
    doc.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    assert main([str(doc), '--no-spelling', '--format', 'github', '--context']) == 0
    out = capsys.readouterr().out
    assert out.startswith(f'::warning file={doc},line=1,col=7,title=TYPO_UNIT_SPACE::')
    assert '^^^^' not in out
