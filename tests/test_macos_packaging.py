# -*- coding: utf-8 -*-
"""Regression tests for macOS release workflow and packaging collector."""
import os
import re
import shutil
import subprocess

import pytest

REPO = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))
WORKFLOW = os.path.join(REPO, '.github', 'workflows', 'macos-app.yml')
OXT_DIR = os.path.join(REPO, 'adapters', 'libreoffice', 'xproofreader')


def test_macos_app_workflow_valid_and_bash32_safe():
    with open(WORKFLOW, encoding='utf-8') as f:
        text = f.read()

    # In GitHub Actions, `runner` context is unavailable in `jobs.<id>.env`.
    job_env_match = re.search(
        r'^  app:\n(?:    (?!steps:).*\n)*?    env:\n((?:      .*\n)+)',
        text,
        re.M,
    )
    if job_env_match:
        assert 'runner.' not in job_env_match.group(1), (
            'runner context in jobs.<id>.env is rejected by GitHub Actions'
        )

    # macOS /bin/bash is Bash 3.2: "${ARR[@]}" on an empty array fails under set -u.
    assert '"${FLAGS[@]}"' not in text, (
        'unprotected "${FLAGS[@]}" crashes in macOS Bash 3.2 under set -u when empty'
    )

    actionlint = shutil.which('actionlint')
    if actionlint:
        res = subprocess.run([actionlint, WORKFLOW], capture_output=True, text=True)
        assert res.returncode == 0, res.stdout + res.stderr


def test_ci_collect_macos_main_returns_on_success_and_matches_icu_version(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(OXT_DIR)
    import ci_collect_macos as collect

    dict_root = tmp_path / 'voikko_prefix'
    (dict_root / 'lib' / 'voikko' / '5').mkdir(parents=True)
    lic_dir = tmp_path / 'licenses'
    lic_dir.mkdir()

    monkeypatch.setattr(collect, 'STAGING_LIC', str(lic_dir))
    monkeypatch.setattr(
        collect,
        'stage_dylibs',
        lambda: ['libvoikko.1.dylib', 'libhfstospell.11.dylib', 'libicuuc.78.dylib'],
    )
    monkeypatch.setattr(collect, 'brew_prefix', lambda pkg: str(dict_root))

    requested_extra = []

    def fake_fetch_sources(extra):
        requested_extra.extend(extra)
        return [('libvoikko', '4.3.3', 'GPL-2.0-or-later', 'https://example.invalid/v.tar.gz', '0' * 64)]

    monkeypatch.setattr(collect, 'fetch_sources_and_licenses', fake_fetch_sources)
    monkeypatch.setattr(
        collect,
        'fetch_voikko_fi_resource',
        lambda: ('voikko-fi', '2.6', 'GPL-2.0-or-later', 'https://example.invalid/d.tar.gz', '1' * 64),
    )

    class DummyResult:
        def __init__(self, returncode):
            self.returncode = returncode

    monkeypatch.setattr(collect.subprocess, 'run', lambda *a, **kw: DummyResult(0))

    # Must return normally (not raise SystemExit(0)) so build_app.py continues!
    collect.main()
    assert requested_extra == ['icu4c@78']

    # Non-zero exit from bundle_native.py must still propagate via SystemExit.
    monkeypatch.setattr(collect.subprocess, 'run', lambda *a, **kw: DummyResult(2))
    with pytest.raises(SystemExit) as exc:
        collect.main()
    assert exc.value.code == 2
