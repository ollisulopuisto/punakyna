"""Uudet muokkaustyökalut: tilastot, turvallinen korjaus/diff, oma sanalista,
virka-/selkokieliprofiilit sekä TYPO_ELLIPSIS_DOTS ja TYPO_COLON_SPACE."""
from punakyna.cli import main
from punakyna.pipeline import apply_fixes, check_text, unified_diff_fixes
from punakyna.stats import format_stats, text_stats
from punakyna.style import StyleProfile


def test_ellipsis_dots_and_colon_space():
    for text in ('Tämä on kesken....', 'Ja sitten.....'):
        res = [s for s in check_text(text, use_spelling=False, use_gc=False)
               if s.rule == 'TYPO_ELLIPSIS_DOTS']
        assert len(res) == 1 and res[0].replacements == ['…'], text
    for clean in ('Tämä on kesken...', 'Tämä on kesken…', 'Tämä on lopussa.', 'Nimi: ........'):
        assert not [s for s in check_text(clean, use_spelling=False, use_gc=False)
                    if s.rule == 'TYPO_ELLIPSIS_DOTS'], clean

    for text, fix in (
        ('esimerkki:tämä toimii.', 'esimerkki: tämä'),
        ('huomio:lisätiedot alla.', 'huomio: lisätiedot'),
    ):
        res = [s for s in check_text(text, use_spelling=False, use_gc=False)
               if s.rule == 'TYPO_COLON_SPACE']
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'esimerkki: tämä toimii.',
        'Kokous klo 9:15.',
        'https://example.com/a:b',
        'EU:n päätös ja TV:ssä näkyy.',
        'Suhde 5:3.',
        'foo::bar',
        'Suoraan ctypes:llä ja libvoikko:ssa.',
    ):
        assert not [s for s in check_text(clean, use_spelling=False, use_gc=False)
                    if s.rule == 'TYPO_COLON_SPACE'], clean


def test_apply_fixes_and_diff_safe_and_non_overlapping():
    text = '😀 Hän osti 10kg perunoita  ja  tuli yhtaikaa kotiin.'
    suggs = check_text(text, use_spelling=False)
    fixed, applied, skipped = apply_fixes(text, suggs)
    assert applied >= 2
    assert '10\xa0kg' in fixed
    assert 'yhtä aikaa' in fixed
    assert fixed.startswith('😀 ')
    # Original ambiguous multi-option suggestions are skipped by default
    ambig = 'En jaksa enään.'
    ambig_suggs = check_text(ambig, use_gc=False)
    ambig_fixed, ambig_applied, ambig_skipped = apply_fixes(ambig, ambig_suggs)
    assert ambig_fixed == ambig and ambig_applied == 0 and ambig_skipped == 1
    diff = unified_diff_fixes(text, suggs, filename='test.txt')
    assert '--- a/test.txt' in diff and '+++ b/test.txt' in diff
    assert unified_diff_fixes('Puhdas lause.', check_text('Puhdas lause.')) == ''


def test_ignore_words_rules_and_min_severity():
    text = 'Käytämme Xyzzytuote ja ostamme 10kg perunoita.'
    base = check_text(text, use_gc=False)
    assert any(s.rule == 'SPELL_UNKNOWN' for s in base)
    assert any(s.rule == 'TYPO_UNIT_SPACE' for s in base)

    no_word = check_text(text, use_gc=False, ignore_words={'xyzzytuote'})
    assert not any(s.rule == 'SPELL_UNKNOWN' for s in no_word)
    assert any(s.rule == 'TYPO_UNIT_SPACE' for s in no_word)

    no_rule = check_text(text, use_gc=False, ignore_rules={'TYPO_UNIT_SPACE'})
    assert not any(s.rule == 'TYPO_UNIT_SPACE' for s in no_rule)

    errors_only = check_text(text, use_gc=False, min_severity='error')
    assert all(s.severity == 'error' for s in errors_only)


def test_officialese_and_style_presets():
    assert StyleProfile.preset('writing').max_sentence_words == 22
    assert StyleProfile.preset('selkokieli').max_sentence_words == 12
    assert StyleProfile.preset('selkokieli').officialese is True
    assert StyleProfile.preset('virkakieli').officialese is True
    assert StyleProfile.preset('standard').officialese is False

    text = 'Virasto suorittaa tarkastuksen projektin puitteissa.'
    # Standard profile stays completely silent
    assert not [s for s in check_text(text, use_spelling=False, use_gc=False)
                if s.rule == 'STYLE_OFFICIALESE']
    # Virkakieli/selkokieli flags nominalization and "puitteissa"
    res = [s for s in check_text(text, use_spelling=False, use_gc=False,
                                 style_profile=StyleProfile.preset('virkakieli'))
           if s.rule == 'STYLE_OFFICIALESE']
    assert len(res) == 2
    assert any('tarkastaa' in s.message for s in res)
    assert any('puitteissa' in s.message for s in res)


