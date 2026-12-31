# -*- coding: utf-8 -*-
"""Non-socket unit tests for upgraded LibreOffice XProofreader features."""
import importlib.util
import io
import json
import os
import sys
import types
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
XPDIR = REPO / 'adapters' / 'libreoffice' / 'xproofreader'


def _stub_uno(monkeypatch):
    uno = types.ModuleType('uno')
    uno.createUnoStruct = lambda name: types.SimpleNamespace()
    uno.getComponentContext = lambda: None
    unohelper = types.ModuleType('unohelper')

    class Base:
        pass

    class ImplementationHelper:
        def addImplementation(self, *a, **kw):
            pass

    unohelper.Base = Base
    unohelper.ImplementationHelper = ImplementationHelper

    class Locale:
        def __init__(self, lang='', country='', variant=''):
            self.Language = lang
            self.Country = country
            self.Variant = variant

    com = types.ModuleType('com')
    sun = types.ModuleType('com.sun')
    star = types.ModuleType('com.sun.star')
    ling = types.ModuleType('com.sun.star.linguistic2')
    ling.XProofreader = type('XProofreader', (), {})
    ling.XSupportedLocales = type('XSupportedLocales', (), {})
    lang = types.ModuleType('com.sun.star.lang')
    lang.XServiceInfo = type('XServiceInfo', (), {})
    lang.XServiceDisplayName = type('XServiceDisplayName', (), {})
    lang.Locale = Locale
    task = types.ModuleType('com.sun.star.task')
    task.XJob = type('XJob', (), {})
    text = types.ModuleType('com.sun.star.text')
    markup = types.ModuleType('com.sun.star.text.TextMarkupType')
    markup.PROOFREADING = 1

    for name, mod in [
        ('uno', uno),
        ('unohelper', unohelper),
        ('com', com),
        ('com.sun', sun),
        ('com.sun.star', star),
        ('com.sun.star.linguistic2', ling),
        ('com.sun.star.lang', lang),
        ('com.sun.star.task', task),
        ('com.sun.star.text', text),
        ('com.sun.star.text.TextMarkupType', markup),
    ]:
        monkeypatch.setitem(sys.modules, name, mod)


