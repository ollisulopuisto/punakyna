# -*- coding: utf-8 -*-
"""Optional style advice settings. Explicit profile, no document rewrites."""
import os
import unohelper
from com.sun.star.task import XJob
from com.sun.star.lang import XServiceInfo

import sys
if '__file__' in globals():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NAME = 'org.punakyna.comp.StyleSettings'

PRESETS = ('standard', 'writing', 'virkakieli', 'selkokieli')
PRESET_VALUES = PRESETS + ('custom',)
PRESET_LABELS = (
    'Oletus (standard)',
    'Kirjoittaminen (writing)',
    'Virkakieli (virkakieli)',
    'Selkokieli (selkokieli)',
    'Mukautettu',
)
NARRATORS = ('any', 'mina', 'me')
READERS = ('any', 'sina', 'te')


from punakyna.style_settings import load_profile, save_profile


def preset_for_profile(profile):
    """Return matching preset name, or 'custom' if customized."""
    from punakyna.style import StyleProfile
    for name in PRESETS:
        if profile == StyleProfile.preset(name):
            return name
    return 'custom'


def build_profile(preset='custom', *, prefer_active=None, narrator=None,
                  reader=None, max_sentence_words=None, officialese=None,
                  detect_repetition=None, base=None):
    """Build a validated StyleProfile from a preset and/or explicit overrides."""
    from punakyna.style import StyleProfile
    if preset in PRESETS:
        current = StyleProfile.preset(preset)
    elif preset in (None, 'custom'):
        current = StyleProfile.from_value(base) if base is not None else StyleProfile()
    else:
        raise ValueError(f'unknown style preset: {preset!r}')
    profile = StyleProfile(
        prefer_active=current.prefer_active if prefer_active is None else bool(prefer_active),
        narrator=current.narrator if narrator is None else narrator,
        reader=current.reader if reader is None else reader,
        max_sentence_words=current.max_sentence_words if max_sentence_words is None else int(max_sentence_words),
        officialese=current.officialese if officialese is None else bool(officialese),
        detect_repetition=(current.detect_repetition if detect_repetition is None
                           else bool(detect_repetition)),
    )
    profile.validate()
    return profile


def resolve_dialog_profile(initial_profile, selected_preset, *, prefer_active,
                           narrator, reader, max_sentence_words, officialese,
                           detect_repetition=None):
    """Resolve dialog submission: switching preset applies preset defaults."""
    if selected_preset in PRESETS and selected_preset != preset_for_profile(initial_profile):
        return build_profile(selected_preset, narrator=narrator, reader=reader)
    return build_profile(
        'custom',
        prefer_active=prefer_active,
        narrator=narrator,
        reader=reader,
        max_sentence_words=max_sentence_words,
        officialese=officialese,
        detect_repetition=detect_repetition,
    )


