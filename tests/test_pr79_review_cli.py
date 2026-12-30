"""PR #79 review regression tests for punakyna.cli."""
import builtins
import os
import sys

import pytest

from punakyna.cli import _gh_escape, _gh_prop_escape, main
from punakyna.pipeline import Suggestion


def test_apply_rejects_multiple_files(tmp_path, capsys):
    f1 = tmp_path / 'a.txt'
    f2 = tmp_path / 'b.txt'
    f1.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    f2.write_text('Ostin 20kg omenaa.\n', encoding='utf-8')

    rc = main([str(f1), str(f2), '--apply'])
    io = capsys.readouterr()
    assert rc == 2
    assert io.out == ''
    assert '--apply' in io.err

    d = tmp_path / 'dir'
    d.mkdir()
    (d / 'one.txt').write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    (d / 'two.txt').write_text('Ostin 20kg omenaa.\n', encoding='utf-8')
    rc_dir = main([str(d), '--apply'])
    io_dir = capsys.readouterr()
    assert rc_dir == 2
    assert io_dir.out == ''
    assert '--apply' in io_dir.err

    # Single file continues to work
    rc_one = main([str(f1), '--apply'])
    io_one = capsys.readouterr()
    assert rc_one == 0
    assert '10\xa0kg' in io_one.out


def test_html_rejects_multiple_files(tmp_path, capsys):
    f1 = tmp_path / 'a.txt'
    f2 = tmp_path / 'b.txt'
    f1.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    f2.write_text('Ostin 20kg omenaa.\n', encoding='utf-8')

    rc = main([str(f1), str(f2), '--html'])
    io = capsys.readouterr()
    assert rc == 2
    assert io.out == ''
    assert '--html' in io.err

    d = tmp_path / 'dir'
    d.mkdir()
    (d / 'one.txt').write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    (d / 'two.txt').write_text('Ostin 20kg omenaa.\n', encoding='utf-8')
    rc_dir = main([str(d), '--html'])
    io_dir = capsys.readouterr()
    assert rc_dir == 2
    assert io_dir.out == ''
    assert '--html' in io_dir.err

    # Single file continues to work
    rc_one = main([str(f1), '--html'])
    io_one = capsys.readouterr()
    assert rc_one == 0
    assert '<!doctype html>' in io_one.out