def _load_module(name, filename, monkeypatch):
    _stub_uno(monkeypatch)
    spec = importlib.util.spec_from_file_location(name, XPDIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_oxt_contains_required_modules(tmp_path):
    spec = importlib.util.spec_from_file_location('make_oxt_test', XPDIR / 'make_oxt.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    oxt = tmp_path / 'punakyna-test.oxt'
    mod.build(str(oxt))
    with zipfile.ZipFile(oxt) as z:
        assert z.testzip() is None
        names = set(z.namelist())
        required = {
            'punakyna_proofreader.py',
            'punakyna_style_settings.py',
            'Addons.xcu',
            'Linguistic.xcu',
            'META-INF/manifest.xml',
            'punakyna/__init__.py',
            'punakyna/pipeline.py',
            'punakyna/rules.py',
            'punakyna/style.py',
            'punakyna/style_settings.py',
            'punakyna/wordlist.py',
        }
        assert required <= names
        manifest = z.read('META-INF/manifest.xml')
        assert b'punakyna_proofreader.py' in manifest
        assert b'punakyna_style_settings.py' in manifest


def test_presets_and_officialese_helpers(monkeypatch):
    from punakyna.style import StyleProfile

    mod = _load_module('lo_style_settings_helpers', 'punakyna_style_settings.py', monkeypatch)
    assert mod.PRESETS == ('standard', 'writing', 'virkakieli', 'selkokieli')

    for name in mod.PRESETS:
        expected = StyleProfile.preset(name)
        built = mod.build_profile(name)
        assert built == expected
        assert mod.preset_for_profile(built) == name

    assert mod.build_profile('writing').max_sentence_words == 22
    assert mod.build_profile('virkakieli').officialese is True
    assert mod.build_profile('virkakieli').max_sentence_words == 15
    assert mod.build_profile('selkokieli').officialese is True
    assert mod.build_profile('selkokieli').max_sentence_words == 12
    assert mod.build_profile('standard').officialese is False

    custom = mod.build_profile('custom', officialese=True, max_sentence_words=18, detect_repetition=True)
    assert custom.officialese is True
    assert custom.max_sentence_words == 18
    assert custom.detect_repetition is True
    assert mod.preset_for_profile(custom) == 'custom'

    assert mod.build_profile('virkakieli', detect_repetition=True).detect_repetition is True

    with pytest.raises(ValueError):
        mod.build_profile('nonexistent')

    # Switching preset applies preset defaults (including detect_repetition) while keeping narrator/reader.
    switched = mod.resolve_dialog_profile(
        StyleProfile.preset('standard'),
        'selkokieli',
        prefer_active=False,
        narrator='me',
        reader='sina',
        max_sentence_words=0,
        officialese=False,
        detect_repetition=True,
    )
    assert switched == StyleProfile(
        prefer_active=True,
        narrator='me',
        reader='sina',
        max_sentence_words=12,
        officialese=True,
        detect_repetition=False,
    )

    # Keeping the same preset saves manual overrides including officialese and detect_repetition.
    tweaked = mod.resolve_dialog_profile(
        StyleProfile.preset('standard'),
        'standard',
        prefer_active=False,
        narrator='any',
        reader='any',
        max_sentence_words=20,
        officialese=True,
        detect_repetition=True,
    )
    assert tweaked == StyleProfile(
        prefer_active=False,
        narrator='any',
        reader='any',
        max_sentence_words=20,
        officialese=True,
        detect_repetition=True,
    )

    # Omitting detect_repetition preserves backwards compatibility for existing callers.
    legacy = mod.resolve_dialog_profile(
        StyleProfile.preset('standard'),
        'standard',
        prefer_active=False,
        narrator='any',
        reader='any',
        max_sentence_words=20,
        officialese=True,
    )
    assert legacy.detect_repetition is False


def test_style_settings_dialog_saves_preset_and_officialese(monkeypatch, tmp_path):
    from punakyna.style import StyleProfile
    from punakyna.style_settings import load_profile, save_profile

    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))
    save_profile(StyleProfile.preset('standard'))
    mod = _load_module('lo_style_settings_dialog', 'punakyna_style_settings.py', monkeypatch)

    def run_dialog(action, dialog_result=1):
        items = {}

        class Model:
            def createInstance(self, kind):
                return types.SimpleNamespace()

            def insertByName(self, name, item):
                items[name] = item

        class Dialog:
            def setModel(self, m):
                self.model = m

            def createPeer(self, toolkit, parent):
                pass

            def execute(self):
                action(items)
                return dialog_result

            def dispose(self):
                pass

        class ServiceManager:
            def createInstanceWithContext(self, name, ctx):
                if name.endswith('UnoControlDialogModel'):
                    return Model()
                if name.endswith('UnoControlDialog'):
                    return Dialog()
                return types.SimpleNamespace()

        ctx = types.SimpleNamespace(ServiceManager=ServiceManager())
        mod.StyleSettings(ctx).execute(())
        return items

    def _run_dialog_with_model(action, dialog_result=1):
        items = {}
        holder = {}

        class Model:
            def createInstance(self, kind):
                return types.SimpleNamespace()

            def insertByName(self, name, item):
                items[name] = item

        class Dialog:
            def setModel(self, m):
                self.model = m
                holder['model'] = m

            def createPeer(self, toolkit, parent):
                pass

            def execute(self):
                action(items)
                return dialog_result

            def dispose(self):
                pass

        class ServiceManager:
            def createInstanceWithContext(self, name, ctx):
                if name.endswith('UnoControlDialogModel'):
                    return Model()
                if name.endswith('UnoControlDialog'):
                    return Dialog()
                return types.SimpleNamespace()

        ctx = types.SimpleNamespace(ServiceManager=ServiceManager())
        mod.StyleSettings(ctx).execute(())
        return holder['model'], items

    # Select virkakieli preset and save without manually ticking checkboxes.
    model, items = _run_dialog_with_model(
        lambda w: setattr(w['preset'], 'SelectedItems', (mod.PRESET_VALUES.index('virkakieli'),))
    )
    assert items['officialese'].State == 0
    assert items['detect_repetition'].State == 0
    assert items['detect_repetition'].Label == 'Huomauta toistuvista virkkeiden aluista (3+ peräkkäin)'
    assert load_profile() == StyleProfile.preset('virkakieli')

    # Verify all dialog controls fit within bounds and do not overlap.
    names = list(items.keys())
    for n in names:
        w = items[n]
        assert w.PositionX >= 0 and w.PositionY >= 0
        assert w.PositionX + w.Width <= model.Width, f'{n} exceeds dialog width'
        assert w.PositionY + w.Height <= model.Height, f'{n} exceeds dialog height'
    for i, a_name in enumerate(names):
        a = items[a_name]
        for b_name in names[i + 1:]:
            b = items[b_name]
            overlap_x = a.PositionX < b.PositionX + b.Width and b.PositionX < a.PositionX + a.Width
            overlap_y = a.PositionY < b.PositionY + b.Height and b.PositionY < a.PositionY + a.Height
            assert not (overlap_x and overlap_y), f'{a_name} overlaps {b_name}'

    # Re-open: preset and officialese are preselected; toggle officialese off and detect_repetition on.
    def disable_officialese_and_enable_repetition(w):
        assert w['preset'].SelectedItems == (mod.PRESET_VALUES.index('virkakieli'),)
        assert w['officialese'].State == 1
        assert w['detect_repetition'].State == 0
        assert int(w['max_words'].Value) == 15
        w['officialese'].State = 0
        w['detect_repetition'].State = 1
        w['max_words'].Value = 25.0

    run_dialog(disable_officialese_and_enable_repetition)
    assert load_profile() == StyleProfile(
        prefer_active=True,
        narrator='any',
        reader='any',
        max_sentence_words=25,
        officialese=False,
        detect_repetition=True,
    )

    # Re-open: detect_repetition is preselected; switching preset applies preset defaults consistently.
    def switch_preset_resets_repetition(w):
        assert w['preset'].SelectedItems == (mod.PRESET_VALUES.index('custom'),)
        assert w['detect_repetition'].State == 1
        w['preset'].SelectedItems = (mod.PRESET_VALUES.index('selkokieli'),)

    run_dialog(switch_preset_resets_repetition)
    assert load_profile() == StyleProfile.preset('selkokieli')

    # Re-open on selkokieli: enable detect_repetition, save, then untick and save.
    def enable_repetition(w):
        assert w['preset'].SelectedItems == (mod.PRESET_VALUES.index('selkokieli'),)
        assert w['detect_repetition'].State == 0
        w['detect_repetition'].State = 1

    run_dialog(enable_repetition)
    assert load_profile().detect_repetition is True

    def disable_repetition(w):
        assert w['detect_repetition'].State == 1
        w['detect_repetition'].State = 0

    run_dialog(disable_repetition)
    assert load_profile() == StyleProfile.preset('selkokieli')

    # Cancel does not persist changes.
    before = load_profile()
    run_dialog(
        lambda w: (
            setattr(w['preset'], 'SelectedItems', (mod.PRESET_VALUES.index('standard'),)),
            setattr(w['detect_repetition'], 'State', 1),
        ),
        dialog_result=0,
    )
    assert load_profile() == before