class StyleSettings(unohelper.Base, XJob, XServiceInfo):
    def __init__(self, ctx):
        self.ctx = ctx

    def getImplementationName(self):
        return NAME

    def getSupportedServiceNames(self):
        return (NAME,)

    def supportsService(self, service):
        return service == NAME

    def execute(self, args):
        sm = self.ctx.ServiceManager
        profile = load_profile()
        initial_preset = preset_for_profile(profile)
        model = sm.createInstanceWithContext('com.sun.star.awt.UnoControlDialogModel', self.ctx)
        model.Width = 275
        model.Height = 275
        model.Title = 'Punakynä: tyylivinkit'
        def add(kind, name, x, y, w, h, **props):
            item = model.createInstance('com.sun.star.awt.UnoControl' + kind + 'Model')
            item.PositionX, item.PositionY, item.Width, item.Height = x, y, w, h
            for key, value in props.items():
                setattr(item, key, value)
            model.insertByName(name, item)
            return item
        add('FixedText', 'scope', 8, 6, 258, 25,
            Label='Valinnaisia vinkkejä, ei virheitä. Koskee kaikkia suomenkielisiä asiakirjoja. Ei muuta tekstiä.', MultiLine=True)
        add('FixedText', 'preset_label', 8, 34, 255, 12,
            Label='Profiilipikavalinta (valinta asettaa profiilin oletukset tallennettaessa)')
        preset_box = add('ListBox', 'preset', 8, 47, 255, 14,
                         StringItemList=PRESET_LABELS, Dropdown=True,
                         SelectedItems=(PRESET_VALUES.index(initial_preset),))
        active = add('CheckBox', 'active', 8, 68, 258, 14,
                     Label='Ehdota tekijän ilmaisemista (suosi aktiivia)', State=int(profile.prefer_active))
        officialese = add('CheckBox', 'officialese', 8, 85, 258, 14,
                          Label='Vältä virkakieltä / paperi-ilmauksia (suorittaa + teonnimi jne.)',
                          State=int(profile.officialese))
        detect_repetition = add('CheckBox', 'detect_repetition', 8, 102, 258, 14,
                                Label='Huomauta toistuvista virkkeiden aluista (3+ peräkkäin)',
                                State=int(profile.detect_repetition))
        add('FixedText', 'max_words_label', 8, 122, 185, 12,
            Label='Virkkeen enimmäispituus (sanaa, 0 = pois):')
        max_words = add('NumericField', 'max_words', 198, 120, 65, 14,
                        DecimalAccuracy=0, ValueMin=0, ValueMax=200,
                        Value=float(profile.max_sentence_words), Spin=True)
        add('FixedText', 'narrator_label', 8, 142, 255, 12, Label='Kertoja: minä- ja me-muodon johdonmukaisuus')
        narrator = add('ListBox', 'narrator', 8, 155, 255, 14,
                       StringItemList=('Ei valintaa', 'minä', 'me'), Dropdown=True,
                       SelectedItems=(NARRATORS.index(profile.narrator),))
        add('FixedText', 'reader_label', 8, 176, 255, 12, Label='Lukijan puhuttelu: sinä- ja te-muodon johdonmukaisuus')
        reader = add('ListBox', 'reader', 8, 189, 255, 14,
                     StringItemList=('Ei valintaa', 'sinä', 'te (monikko tai teitittely)'), Dropdown=True,
                     SelectedItems=(READERS.index(profile.reader),))
        add('FixedText', 'limits', 8, 210, 258, 22,
            Label='Monitulkintaiset muodot ja lainaukset ohitetaan. Näkökulman vaihto voi olla tarkoituksellinen.', MultiLine=True)
        add('FixedText', 'refresh', 8, 235, 258, 19,
            Label='Asetus tulee voimaan seuraavissa tarkistuksissa. Tarkista aiempi teksti avaamalla asiakirja uudelleen.', MultiLine=True)
        add('Button', 'cancel', 143, 256, 58, 15, Label='Peruuta', PushButtonType=2)
        add('Button', 'save', 207, 256, 58, 15, Label='Tallenna', PushButtonType=1, DefaultButton=True)
        dialog = sm.createInstanceWithContext('com.sun.star.awt.UnoControlDialog', self.ctx)
        dialog.setModel(model)
        toolkit = sm.createInstanceWithContext('com.sun.star.awt.Toolkit', self.ctx)
        dialog.createPeer(toolkit, None)
        try:
            if dialog.execute() == 1:
                selected_preset = PRESET_VALUES[preset_box.SelectedItems[0]]
                selected = resolve_dialog_profile(
                    profile,
                    selected_preset,
                    prefer_active=bool(active.State),
                    narrator=NARRATORS[narrator.SelectedItems[0]],
                    reader=READERS[reader.SelectedItems[0]],
                    max_sentence_words=int(round(max_words.Value)),
                    officialese=bool(officialese.State),
                    detect_repetition=bool(detect_repetition.State),
                )
                save_profile(selected)
        finally:
            dialog.dispose()
        return None


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(StyleSettings, NAME, (NAME,))