def test_stats_and_cli_flags(tmp_path, capsys):
    sample = tmp_path / 'teksti.txt'
    sample.write_text('Hän osti 10kg omenaa. Toinen virke on selkeä ja lyhyt.', encoding='utf-8')
    wl = tmp_path / 'sanasto.txt'
    wl.write_text('# oma sanalista\nxyzzytuote\n', encoding='utf-8')

    st = text_stats(sample.read_text(encoding='utf-8'), check_text(sample.read_text(encoding='utf-8')))
    assert st['words'] == 10 and st['sentences'] == 2 and st['paragraphs'] == 1
    assert 'Sanat: 10' in format_stats(st)

    assert main([str(sample), '--diff']) == 0
    assert '-Hän osti 10kg omenaa.' in capsys.readouterr().out

    assert main([str(sample), '--apply']) == 0
    assert '10\xa0kg' in capsys.readouterr().out

    assert main([str(sample), '--stats']) == 0
    assert 'Sanat: 10' in capsys.readouterr().out

    assert main([str(sample), '--stats', '--json']) == 0
    assert '"counts_by_severity"' in capsys.readouterr().out

    sample2 = tmp_path / 'jargon.txt'
    sample2.write_text('Hän käytti xyzzytuote ohjelmaa.', encoding='utf-8')
    assert main([str(sample2), '--wordlist', str(wl), '--min-severity', 'error']) == 0
    assert 'Ei havaittuja virheitä.' in capsys.readouterr().out


def test_user_wordlist_persistence_and_rules_cli(monkeypatch, tmp_path, capsys):
    import json
    import pytest
    from punakyna.wordlist import add_user_word, load_user_words, remove_user_word

    monkeypatch.setenv('PUNAKYNA_CONFIG', str(tmp_path))
    assert load_user_words() == set()
    assert add_user_word('PunakynäPro') is True
    assert add_user_word('punakynäpro') is False  # case-insensitive dedupe
    assert load_user_words() == {'PunakynäPro'}
    with pytest.raises(ValueError):
        add_user_word('bad\nword')
    assert main(['--list-words']) == 0
    assert 'PunakynäPro' in capsys.readouterr().out

    doc = tmp_path / 'brand.txt'
    doc.write_text('Käytämme PunakynäPro ohjelmaa.', encoding='utf-8')
    assert main([str(doc), '--json']) == 0
    assert not any(s['rule'] in ('SPELL', 'SPELL_UNKNOWN') for s in json.loads(capsys.readouterr().out))
    assert main([str(doc), '--no-user-wordlist', '--json']) == 0
    assert any(s['rule'] == 'SPELL_UNKNOWN' for s in json.loads(capsys.readouterr().out))

    assert main(['--remove-word', 'punakynäpro']) == 0
    assert 'poistettu' in capsys.readouterr().out
    assert remove_user_word('puuttuva') is False

    assert main(['--rules', '--json']) == 0
    rules_data = json.loads(capsys.readouterr().out)
    assert len(rules_data) >= 72
    assert any(r['id'] == 'STYLE_OFFICIALESE' for r in rules_data)

    assert main(['--add-word', 'KotusTesti']) == 0
    assert 'lisätty' in capsys.readouterr().out


def test_officialese_light_verbs_and_api_validation():
    text = 'Lautakunta teki päätöksen ja antoi suosituksen asennuksen suorittamisesta.'
    res = [s for s in check_text(text, use_spelling=False, use_gc=False,
                                 style_profile=StyleProfile.preset('virkakieli'))
           if s.rule == 'STYLE_OFFICIALESE']
    msgs = ' '.join(s.message for s in res)
    assert 'päättää' in msgs and 'suositella' in msgs

    # Also test client rejects non-loopback host cleanly
    import pytest
    from punakyna import client
    with pytest.raises(ValueError):
        client.rules(host='example.com')
    with pytest.raises(ValueError):
        client.check('moi', host='example.com')