def test_load_ignore_words_helper(monkeypatch, tmp_path):
    from punakyna.wordlist import add_user_word, wordlist_path

    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))
    mod = _load_module('lo_pr_wl', 'punakyna_proofreader.py', monkeypatch)

    assert mod._load_ignore_words() is None

    add_user_word('Punakynä')
    add_user_word('Kotus')
    assert mod._load_ignore_words() == ['Kotus', 'Punakynä']

    # Overlong and excess entries are capped to match api.py validation limits.
    lines = [f'sana{i:03d}' for i in range(520)] + ['a' * 101, '   ', '# comment']
    wordlist_path().write_text('\n'.join(lines), encoding='utf-8')
    words = mod._load_ignore_words()
    assert len(words) == 500
    assert all(0 < len(w) <= 100 for w in words)

    # Graceful fallback if wordlist loading raises.
    import punakyna.wordlist as wl
    monkeypatch.setattr(wl, 'load_user_words', lambda: (_ for _ in ()).throw(RuntimeError('boom')))
    assert mod._load_ignore_words() is None


def test_check_passthrough_and_legacy_400_fallback(monkeypatch):
    mod = _load_module('lo_pr_http', 'punakyna_proofreader.py', monkeypatch)
    sent_payloads = []
    responses = []

    class FakeResp:
        def __init__(self, body):
            self._body = body

        def read(self, n=None):
            return self._body if n is None else self._body[:n]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=10):
        sent_payloads.append(json.loads(req.data.decode('utf-8')))
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return FakeResp(json.dumps({'suggestions': item}).encode('utf-8'))

    monkeypatch.setattr(mod._OPENER, 'open', fake_urlopen)

    # Modern server receives ignore_words and style_profile.officialese.
    responses.append([{'rule': 'STYLE_OFFICIALESE'}])
    out = mod._check(
        'Suorita maksu.',
        't' * 40,
        style_profile={'prefer_active': False, 'narrator': 'any', 'reader': 'any',
                       'max_sentence_words': 0, 'officialese': True},
        ignore_words=['Punakynä'],
    )
    assert out == [{'rule': 'STYLE_OFFICIALESE'}]
    assert sent_payloads[-1]['ignore_words'] == ['Punakynä']
    assert sent_payloads[-1]['style_profile']['officialese'] is True

    # Without ignore_words, key is omitted.
    responses.append([])
    mod._check('Terve.', 't' * 40, style_profile=None)
    assert 'ignore_words' not in sent_payloads[-1]

    # Legacy server returning 400 triggers single retry without ignore_words / officialese.
    err400 = urllib.error.HTTPError('http://127.0.0.1:8377/check', 400, 'Bad Request', {}, io.BytesIO(b''))
    responses.extend([err400, [{'rule': 'SPELL'}]])
    out = mod._check(
        'Punakynä virhee.',
        't' * 40,
        style_profile={'prefer_active': True, 'narrator': 'any', 'reader': 'any',
                       'max_sentence_words': 15, 'officialese': True},
        ignore_words=['Punakynä'],
    )
    assert out == [{'rule': 'SPELL'}]
    assert 'ignore_words' in sent_payloads[-2]
    assert 'officialese' in sent_payloads[-2]['style_profile']
    assert 'ignore_words' not in sent_payloads[-1]
    assert 'officialese' not in sent_payloads[-1]['style_profile']
    assert sent_payloads[-1]['style_profile']['prefer_active'] is True

    # Non-400 errors are not retried.
    err401 = urllib.error.HTTPError('http://127.0.0.1:8377/check', 401, 'Unauthorized', {}, io.BytesIO(b''))
    responses.append(err401)
    with pytest.raises(urllib.error.HTTPError) as exc:
        mod._check('Terve.', 't' * 40, style_profile={'officialese': True}, ignore_words=['Kotus'])
    assert exc.value.code == 401


