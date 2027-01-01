"""Out of the box: laajennus toimii asennuksen jälkeen ilman palvelinta,
tunnusta, terminaalia tai ympäristömuuttujia (macOS).
"""
from test_lo_features import _load_module

XPDIR = 'adapters/libreoffice/xproofreader'


def _read(rel):
    with open(f'{XPDIR}/{rel}', encoding='utf-8') as f:
        return f.read()


def _load_proofreader(monkeypatch):
    return _load_module('punakyna_proofreader_oob', 'punakyna_proofreader.py',
                        monkeypatch)


def test_extension_manager_description_needs_no_server_or_token():
    """Laajennusten hallinnassa näkyvä teksti ei saa käskettää palvelinta."""
    text = _read('package-description.txt')
    low = text.lower()
    for banned in ('palvelin', 'server', 'token', 'tunnus', '127.0.0.1',
                  'enroll', 'rekisteröi'):
        assert banned not in low, f'kuvaus ohjaa käyttäjän: {banned!r}'
    assert 'oikoluku' in low or 'proofread' in low


def test_description_mentions_local_engine_and_updates():
    text = _read('package-description.txt')
    low = text.lower()
    assert 'paikallis' in low or 'local' in low


def test_setup_error_advises_reinstall_when_bundled(monkeypatch):
    """Paketoidulla laajennuksella rikkoutunut moottori → asenna OXT uudelleen.

    Ei brew- tai Voikko-ohjeita: käyttäjällä on jo kaikki paketissa.
    """
    mod = _load_proofreader(monkeypatch)
    msg = mod._msg_no_engine(ValueError('boom'), None, bundled=True)
    low = msg.lower()
    assert 'releases' in low or 'oxt' in low
    for banned in ('brew', 'voikko-lisäosa', 'homebrew'):
        assert banned not in low, f'paketoitu käyttäjä ohjattiin: {banned!r}'


def test_setup_error_keeps_component_advice_without_bundle(monkeypatch):
    """Kehitysasennus (ilman pakettia) säilyttää vanhat asennusohjeet."""
    mod = _load_proofreader(monkeypatch)
    msg = mod._msg_no_engine(ValueError('boom'), None, bundled=False)
    assert 'brew' in msg or 'Voikko' in msg


def test_resolve_mode_reports_bundledness(monkeypatch):
    """_resolve_mode välittää paketoituuden _msg_no_engine:lle."""
    src = _read('punakyna_proofreader.py')
    assert '_msg_no_engine(' in src
    # auto-polun failure:ssa viesti rakennetaan bundled-tiedolla
    import re
    m = re.search(r'_msg_no_engine\(([^)]*)\)', src)
    assert m, 'viesti rakennetaan ilman parametreja'
    args = m.group(1)
    assert 'bundled' in args or re.search(r'_msg_no_engine\(\s*local_err', src), args


def test_host_test_runs_auto_mode_without_env_vars():
    """CI:n oikea LibreOffice -testi todistaa auto-tilan (ei pakotettua tilaa)."""
    src = _read('test_macos_host.py')
    assert "PUNAKYNA_LO_MODE='local'" not in src and (
        "PUNAKYNA_LO_MODE': 'local'" not in src), (
        'host-testin pitää ajaa auto-tilassa: out of the box ei ympäristömuuttujia'
    )


def test_readme_install_section_is_two_steps():
    """Asennusohje: lataa, asenna, kirjoita suomeksi - ei palvelimen pysäytystä."""
    text = _read('README.md')
    start = text.index('## Install and update')
    end = text.index('\n## ', start)
    install = text[start:end]
    low = install.lower()
    for banned in ('ctrl+c', 'stop the old', 'restart the mac',
                   'remove the old', 'remove the old punakynä'):
        assert banned not in low, f'asennusohjeessa turha vaihe: {banned!r}'
    assert 'suomeksi' in low or 'finnish' in low
    assert 'f7' in low
    # siivous on siirretty omaan osioonsa päivitystä varten
    assert '## Upgrading from the old server-based extension' in text
