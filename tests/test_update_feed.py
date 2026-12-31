import importlib.util
import os
import xml.etree.ElementTree as ET

D = os.path.join(os.path.dirname(__file__), '..', 'adapters', 'libreoffice', 'xproofreader')
spec = importlib.util.spec_from_file_location('make_update_xml', os.path.join(D, 'make_update_xml.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

XLINK = '{http://www.w3.org/1999/xlink}href'
UPD = '{http://openoffice.org/extensions/update/2006}'
DESC = '{http://openoffice.org/extensions/description/2006}'


def test_description_points_to_fixed_feed_release():
    root = ET.parse(os.path.join(D, 'description.xml')).getroot()
    src = root.find(DESC + 'update-information/' + DESC + 'src')
    assert src.get(XLINK) == ('https://github.com/ollisulopuisto/punakyna/releases/download/update-feed/'
                              'punakyna.update.xml')


def test_update_xml_matches_description_version_and_tag():
    ident, version = mod.read_description()
    root = ET.fromstring(mod.build('v9.9.9'))
    assert root.find(UPD + 'identifier').get('value') == ident
    assert root.find(UPD + 'version').get('value') == version
    href = root.find(UPD + 'update-download/' + UPD + 'src').get(XLINK)
    assert href == ('https://github.com/ollisulopuisto/punakyna/releases/download/v9.9.9/'
                    'punakyna-full-macos.oxt')


def test_feed_workflow_uses_fixed_release_and_skips_drafts():
    wf = open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows',
                           'update-feed.yml'), encoding='utf-8').read()
    assert 'update-feed' in wf and 'github.event.release.draft' in wf
    assert 'prerelease' not in wf.split('if:')[1].split('\n')[0]
    assert 'runs-on: ubuntu-latest' in wf


def test_host_smoke_checks_the_update_path_behind_a_redirect(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(D)
    import urllib.request
    import zipfile
    host_spec = importlib.util.spec_from_file_location('test_macos_host_mod', os.path.join(D, 'test_macos_host.py'))
    host = importlib.util.module_from_spec(host_spec)
    host_spec.loader.exec_module(host)
    oxt = tmp_path / 'new.oxt'
    with zipfile.ZipFile(oxt, 'w') as z:
        z.write(os.path.join(D, 'description.xml'), 'description.xml')
        z.writestr('muu.txt', 'x')
    with host.feed_server(oxt) as url:
        old = host.outdated_copy(oxt, tmp_path / 'old.oxt', url)
        with zipfile.ZipFile(old) as z:
            text = z.read('description.xml').decode()
            assert z.read('muu.txt') == b'x'
        assert '<version value="0.0.1"/>' in text and url in text and 'github.com' not in text
        with urllib.request.urlopen(url) as r:
            assert r.url != url, 'GitHub ohjaa lataukset: testin pitää tehdä samoin'
            assert r.read().decode() == mod.build('host-smoke')
    wf = open(os.path.join(D, '..', '..', '..', '.github', 'workflows', 'build-full-oxt.yml'), encoding='utf-8').read()
    assert 'test_macos_host.py' in wf
