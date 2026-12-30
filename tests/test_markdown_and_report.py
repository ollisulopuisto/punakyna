"""Markdown-maskaus, HTML-raportti, spaced en-dash ja uudet sanaparit."""
from punakyna.cli import main
from punakyna.markdown_mask import mask_markdown
from punakyna.pipeline import check_text
from punakyna.report import render_html_report


def test_markdown_mask_preserves_offsets_and_skips_code():
    md = (
        '---\n'
        'title: 10kg\n'
        '---\n'
        'Tämä on [hyvä linkki](https://example.com/10kg) ja koodia `20kg`.\n'
        '<!-- kommentti 30kg -->\n'
        '```python\n'
        'x = "40kg"\n'
        '```\n'
        'Proosassa on 50kg painoa.\n'
    )
    masked = mask_markdown(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    suggs = [s for s in check_text(masked, use_spelling=False, use_gc=False)
             if s.rule == 'TYPO_UNIT_SPACE']
    assert len(suggs) == 1
    assert md[suggs[0].start:suggs[0].end] == '50kg'


def test_html_report_escapes_xss_and_highlights():
    text = 'Hän osti 10kg <script>alert(1)</script>.'
    suggs = check_text(text, use_spelling=False, use_gc=False)
    html_out = render_html_report(text, suggs, title='<b>Testi</b>')
    assert '<script>' not in html_out
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html_out
    assert '&lt;b&gt;Testi&lt;/b&gt;' in html_out
    assert 'class="sev-warning"' in html_out
    assert 'TYPO_UNIT_SPACE' in html_out
    assert 'Lähde' in html_out
    # Empty state
    clean_html = render_html_report('Puhdas virke.', [])
    assert 'Ei havaittuja virheitä.' in clean_html


def test_cli_markdown_and_html(tmp_path, capsys):
    doc = tmp_path / 'artikkeli.md'
    doc.write_text('`10kg` koodissa, mutta 20kg tekstissä.\n', encoding='utf-8')
    assert main([str(doc), '--json']) == 0
    out = capsys.readouterr().out
    assert '20\\u00a0kg' in out or '20\xa0kg' in out
    assert '10\\u00a0kg' not in out and '10\xa0kg' not in out

    assert main([str(doc), '--html']) == 0
    html_out = capsys.readouterr().out
    assert '<!doctype html>' in html_out
    assert '20kg' in html_out

    assert main([str(doc), '--no-markdown', '--json']) == 0
    raw_out = capsys.readouterr().out
    assert '10\xa0kg' in raw_out or '10\\u00a0kg' in raw_out


def test_range_en_dash_spaces_and_new_sanapari():
    for text, fix in (
        ('Vuosina 1995 – 2003 tapahtui paljon.', '1995–2003'),
        ('Liike on auki kello 9 – 12.', '9–12'),
        ('Katso sivut 10 – 15.', '10–15'),
    ):
        res = [s for s in check_text(text, use_spelling=False, use_gc=False)
               if s.rule == 'TYPO_RANGE_HYPHEN']
        assert len(res) == 1 and res[0].replacements == [fix], text
    for clean in (
        'Vuosina 1995–2003 tapahtui paljon.',
        'Loma on ma 10.4. – pe 21.4.',
    ):
        assert not [s for s in check_text(clean, use_spelling=False, use_gc=False)
                    if s.rule == 'TYPO_RANGE_HYPHEN'], clean

    for bad, fix in (
        ('Oli jonkinverran aikaa.', 'jonkin verran'),
        ('Odotimme vähänaikaa.', 'vähän aikaa'),
        ('Siltäosin asia on selvä.', 'Siltä osin'),
        ('Tämäntakia lähdin.', 'Tämän takia'),
        ('Silläaikaa hän luki.', 'Sillä aikaa'),
        ('Tälläkertaa onnistuin.', 'Tällä kertaa'),
    ):
        res = [s for s in check_text(bad, use_spelling=False, use_gc=False)
               if s.rule == 'TYPO_SANAPARI']
        assert len(res) == 1 and res[0].replacements == [fix], bad


def test_cli_multifile_formats_and_fail_on(tmp_path, capsys):
    import json
    d = tmp_path / 'docs'
    d.mkdir()
    (d / 'a.txt').write_text('Ensimmäinen rivi.\nOstin 10kg omenaa.\n', encoding='utf-8')
    (d / 'b.md').write_text('Täysin puhdas virke.\n', encoding='utf-8')
    hidden = d / '.git'
    hidden.mkdir()
    (hidden / 'skip.txt').write_text('10kg 20kg', encoding='utf-8')

    rc = main([str(d), '--format', 'compact', '--fail-on', 'warning'])
    out = capsys.readouterr().out
    assert rc == 1
    assert 'a.txt:2:7: warning [TYPO_UNIT_SPACE]' in out
    assert 'skip.txt' not in out

    rc2 = main([str(d / 'a.txt'), '--format', 'github', '--fail-on', 'error'])
    out2 = capsys.readouterr().out
    assert rc2 == 0  # warning does not trigger --fail-on error
    assert '::warning file=' in out2 and 'line=2,col=7,title=TYPO_UNIT_SPACE::' in out2

    assert main([str(d), '--json']) == 0
    data = json.loads(capsys.readouterr().out)
    assert 'files' in data and len(data['files']) == 2

    assert main([str(d), '--stats']) == 0
    assert 'Yhteensä (2 tiedostoa)' in capsys.readouterr().out


def test_paragraph_newlines_and_masked_parens_no_fp():
    multi = 'Ensimmäinen kappale.\n\nToinen kappale.\n'
    gc_spaces = [s for s in check_text(multi, use_spelling=False)
                 if s.rule == 'VOIKKO_GC' and 'väli' in s.message]
    assert not gc_spaces
    from punakyna.markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
    md = 'Kääre (`punakyna/voikko_gc.py`, sääntö `VOIKKO_GC`).\n'
    masked, spans = mask_markdown_with_spans(md)
    suggs = filter_masked_suggestions(check_text(masked, use_spelling=False), spans)
    assert not [s for s in suggs if s.rule == 'TYPO_PAREN_SPACE']


def test_markdown_mask_footnotes_and_offsets():
    from punakyna.markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
    md = (
        'Suomen oikeinkirjoituksen tarkistin.[^voikko] Katso [katso s. 5] '
        'ja 10kg painoa[^1].\n'
        '[^voikko]: Voikko - 20kg lähde,\n'
        '    https://voikko.puimula.org/ (30kg).\n'
        '[^1]: Toinen viite 40kg.\n'
        'Seuraava kappale: 50kg ja tiedosto punakyna/rules.py.\n'
    )
    masked, spans = mask_markdown_with_spans(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    assert '[katso s. 5]' in masked
    assert 'punakyna/rules.py' in masked
    assert '[^voikko]' not in masked
    assert '[^1]' not in masked
    assert '20kg' not in masked
    assert '30kg' not in masked
    assert '40kg' not in masked
    assert spans
    suggs = filter_masked_suggestions(check_text(masked, use_spelling=False), spans)
    units = [s for s in suggs if s.rule == 'TYPO_UNIT_SPACE']
    assert [md[s.start:s.end] for s in units] == ['10kg', '50kg']
    # No punctuation/GC border false alarms next to masked footnote refs
    assert not [s for s in suggs if s.rule in ('VOIKKO_GC', 'TYPO_SPACE_BEFORE_PUNCT')]


def test_markdown_mask_table_delimiter_rows():
    from punakyna.markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
    md = (
        '| Otsikko | Arvo |\n'
        '| --- | :---: |\n'
        '| Ostin 10kg omenaa. | Puhdas |\n'
        '---\n'
        '|---|---|---|\n'
        '--- | ---\n'
        '| - |\n'
    )
    masked, spans = mask_markdown_with_spans(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    # Prose rows and standalone horizontal rule are preserved
    assert '| Otsikko | Arvo |' in masked
    assert '| Ostin 10kg omenaa. | Puhdas |' in masked
    assert '\n---\n' in masked
    # Delimiter rows are blanked
    assert ':---:' not in masked
    assert '|---|---|---|' not in masked
    assert '--- | ---' not in masked
    assert '| - |' not in masked
    assert spans
    suggs = filter_masked_suggestions(check_text(masked), spans)
    # Delimiter rows produce no findings (only the unmasked standalone '---' HR could)
    hr_start = md.index('\n---\n') + 1
    assert not [s for s in suggs if s.rule == 'SPELL' and md[s.start:s.end] == '--'
                and not (hr_start <= s.start < hr_start + 3)]
    units = [s for s in suggs if s.rule == 'TYPO_UNIT_SPACE']
    assert len(units) == 1 and md[units[0].start:units[0].end] == '10kg'


def test_markdown_mask_bare_urls_and_preserves_prose():
    from punakyna.markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
    md = (
        'Kielioppi (VISK §1581, kaino.kotus.fi/visk/sisallys.php?p=1581) '
        'ja wts.dev/posts/dirtydict/.\n'
        'Luku on 1.2 ja tiedosto report.py sekä 10kg ja `koodi.fi/a`.\n'
        'Linkki https://example.com/a/b jää ehjäksi.\n'
    )
    masked, spans = mask_markdown_with_spans(md)
    assert len(masked) == len(md)
    assert masked.count('\n') == md.count('\n')
    assert 'kaino.kotus.fi' not in masked
    assert 'wts.dev' not in masked
    # Trailing sentence punctuation and closing paren remain intact
    assert '.)\n' not in masked  # sanity
    assert md[masked.index('1.2'):masked.index('1.2') + 3] == '1.2'
    assert 'report.py' in masked
    assert 'https://example.com/a/b' in masked
    assert masked[md.index('dirtydict/') + len('dirtydict/')] == '.'
    assert masked[md.index('p=1581') + len('p=1581')] == ')'
    suggs = filter_masked_suggestions(check_text(masked, use_spelling=False), spans)
    units = [s for s in suggs if s.rule == 'TYPO_UNIT_SPACE']
    assert len(units) == 1 and md[units[0].start:units[0].end] == '10kg'
    assert not [s for s in suggs if s.rule in ('TYPO_PAREN_SPACE', 'TYPO_SPACE_BEFORE_PUNCT')]
    assert not [s for s in check_text(masked, use_spelling=True, use_gc=False)
                if s.rule == 'SPELL' and md[s.start:s.end] in ('kaino.kotus.fi', 'sisallys.php', 'wts.dev', 'dirtydict')]


def test_filter_masked_suggestions_border_suppression():
    from punakyna.markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
    from punakyna.pipeline import Suggestion
    md = 'Teksti.[^fn] Jatko (kaino.kotus.fi/visk/sisallys.php?p=1581).\n'
    masked, spans = mask_markdown_with_spans(md)
    fn_start = md.index('[^fn]')
    url_end = md.index(')')
    border_s = [
        Suggestion('VOIKKO_GC', 'grammar', 'warning', fn_start - 1, fn_start + 1, 'x', []),
        Suggestion('TYPO_PAREN_SPACE', 'style', 'warning', url_end - 1, url_end + 1, 'x', []),
        Suggestion('TYPO_UNIT_SPACE', 'style', 'warning', 0, 6, 'y', []),
    ]
    kept = filter_masked_suggestions(border_s, spans)
    assert [s.rule for s in kept] == ['TYPO_UNIT_SPACE']
