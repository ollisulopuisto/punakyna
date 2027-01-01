"""Julkaisun automaatio: versiot, muutosloki ja työnkulut."""
import importlib.util
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / '.github' / 'workflows'


def _load():
    spec = importlib.util.spec_from_file_location('release', ROOT / 'scripts' / 'release.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def tree(tmp_path):
    release = _load()
    for rel in (*release.VERSION_FILES, 'CHANGELOG.md'):
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, dst)
    return tmp_path


def test_repo_versions_and_changelog_agree():
    release = _load()
    version = release.check(ROOT)
    assert release.notes(ROOT, version).strip()


def test_changelog_has_unique_versions_and_one_unreleased_at_most():
    heads = re.findall(r'^## (.+)$', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M)
    versions = [h.split()[0] for h in heads]
    assert len(versions) == len(set(versions)), versions
    assert all(re.fullmatch(r'\d+\.\d+\.\d+ \(\d{4}-\d{2}-\d{2}\)( .+)?', h) for h in heads if h != 'Unreleased')
    numbers = [tuple(map(int, v.split('.'))) for v in versions if v != 'Unreleased']
    assert numbers == sorted(numbers, reverse=True)
    assert 'Unreleased' not in versions[1:]


def test_check_reports_the_file_that_differs(tree):
    release = _load()
    path = tree / 'adapters/libreoffice/xproofreader/description.xml'
    path.write_text(re.sub(r'<version value="[^"]+"', '<version value="0.0.1"', path.read_text()))
    with pytest.raises(SystemExit, match='description.xml'):
        release.check(tree)


def test_prepare_updates_every_file_and_the_changelog(tree):
    release = _load()
    # Pin version files to 1.0.0 so the test does not depend on the repo's
    # actual calver version.
    for rel in release.VERSION_FILES:
        path = tree / rel
        text, m = release._match(str(tree), rel)
        path.write_text(text[: m.start(1)] + '1.0.0' + text[m.end(1):], encoding='utf-8')
    log = tree / 'CHANGELOG.md'
    log.write_text(log.read_text().replace('# Changelog\n', '# Changelog\n\n## Unreleased\n\n- Uusi asia.\n', 1))
    release.prepare(tree, '2.0.0', '2027-01-02')
    assert release.check(tree) == '2.0.0'
    assert '## 2.0.0 (2027-01-02)' in log.read_text()
    assert release.notes(tree, '2.0.0').strip() == '- Uusi asia.'


def test_prepare_refuses_empty_changelog_and_old_version(tree):
    release = _load()
    # Pin version files to 1.0.0 so the test does not depend on the repo's
    # actual calver version.
    for rel in release.VERSION_FILES:
        path = tree / rel
        text, m = release._match(str(tree), rel)
        path.write_text(text[: m.start(1)] + '1.0.0' + text[m.end(1):], encoding='utf-8')
    # No Unreleased section.
    (tree / 'CHANGELOG.md').write_text(
        '# Changelog\n\n## 0.1.33 (2026-12-31)\n\n- Jotain.\n', encoding='utf-8')
    with pytest.raises(SystemExit, match='Unreleased'):
        release.prepare(tree, '2.0.0', '2027-01-02')
    with pytest.raises(SystemExit, match='suurempi'):
        release.prepare(tree, '0.0.1', '2027-01-02')


def test_notes_fail_for_unknown_version():
    with pytest.raises(SystemExit):
        _load().notes(ROOT, '99.0.0')


def _wf(name):
    return (WF / name).read_text(encoding='utf-8')


def test_release_runs_on_version_change_and_never_on_tags():
    text = _wf('release.yml')
    assert "paths: ['pyproject.toml']" in text and 'branches: [main]' in text
    # Julkaisu luo tagin: tagiin reagoiva työnkulku rakentaisi kaiken uudelleen.
    for name in ('release.yml', 'macos-app.yml', 'build-full-oxt.yml'):
        assert not re.search(r'(?m)^\s+tags:', _wf(name)), name


def test_release_publishes_only_after_tests_and_both_builds():
    publish = _wf('release.yml').split('\n  publish:\n')[1]
    assert 'needs: [plan, tests, app, oxt]' in publish
    for asset in ('punakyna-full-macos.oxt', '-macos-arm64.dmg', 'SHA256.txt'):
        assert asset in publish


def test_release_updates_the_libreoffice_feed_itself():
    # GITHUB_TOKENilla julkaistu julkaisu ei käynnistä release-tapahtumaa.
    text = _wf('release.yml')
    assert 'uses: ./.github/workflows/update-feed.yml' in text
    assert text.index('--draft=false') < text.index('update-feed.yml')
    assert 'workflow_call' in _wf('update-feed.yml')


def test_asset_names_do_not_collide_case_insensitively():
    oxt, app = _wf('build-full-oxt.yml'), _wf('macos-app.yml')
    assert 'punakyna-oxt-corresponding-sources.tar.gz' in oxt
    assert 'SHA256-oxt.txt' in oxt and 'SHA256-oxt.txt' not in app


def test_reusable_ci_does_not_cancel_the_push_run():
    assert 'workflow_call' in _wf('ci.yml')
    assert 'group: ${{ github.workflow }}-${{ github.ref }}' in _wf('ci.yml')


def test_pinned_libreoffice_comes_from_the_permanent_archive():
    assert 'downloadarchive.documentfoundation.org' in _wf('build-full-oxt.yml')
    assert '/libreoffice/stable/' not in _wf('build-full-oxt.yml')