def test_proofreader_passes_wordlist_and_officialese_in_local_and_server_modes(monkeypatch, tmp_path):
    from punakyna.style import StyleProfile
    from punakyna.style_settings import save_profile
    from punakyna.wordlist import add_user_word

    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))
    save_profile(StyleProfile.preset('virkakieli'))
    mod = _load_module('lo_pr_modes', 'punakyna_proofreader.py', monkeypatch)
    inst = mod.PunakynaProofreader(None)
    loc = types.SimpleNamespace(Language='fi', Country='FI', Variant='')

    # Local mode: no wordlist -> ignore_words omitted, officialese included.
    local_calls = []
    monkeypatch.setattr(inst, '_resolve_mode', lambda: 'local')
    inst._check_text = lambda sentence, **kw: local_calls.append(kw) or []
    inst._suggestions_as_dicts = lambda vals: vals
    inst.doProofreading(1, 'Suorita maksu.', loc, 0, len('Suorita maksu.'), ())
    assert 'ignore_words' not in local_calls[-1]
    assert local_calls[-1]['style_profile'] == asdict(StyleProfile.preset('virkakieli'))

    # Local mode: with wordlist -> ignore_words forwarded.
    add_user_word('Punakynä')
    inst.doProofreading(1, 'Punakynä toimii.', loc, 0, len('Punakynä toimii.'), ())
    assert local_calls[-1]['ignore_words'] == ['Punakynä']
    assert local_calls[-1]['style_profile']['officialese'] is True

    # Server mode: forwards ignore_words and officialese.
    server_calls = []
    monkeypatch.setattr(inst, '_resolve_mode', lambda: 'server')
    inst._token = 't' * 40
    monkeypatch.setattr(
        mod,
        '_check',
        lambda sentence, token, profile=None, **kw: server_calls.append((sentence, profile, kw)) or [],
    )
    inst.doProofreading(1, 'Punakynä toimii.', loc, 0, len('Punakynä toimii.'), ())
    assert server_calls[-1][1]['officialese'] is True
    assert server_calls[-1][2]['ignore_words'] == ['Punakynä']
    # Confirm empty wordlist keeps 3-arg call compatibility.
    (tmp_path / 'wordlist.txt').unlink()
    monkeypatch.setattr(
        mod,
        '_check',
        lambda sentence, token, profile=None: server_calls.append((sentence, profile, {})) or [],
    )
    inst.doProofreading(1, 'Punakynä toimii.', loc, 0, len('Punakynä toimii.'), ())
    assert server_calls[-1][1]['officialese'] is True
    assert os.path.exists(tmp_path / 'style.json')
