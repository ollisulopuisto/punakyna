# -*- coding: utf-8 -*-
"""Regression tests for macOS packaging and CI workflow fixes."""
import ast
import importlib.util
import os
import re
import textwrap

import pytest

REPO = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))
MACOS_APP_WORKFLOW = os.path.join(REPO, '.github', 'workflows', 'macos-app.yml')
FULL_OXT_WORKFLOW = os.path.join(REPO, '.github', 'workflows', 'build-full-oxt.yml')
BUILD_APP = os.path.join(REPO, 'packaging', 'macos', 'build_app.py')
OXT_DIR = os.path.join(REPO, 'adapters', 'libreoffice', 'xproofreader')


def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _top_level_env_block(text):
    m = re.search(r'^env:\n((?:  .*\n|\n)+)', text, re.M)
    return m.group(1) if m else ''


def _step_block(text, name):
    pattern = rf'^      - name: {re.escape(name)}\n(.*?)(?=^      - |\Z)'
    m = re.search(pattern, text, re.M | re.S)
    assert m, f'Step {name!r} not found'
    return m.group(1)


def test_macos_app_workflow_uses_no_dmg_before_notarization():
    text = _read(MACOS_APP_WORKFLOW)
    m = re.search(r'python3 packaging/macos/build_app\.py[^\n]*', text)
    assert m, 'build_app.py invocation not found'
    cmd = m.group(0)
    assert '--no-dmg' in cmd, (
        f'Pre-notarization build_app.py invocation should pass --no-dmg, got: {cmd!r}'
    )


def test_macos_app_workflow_inline_snippet_clean():
    text = _read(MACOS_APP_WORKFLOW)
    m = re.search(r"python3 - <<'PY'\n(.*?)\n          PY", text, re.S)
    assert m, 'Inline Python snippet not found in macos-app.yml'
    snippet = textwrap.dedent(m.group(1))
    tree = ast.parse(snippet)

    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert 'glob' not in imported, 'Unused glob import should be removed'

    assert "with open('pyproject.toml', 'rb') as f:" in snippet, (
        'pyproject.toml should be opened via a context manager'
    )


def test_macos_app_workflow_corresponding_sources_complete():
    text = _read(MACOS_APP_WORKFLOW)
    step = _step_block(text, 'Package corresponding sources')
    for expected in ('build-recipe', 'SOURCES-README.md', 'licenses'):
        assert expected in step, f'{expected!r} missing from corresponding-sources step'
    assert '[ -d ' in step, 'Missing directories should be guarded cleanly'
    assert '[ -f ' in step, 'Missing files should be guarded cleanly'


def test_macos_app_workflow_sets_node24_env():
    env_block = _top_level_env_block(_read(MACOS_APP_WORKFLOW))
    assert 'FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true' in env_block


def test_build_full_oxt_workflow_checkout_v6_and_node24_env():
    text = _read(FULL_OXT_WORKFLOW)
    assert 'actions/checkout@v6' in text
    assert 'actions/checkout@v4' not in text
    env_block = _top_level_env_block(text)
    assert 'FORCE_JAVASCRIPT_ACTIONS_TO_NODE24: true' in env_block


@pytest.mark.parametrize('path', [MACOS_APP_WORKFLOW, FULL_OXT_WORKFLOW])
def test_workflow_yaml_syntax_valid(path):
    yaml = pytest.importorskip('yaml', reason='PyYAML not installed')
    data = yaml.safe_load(_read(path))
    assert isinstance(data, dict)
    assert 'jobs' in data


def test_stage_voikko_avoids_redundant_stage_dylibs_on_release(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location('build_app_testmod', BUILD_APP)
    build_app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_app)

    monkeypatch.syspath_prepend(OXT_DIR)
    import bundle_native as native
    import ci_collect_macos as collect

    staging_libs = tmp_path / 'staging_libs'
    staging_lic = tmp_path / 'staging_lic'
    voikko_prefix = tmp_path / 'voikko_prefix'
    (voikko_prefix / 'lib' / 'voikko' / '5').mkdir(parents=True)
    staging_lic.mkdir()
    (staging_lic / 'SOURCES.txt').write_text('ok', encoding='utf-8')

    calls = []

    def fake_stage_dylibs():
        calls.append('stage_dylibs')
        staging_libs.mkdir(parents=True, exist_ok=True)
        (staging_libs / 'libvoikko.1.dylib').write_bytes(b'dummy')
        return ['libvoikko.1.dylib']

    def fake_main():
        calls.append('main')
        staging_libs.mkdir(parents=True, exist_ok=True)
        (staging_libs / 'libvoikko.1.dylib').write_bytes(b'dummy')

    monkeypatch.setattr(collect, 'STAGING_LIBS', str(staging_libs))
    monkeypatch.setattr(collect, 'STAGING_LIC', str(staging_lic))
    monkeypatch.setattr(collect, 'stage_dylibs', fake_stage_dylibs)
    monkeypatch.setattr(collect, 'main', fake_main)
    monkeypatch.setattr(collect, 'brew_prefix', lambda pkg: str(voikko_prefix))
    monkeypatch.setattr(native, '_macos_fixups', lambda d: None)
    monkeypatch.setattr(native, '_macos_verify', lambda d: None)

    dest = tmp_path / 'voikko_out'
    libs = build_app.stage_voikko(str(dest), skip_sources=False)
    assert libs == ['libvoikko.1.dylib']
    assert calls == ['main'], f'Expected only collect.main() to run, got {calls}'
    assert (dest / 'lib' / 'libvoikko.1.dylib').is_file()
    assert (dest / 'dict' / '5').is_dir()
    assert (dest / 'licenses' / 'SOURCES.txt').is_file()
