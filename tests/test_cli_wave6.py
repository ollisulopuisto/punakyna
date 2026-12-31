"""Wave 6 CLI UX -testit: --version/-V, --only-rules ja --detect-repetition."""
import importlib.metadata
import json
import re

import pytest

from punakyna import cli
from punakyna.pipeline import Suggestion


def test_version_flag_and_short_flag(capsys):
    for flag in ('--version', '-V'):
        with pytest.raises(SystemExit) as exc:
            cli.main([flag])
        assert exc.value.code == 0
        io = capsys.readouterr()
        out = io.out.strip()
        assert out.startswith('punakyna '), out
        ver = out.split(' ', 1)[1]
        assert ver and ver != 'unknown'
        assert re.match(r'^punakyna \S+$', out)


def test_get_version_fallbacks(monkeypatch, tmp_path):
    # 1. importlib.metadata path
    monkeypatch.setattr(importlib.metadata, 'version', lambda name: '9.9.9')
    assert cli._get_version() == '9.9.9'

    # 2. PackageNotFoundError -> pyproject.toml fallback
    def missing_pkg(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, 'version', missing_pkg)
    fake_root = tmp_path / 'pkg'
    fake_pkg = fake_root / 'punakyna'
    fake_pkg.mkdir(parents=True)
    (fake_root / 'pyproject.toml').write_text(
        '[project]\nname = "punakyna"\nversion = "1.2.3"\n',
        encoding='utf-8',
    )
    monkeypatch.setattr(cli, '__file__', str(fake_pkg / 'cli.py'))
    assert cli._get_version() == '1.2.3'

    # 3. Missing pyproject.toml -> 'unknown'
    (fake_root / 'pyproject.toml').unlink()
    assert cli._get_version() == 'unknown'


def test_only_rules_filters_output_fail_on_max_issues_diff_apply_html_stats(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'sample.txt'
    text = 'Ostin 10kg omenaa.\n'
    doc.write_text(text, encoding='utf-8')

    fake_suggs = [
        Suggestion('RULE_A', 'typography', 'warning', 6, 10, 'msg A', ['10\xa0kg']),
        Suggestion('RULE_B', 'grammar', 'error', 0, 5, 'msg B', ['Osti']),
        Suggestion('RULE_C', 'style', 'style', 11, 17, 'msg C', []),
    ]
    monkeypatch.setattr(cli, 'check_text', lambda *a, **kw: list(fake_suggs))

    # JSON output keeps only selected rules (whitespace trimmed)
    assert cli.main([str(doc), '--only-rules', ' RULE_A , RULE_C ', '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert [d['rule'] for d in data] == ['RULE_A', 'RULE_C']

    # --fail-on evaluates filtered findings only (RULE_B error excluded -> exit 0)
    assert cli.main([str(doc), '--only-rules', 'RULE_A', '--fail-on', 'error']) == 0
    capsys.readouterr()
    assert cli.main([str(doc), '--only-rules', 'RULE_A', '--fail-on', 'warning']) == 1
    capsys.readouterr()

    # --max-issues counts filtered findings only
    assert cli.main([str(doc), '--only-rules', 'RULE_A,RULE_C', '--max-issues', '1']) == 0
    out_max = capsys.readouterr().out
    assert '[warning/RULE_A]' in out_max
    assert '[error/RULE_B]' not in out_max
    assert '... (näytettiin 1/2 havaintoa)' in out_max

    # --diff applies only allowed rules
    assert cli.main([str(doc), '--only-rules', 'RULE_A', '--diff']) == 0
    diff_out = capsys.readouterr().out
    assert '10\xa0kg' in diff_out
    assert 'Osti ' not in diff_out

    # --apply applies only allowed rules
    assert cli.main([str(doc), '--only-rules', 'RULE_A', '--apply']) == 0
    apply_out = capsys.readouterr().out
    assert apply_out == 'Ostin 10\xa0kg omenaa.\n'

    # --html contains only allowed rules
    assert cli.main([str(doc), '--only-rules', 'RULE_C', '--html']) == 0
    html_out = capsys.readouterr().out
    assert 'RULE_C' in html_out
    assert 'RULE_A' not in html_out
    assert 'RULE_B' not in html_out

    # --stats counts only allowed rules
    assert cli.main([str(doc), '--only-rules', 'RULE_A', '--stats', '--json']) == 0
    stats_data = json.loads(capsys.readouterr().out)
    assert stats_data['stats']['total_suggestions'] == 1
    assert [d['rule'] for d in stats_data['suggestions']] == ['RULE_A']


def test_only_rules_combined_with_ignore_rules(tmp_path, capsys):
    doc = tmp_path / 'both.txt'
    doc.write_text('Ostin 10kg omenaa ja tuntematonsana.\n', encoding='utf-8')

    # Real pipeline: both rules present without filters
    assert cli.main([str(doc), '--json']) == 0
    all_rules = {d['rule'] for d in json.loads(capsys.readouterr().out)}
    assert 'TYPO_UNIT_SPACE' in all_rules
    assert 'SPELL' in all_rules

    # --only-rules narrows, --ignore-rules excludes from it
    assert cli.main([
        str(doc),
        '--only-rules', 'TYPO_UNIT_SPACE,SPELL',
        '--ignore-rules', 'SPELL',
        '--json',
    ]) == 0
    filtered = {d['rule'] for d in json.loads(capsys.readouterr().out)}
    assert filtered == {'TYPO_UNIT_SPACE'}

    # Case-sensitive like --ignore-rules
    assert cli.main([str(doc), '--only-rules', 'typo_unit_space', '--json']) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_only_rules_empty_means_no_filter(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'empty.txt'
    doc.write_text('Testi.\n', encoding='utf-8')
    fake = [Suggestion('RULE_A', 'typography', 'warning', 0, 5, 'm', [])]
    monkeypatch.setattr(cli, 'check_text', lambda *a, **kw: list(fake))

    assert cli.main([str(doc), '--only-rules', ' , ', '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert [d['rule'] for d in data] == ['RULE_A']


def test_detect_repetition_flag_and_style_profile(monkeypatch, tmp_path, capsys):
    parser = cli.build_parser()
    args_off = parser.parse_args([])
    assert args_off.detect_repetition is False
    profile_off = cli._style_profile(args_off)
    assert 'detect_repetition' not in profile_off

    args_on = parser.parse_args(['--detect-repetition'])
    assert args_on.detect_repetition is True
    profile_on = cli._style_profile(args_on)
    assert profile_on['detect_repetition'] is True

    # Wired into check_text call via main()
    doc = tmp_path / 'rep.txt'
    doc.write_text('Puhdas virke.\n', encoding='utf-8')
    seen_profiles = []

    def spy_check(text, **kw):
        seen_profiles.append(kw.get('style_profile'))
        return []

    monkeypatch.setattr(cli, 'check_text', spy_check)
    assert cli.main([str(doc), '--detect-repetition']) == 0
    capsys.readouterr()
    assert len(seen_profiles) == 1
    assert seen_profiles[0]['detect_repetition'] is True

    assert cli.main([str(doc)]) == 0
    capsys.readouterr()
    assert 'detect_repetition' not in seen_profiles[1]