def test_crlf_preserved_on_read_and_apply(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'crlf.txt'
    raw = b'H\xc3\xa4n osti 10kg omenaa.\r\nToinen rivi.\r\n'
    doc.write_bytes(raw)

    seen = []
    real_check = __import__('punakyna.cli', fromlist=['check_text']).check_text

    def spy_check(text, *a, **kw):
        seen.append(text)
        return real_check(text, *a, **kw)

    monkeypatch.setattr('punakyna.cli.check_text', spy_check)

    rc = main([str(doc), '--apply', '--no-spelling'])
    io = capsys.readouterr()
    assert rc == 0
    assert seen == ['Hän osti 10kg omenaa.\r\nToinen rivi.\r\n']
    assert io.out == 'Hän osti 10\xa0kg omenaa.\r\nToinen rivi.\r\n'


def test_preflight_reads_all_files_before_stdout(tmp_path, capsys):
    good = tmp_path / 'good.txt'
    good.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')
    missing = tmp_path / 'missing.txt'
    bad_utf8 = tmp_path / 'bad.txt'
    bad_utf8.write_bytes(b'\xff\xfe\x80\n')

    for second in (missing, bad_utf8):
        for extra in (['--format', 'compact'], ['--diff'], ['--stats'], []):
            rc = main([str(good), str(second), *extra])
            io = capsys.readouterr()
            assert rc == 2, (second, extra, rc, io)
            assert io.out == '', (second, extra, io.out)
            assert 'Virhe:' in io.err
            assert 'Traceback' not in io.err


def test_missing_and_invalid_utf8_and_oserror_no_traceback(monkeypatch, tmp_path, capsys):
    missing = tmp_path / 'ei_ole.txt'
    rc = main([str(missing)])
    io = capsys.readouterr()
    assert rc == 2
    assert io.out == ''
    assert 'Virhe:' in io.err and str(missing) in io.err
    assert 'Traceback' not in io.err

    bad = tmp_path / 'invalid.txt'
    bad.write_bytes(b'\xc3\x28\xff')
    rc2 = main([str(bad)])
    io2 = capsys.readouterr()
    assert rc2 == 2
    assert io2.out == ''
    assert 'Virhe:' in io2.err and str(bad) in io2.err
    assert 'Traceback' not in io2.err

    locked = tmp_path / 'locked.txt'
    locked.write_text('Testi.', encoding='utf-8')
    real_open = builtins.open

    def deny_locked(path, *a, **kw):
        if os.fspath(path) == str(locked):
            raise PermissionError(13, 'Permission denied', str(locked))
        return real_open(path, *a, **kw)

    monkeypatch.setattr(builtins, 'open', deny_locked)
    rc3 = main([str(locked)])
    io3 = capsys.readouterr()
    assert rc3 == 2
    assert io3.out == ''
    assert 'Virhe:' in io3.err and str(locked) in io3.err
    assert 'Traceback' not in io3.err


def test_wordlist_errors_return_exit_2_without_traceback(monkeypatch, tmp_path, capsys):
    doc = tmp_path / 'ok.txt'
    doc.write_text('Puhdas virke.\n', encoding='utf-8')

    missing_wl = tmp_path / 'no_wl.txt'
    rc = main([str(doc), '--wordlist', str(missing_wl)])
    io = capsys.readouterr()
    assert rc == 2
    assert io.out == ''
    assert 'Virhe:' in io.err and str(missing_wl) in io.err
    assert 'Traceback' not in io.err

    bad_wl = tmp_path / 'bad_wl.txt'
    bad_wl.write_bytes(b'\xff\xfe\n')
    rc2 = main([str(doc), '--wordlist', str(bad_wl)])
    io2 = capsys.readouterr()
    assert rc2 == 2
    assert io2.out == ''
    assert 'Virhe:' in io2.err and str(bad_wl) in io2.err
    assert 'Traceback' not in io2.err

    cfg = tmp_path / 'cfg'
    cfg.mkdir()
    (cfg / 'wordlist.txt').write_bytes(b'\xff\xfe\n')
    monkeypatch.setenv('PUNAKYNA_CONFIG', str(cfg))
    rc3 = main([str(doc)])
    io3 = capsys.readouterr()
    assert rc3 == 2
    assert io3.out == ''
    assert 'Virhe:' in io3.err
    assert 'Traceback' not in io3.err


def test_empty_directory_returns_exit_2(tmp_path, capsys):
    empty = tmp_path / 'tyhja'
    empty.mkdir()

    rc = main([str(empty)])
    io = capsys.readouterr()
    assert rc == 2
    assert io.out == ''
    assert 'Virhe:' in io.err and str(empty) in io.err

    other_only = tmp_path / 'vain_pdf'
    other_only.mkdir()
    (other_only / 'data.json').write_text('{}', encoding='utf-8')
    rc2 = main([str(other_only)])
    io2 = capsys.readouterr()
    assert rc2 == 2
    assert io2.out == ''
    assert 'Virhe:' in io2.err and str(other_only) in io2.err

    valid = tmp_path / 'valid.txt'
    valid.write_text('Puhdas virke.\n', encoding='utf-8')
    rc3 = main([str(empty), str(valid)])
    io3 = capsys.readouterr()
    assert rc3 == 2
    assert io3.out == ''
    assert 'Virhe:' in io3.err and str(empty) in io3.err


def test_gh_escape_helpers():
    raw = 'a%b\rc\nd:e,f'
    assert _gh_prop_escape(raw) == 'a%25b%0Dc%0Ad%3Ae%2Cf'
    assert _gh_escape(raw) == 'a%25b%0Dc%0Ad:e,f'


@pytest.mark.skipif(sys.platform == 'win32', reason='newline/colon not valid in Windows filenames')
def test_github_format_escapes_filename_and_title_injection(monkeypatch, tmp_path, capsys):
    evil_name = 'ok\n::error::INJECTED\r,a:b%20.txt'
    evil = tmp_path / evil_name
    evil.write_text('Ostin 10kg omenaa.\n', encoding='utf-8')

    fake = [
        Suggestion(
            rule='R:1,2%3\r\n::error::FAKE',
            category='typography',
            start=6,
            end=10,
            message='Viesti % rivinvaihto\nrivi2: ja, pilkku',
            replacements=['10\xa0kg'],
            severity='warning',
        ),
    ]
    monkeypatch.setattr('punakyna.cli.check_text', lambda *a, **kw: fake)

    rc = main([str(evil), '--format', 'github'])
    io = capsys.readouterr()
    assert rc == 0
    lines = io.out.splitlines()
    assert len(lines) == 1, lines
    line = lines[0]
    expected_file = _gh_prop_escape(str(evil))
    expected_title = _gh_prop_escape(fake[0].rule)
    expected_msg = _gh_escape(fake[0].message)
    assert line == f'::warning file={expected_file},line=1,col=7,title={expected_title}::{expected_msg}'
    assert '%0A%3A%3Aerror%3A%3AINJECTED%0D%2Ca%3Ab%2520.txt' in line
    assert 'title=R%3A1%2C2%253%0D%0A::error::FAKE' not in line
    assert 'title=R%3A1%2C2%253%0D%0A%3A%3Aerror%3A%3AFAKE' in line
