"""Parity tests for VoikkoGC UCS-4 fast path vs Cstr fallback."""
import pytest

from punakyna.voikko_gc import VoikkoGC


def _gc_or_skip():
    try:
        return VoikkoGC()
    except Exception as e:
        pytest.skip('libvoikko ei ladattavissa: %s' % e)


def _key(errs):
    return [(e.code, e.start, e.length, e.suggestions, e.message) for e in errs]


def test_ucs4_matches_cstr_parity():
    gc = _gc_or_skip()
    if not gc._use_ucs4:
        pytest.skip('32-bit wchar_t UCS-4 path not active on this platform')

    samples = [
        '',
        ' ',
        '\n\n',
        'Suomen kieli on uralilainen kieli, jota puhutaan Suomessa.',
        'Suomen kieli  on uralilainen kieli, jossa on ja ja virhe.',
        'Tämä on testi 😀🎉  kahdella välillä ja ääkkösillä.\r\n\r\nToinen 🚀  lause.',
        '😀😀😀  ääää  öööö  åååå  🇫🇮  virhe.',
        'Tämä on lause.\n\n\xa0Toinen.\n\n\u2003Kolmas.',
        'Tämä on lause (sulku auki.\n\nSulku kiinni).',
        'Hän sanoi ”moi.\n\nMitä kuuluu?”.',
        'Katso esim.\n\nToinen lause.',
        'Lause.\x00Toinen  lause.',
    ]
    for text in samples:
        gc._use_ucs4 = False
        cstr_errs = _key(gc.check(text))
        gc._use_ucs4 = True
        ucs4_errs = _key(gc.check(text))
        assert ucs4_errs == cstr_errs, repr(text)


def test_ucs4_matches_cstr_multi_paragraph_doc():
    gc = _gc_or_skip()
    if not gc._use_ucs4:
        pytest.skip('32-bit wchar_t UCS-4 path not active on this platform')

    paras = [
        (
            f'Kappale {i} käsittelee  kielen rakennetta ja ja historiaa. '
            f'Tässä on ääkkösiä sekä merkki 😀 ja toinen lause , jossa on virhe.'
        )
        for i in range(1, 21)
    ]
    doc = '\n\n'.join(paras)

    gc._use_ucs4 = False
    cstr_errs = _key(gc.check(doc))
    gc._use_ucs4 = True
    ucs4_errs = _key(gc.check(doc))
    assert ucs4_errs == cstr_errs
    assert len(ucs4_errs) > 60
    # Verify codepoint offsets point to exact double-space spans
    double_spaces = [e for e in ucs4_errs if e[0] == 2 and doc[e[1]:e[1] + e[2]] == '  ']
    assert len(double_spaces) == 20
