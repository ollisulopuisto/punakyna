import argparse
import bisect
import json
import os
import sys
import unicodedata
from pathlib import Path

from .pipeline import (
    merge_suggestion_spans,
    overlaps_any,
    apply_fixes,
    check_text,
    suggestions_as_dicts,
    unified_diff_fixes,
)
from .stats import format_stats, text_stats

_SEV_RANK = {'info': 0, 'style': 1, 'warning': 2, 'error': 3}
_GH_LEVEL = {'error': 'error', 'warning': 'warning', 'style': 'notice', 'info': 'notice'}
_TEXT_EXTS = {'.txt', '.md', '.markdown'}
_SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache', '.ruff_cache'}


def _line_starts(text):
    starts = [0]
    pos = text.find('\n')
    while pos != -1:
        starts.append(pos + 1)
        pos = text.find('\n', pos + 1)
    return starts


def _line_col(starts, offset):
    idx = bisect.bisect_right(starts, offset) - 1
    return idx + 1, offset - starts[idx] + 1


def _char_width(ch):
    if unicodedata.combining(ch) or unicodedata.category(ch) == 'Cf':
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1


def _caret_pad(prefix):
    return ''.join('\t' if ch == '\t' else ' ' * _char_width(ch) for ch in prefix)


def _print_context_suggestion(label, text, starts, s):
    text_len = len(text)
    start_off = max(0, min(s.start, text_len))
    end_off = max(start_off, min(s.end, text_len))
    line_idx = bisect.bisect_right(starts, start_off) - 1
    line_start = starts[line_idx]
    line_end = starts[line_idx + 1] - 1 if line_idx + 1 < len(starts) else text_len
    line_text = text[line_start:line_end].rstrip('\r')
    col_off = start_off - line_start
    span_end = min(end_off, line_start + len(line_text))
    prefix = line_text[:col_off]
    span_text = line_text[col_off:span_end - line_start]
    caret_width = max(1, sum(_char_width(ch) for ch in span_text))
    print(f'{label}:{line_idx + 1}:{col_off + 1}: [{s.severity}/{s.rule}]')
    print(f'  {line_text}')
    print(f'  {_caret_pad(prefix)}{"^" * caret_width}')
    print(f'  {s.message}')
    if s.replacements:
        print(f'  ehdotukset: {", ".join(s.replacements)}')


def _collect_targets(paths):
    out = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith('.'))
                for name in sorted(files):
                    fp = Path(root) / name
                    if fp.suffix.lower() in _TEXT_EXTS:
                        out.append(str(fp))
        else:
            out.append(raw)
    return out


def _gh_escape(msg):
    return msg.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')


def _gh_prop_escape(val):
    return (val.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
            .replace(':', '%3A').replace(',', '%2C'))


def _load_wordlist(path):
    words = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            w = line.split('#', 1)[0].strip()
            if w:
                words.append(w)
    return words


def _get_version():
    try:
        from importlib.metadata import PackageNotFoundError, version
        return version('punakyna')
    except PackageNotFoundError:
        pass
    try:
        pyproject = Path(__file__).resolve().parent.parent / 'pyproject.toml'
        text = pyproject.read_text(encoding='utf-8')
        in_project = False
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith('[') and stripped.endswith(']'):
                in_project = stripped == '[project]'
            elif in_project and stripped.startswith('version'):
                key, sep, val = stripped.partition('=')
                if key.strip() == 'version' and sep:
                    cleaned = val.split('#', 1)[0].strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
    except OSError:
        pass
    return 'unknown'


def build_parser():
    p = argparse.ArgumentParser(
        prog='punakyna', description='Suomen kielen oikolukija: tarkistaa tekstin '
        'ja palauttaa ehdotuksia (ei muuta tekstia).')
    p.add_argument('-V', '--version', action='version', version=f'punakyna {_get_version()}',
                   help='tulosta versio ja poistu')
    p.add_argument('files', nargs='*', help='tekstitiedostot tai hakemistot (oletus: stdin)')
    p.add_argument('--json', action='store_true', help='tulosta JSON')
    p.add_argument('--format', choices=['text', 'json', 'compact', 'github'], default=None,
                   help='tulostusmuoto (compact: editorille; github: GitHub Actions -merkinnät)')
    p.add_argument('--context', action='store_true',
                   help='näytä virheellinen rivi ja ^-osoitin tekstitulosteessa')
    p.add_argument('--max-issues', type=int, default=0, metavar='N',
                   help='enintään N havaintoa koko ajossa (0 = rajoittamaton)')
    p.add_argument('--fail-on', choices=['error', 'warning', 'style', 'info'], default=None,
                   help='palauta virhekoodi 1, jos löytyy vähintään tämän tason havainto')
    p.add_argument('--serve', action='store_true', help='käynnistä paikallinen HTTP-rajapinta (vain loopback)')
    p.add_argument('--port', type=int, default=8377, help='rajapinnan portti (oletus 8377)')
    p.add_argument('--token-stdin', action='store_true',
                   help='sovelluksen sisäinen palvelu: lue kertakäyttöinen tunnus stdinistä '
                        '(ei tunnustiedostoa); ensimmäinen stdout-rivi on JSON {"punakyna": "ready", "port": N}')
    p.add_argument('--exit-with-parent', action='store_true',
                   help='sammu, kun stdin sulkeutuu (käynnistänyt sovellus lopetti tai kaatui)')
    p.add_argument('--no-rules', action='store_true', help='vain oikeinkirjoitus')
    p.add_argument('--parser', action='store_true',
                   help='kokeellinen jäsentävä taso (vaatii stanza+fin_tdt, raskas)')
    p.add_argument('--enroll-app', metavar='NIMI',
                   help='rekisteröi sovelluksen tunnus (tulostaa tiedostopolun)')
    p.add_argument('--revoke-app', metavar='NIMI',
                   help='peruu sovelluksen tunnuksen (voimaan heti, palvelinta ei käynnistetä uudelleen)')
    p.add_argument('--list-apps', action='store_true',
                   help='listaa rekisteröidyt sovellukset')
    p.add_argument('--no-default-token', action='store_true',
                   help='poista vanha jaettu perus-tunnus käytöstä (vain rekisteröidyt sovellustunnukset)')
    p.add_argument('--no-spelling', action='store_true', help='vain saannot')
    p.add_argument('--no-suggest', action='store_true',
                   help='ohita voikko.suggest()-korjausehdotukset (SPELL säilyy, nopeampi)')
    p.add_argument('--kotus', action='store_true',
                   help='valinnainen Kotus-yhdyssanatarkistin (COMPOUND_KOTUS_APART; CC BY 4.0, ulkoinen hakemisto)')
    p.add_argument('--kotus-splits', action='store_true',
                   help='ota käyttöön myös erilleen kirjoitettujen yhdyssanojen prototyyppi (COMPOUND_KOTUS_JOIN; sisältää --kotus)')
    p.add_argument('--kotus-dir', default=None, metavar='DIR',
                   help='Kotus-hakemiston polku (oletus: $PUNAKYNA_DATA/kotus tai ~/.cache/punakyna/kotus)')
    p.add_argument('--prefer-active', action='store_true', help='valinnainen tyylivinkki: tuo tekijä näkyviin')
    p.add_argument('--officialese', action='store_true', help='valinnainen tyylivinkki: huomauta raskaista virkakielen rakenteista')
    p.add_argument('--detect-repetition', action='store_true',
                   help='valinnainen tyylivinkki: huomauta lähekkäin toistuvista sanoista (STYLE_REPETITION)')
    p.add_argument('--narrator', choices=['any', 'mina', 'me'], default='any', help='valittu kertojan persoona (tyylivinkit)')
    p.add_argument('--reader', choices=['any', 'sina', 'te'], default='any', help='valittu lukijan puhuttelu (tyylivinkit)')
    p.add_argument('--max-sentence-words', type=int, default=0, metavar='N',
                   help='tyylivinkki: huomauta yli N sanan virkkeistä (0 = pois; Kotus: 15)')
    p.add_argument('--profile', choices=['standard', 'writing', 'virkakieli', 'selkokieli'], default='standard',
                   help='nimetty tyyliprofiili (writing: <=22 sanaa; virkakieli: aktiivi + <=15 + virkakieli; selkokieli: aktiivi + <=12 + virkakieli)')
    p.add_argument('--min-severity', choices=['error', 'warning', 'style', 'info'], default=None,
                   help='näytä vain vähintään tämän vakavuustason havainnot')
    p.add_argument('--ignore-rules', default='', metavar='SÄÄNTÖ,...',
                   help='ohita luetellut sääntö-id:t (pilkulla erotettuna)')
    p.add_argument('--only-rules', default='', metavar='SÄÄNTÖ,...',
                   help='näytä vain luetellut sääntö-id:t (pilkulla erotettuna)')
    p.add_argument('--ignore-words', default='', metavar='SANA,...',
                   help='ohita luetellut sanat (SPELL, SPELL_UNKNOWN ja Kotus-yhdyssanat; pilkulla erotettuna). '
                        'Erilleen kirjoitettu yhdyssana annetaan kuten tekstissä, esim. "kaupungin osa"')
    p.add_argument('--wordlist', metavar='TIEDOSTO',
                   help='oma sanalista (yksi sana rivillä, #-kommentit ohitetaan)')
    p.add_argument('--no-user-wordlist', action='store_true',
                   help='älä lataa käyttäjän tallennettua sanalistaa (~/.config/punakyna/wordlist.txt)')
    p.add_argument('--add-word', metavar='SANA', help='lisää sana käyttäjän omaan sanalistaan')
    p.add_argument('--remove-word', metavar='SANA', help='poista sana käyttäjän omasta sanalistasta')
    p.add_argument('--list-words', action='store_true', help='näytä käyttäjän oma sanalista')
    p.add_argument('--rules', action='store_true', help='listaa kaikki rekisteröidyt säännöt lähteineen')
    p.add_argument('--html', action='store_true', help='tulosta itseensä sisältyvä offline-HTML-raportti')
    p.add_argument('--markdown', action='store_true', help='peitä Markdown-syntaksi ja koodilohkot (automaattinen .md/.markdown-tiedostoille)')
    p.add_argument('--no-markdown', action='store_true', help='älä käytä Markdown-maskausta edes .md-tiedostoille')
    p.add_argument('--diff', action='store_true', help='tulosta unified diff yksiselitteisistä korjauksista (ei muuta tiedostoa)')
    p.add_argument('--apply', action='store_true', help='tulosta teksti yksiselitteiset korjaukset sovellettuna stdoutiin (ei muuta tiedostoa)')
    p.add_argument('--stats', action='store_true', help='tulosta luettavuus- ja oikolukutilastot')
    return p


def _style_profile(args):
    from dataclasses import asdict
    from .style import StyleProfile
    base = asdict(StyleProfile.preset(args.profile))
    style = dict(prefer_active=args.prefer_active or base['prefer_active'],
                 narrator=args.narrator, reader=args.reader,
                 max_sentence_words=args.max_sentence_words or base['max_sentence_words'],
                 officialese=args.officialese or base['officialese'])
    if args.detect_repetition or base.get('detect_repetition'):
        style['detect_repetition'] = True
    return style


def main(argv=None):
    p = build_parser()
    args = p.parse_args(argv)
    if args.max_issues < 0:
        p.error('--max-issues ei voi olla negatiivinen')
    style = _style_profile(args)
    if args.add_word or args.remove_word or args.list_words:
        from .wordlist import add_user_word, load_user_words, remove_user_word, wordlist_path
        if args.add_word:
            added = add_user_word(args.add_word)
            print(f'Sana "{args.add_word.strip()}" ' + ('lisätty' if added else 'oli jo') + f' sanalistassa ({wordlist_path()}).')
            return 0
        if args.remove_word:
            ok = remove_user_word(args.remove_word)
            print(f'Sana "{args.remove_word.strip()}" ' + ('poistettu sanalistasta.' if ok else 'ei ollut sanalistassa.'))
            return 0 if ok else 1
        words = sorted(load_user_words(), key=str.lower)
        print('\n'.join(words) if words else '(tyhjä sanalista)')
        return 0
    if args.rules:
        from .registry import REGISTRY
        if args.json:
            print(json.dumps([
                {'id': r.id, 'category': r.category, 'layer': r.layer,
                 'severity': r.severity, 'default_on': r.default_on,
                 'source_status': r.source_status, 'sources': list(r.sources),
                 'summary': r.summary}
                for r in REGISTRY
            ], ensure_ascii=False, indent=2))
        else:
            for r in REGISTRY:
                state = 'on' if r.default_on else 'off'
                print(f'{r.id} [{r.severity}/{state}] {r.summary or r.category}')
        return 0
    if args.enroll_app or args.revoke_app or args.list_apps:
        from .tokenfile import (TokenError, load_all_tokens,
                                load_or_create_app_token, revoke_app_token)
        try:
            if args.enroll_app:
                load_or_create_app_token(args.enroll_app)
                from .tokenfile import TOKENS_DIR
                print(f'Sovellus "{args.enroll_app}" rekisteröity: '
                      f'{TOKENS_DIR / args.enroll_app} (0600). Sovitin lukee '
                      f'tunnuksen tiedostosta. Voimaan heti.')
                return 0
            if args.revoke_app:
                ok = revoke_app_token(args.revoke_app)
                print((f'Sovelluksen "{args.revoke_app}" tunnus peruttu - voimaan '
                       f'heti ilman uudelleenkäynnistystä.' if ok else
                       f'Sovellusta "{args.revoke_app}" ei ollut rekisteröitynä.'))
                return 0 if ok else 1
            apps = load_all_tokens(include_default=not args.no_default_token)
            print('Rekisteröidyt sovellukset: ' + (', '.join(sorted(apps)) or '(ei mitään)'))
            return 0
        except TokenError as e:
            print(f'Virhe: {e}', file=sys.stderr)
            return 2
    if args.serve:
        from .api import serve
        token = None
        if args.token_stdin:
            token = sys.stdin.readline().strip()
            if not token:
                p.error('--token-stdin: stdin ei antanut tunnusta')
        serve(port=args.port, style_profile=style, token=token,
              exit_with_parent=args.exit_with_parent,
              allow_default_token=not args.no_default_token)
        return 0
    if args.files:
        targets = []
        for raw in args.files:
            found = _collect_targets([raw])
            if not found:
                print(f'Virhe: hakemistosta "{raw}" ei löytynyt tarkistettavia '
                      f'tiedostoja (.txt, .md, .markdown).', file=sys.stderr)
                return 2
            targets.extend(found)
    else:
        targets = [None]
    multi = len(targets) > 1
    if multi and args.apply:
        print('Virhe: --apply tukee vain yhtä tiedostoa kerrallaan.', file=sys.stderr)
        return 2
    if multi and args.html:
        print('Virhe: --html tukee vain yhtä tiedostoa kerrallaan.', file=sys.stderr)
        return 2
    fmt = args.format or ('json' if args.json else 'text')
    ignore_rules = {r.strip() for r in args.ignore_rules.split(',') if r.strip()} or None
    only_rules = {r.strip() for r in args.only_rules.split(',') if r.strip()} or None
    ignore_words = {w.strip() for w in args.ignore_words.split(',') if w.strip()}
    if not args.no_user_wordlist:
        from .wordlist import load_user_words
        try:
            ignore_words.update(load_user_words())
        except (OSError, UnicodeDecodeError) as exc:
            print(f'Virhe: käyttäjän sanalistaa ei voitu lukea: {exc}', file=sys.stderr)
            return 2
    if args.wordlist:
        try:
            ignore_words.update(_load_wordlist(args.wordlist))
        except (OSError, UnicodeDecodeError) as exc:
            print(f'Virhe: sanalistaa "{args.wordlist}" ei voitu lukea: {exc}', file=sys.stderr)
            return 2
    kotus_lex = None
    check_compounds_kotus = None
    if args.kotus or args.kotus_splits:
        from .kotus import check_compounds_kotus, load_kotus_index
        try:
            kotus_lex = load_kotus_index(args.kotus_dir)
        except (FileNotFoundError, ValueError, OSError) as exc:
            print(f'Virhe: {exc}', file=sys.stderr)
            return 2
    loaded = []
    for target in targets:
        try:
            if target is None:
                text = sys.stdin.read()
            else:
                with open(target, encoding='utf-8', newline='') as f:
                    text = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            if target is None:
                print(f'Virhe: syötettä ei voitu lukea (stdin): {exc}', file=sys.stderr)
            else:
                print(f'Virhe: tiedostoa "{target}" ei voitu lukea: {exc}', file=sys.stderr)
            return 2
        loaded.append((target, text))
    fail_rank = _SEV_RANK[args.fail_on] if args.fail_on else None
    min_rank = _SEV_RANK[args.min_severity] if args.min_severity else -1
    should_fail = False
    max_issues = args.max_issues
    total_found = 0
    total_shown = 0
    json_multi = {}
    agg_words = agg_sents = agg_suggs = 0
    for target, text in loaded:
        label = target or 'stdin'
        use_md = (args.markdown or (bool(target) and target.lower().endswith(('.md', '.markdown')))) and not args.no_markdown
        check_input = text
        md_spans = ()
        if use_md:
            from .markdown_mask import filter_masked_suggestions, mask_markdown_with_spans
            check_input, md_spans = mask_markdown_with_spans(text)
        suggs = check_text(check_input, use_rules=not args.no_rules,
                           use_parser=args.parser,
                           use_spelling=not args.no_spelling,
                           use_suggest=not args.no_suggest,
                           style_profile=style,
                           ignore_words=ignore_words or None,
                           ignore_rules=ignore_rules,
                           min_severity=args.min_severity)
        if md_spans:
            suggs = filter_masked_suggestions(suggs, md_spans)
        if kotus_lex is not None:
            kotus_suggs = check_compounds_kotus(
                check_input, kotus_lex, include_splits=args.kotus_splits
            )
            if md_spans:
                kotus_suggs = filter_masked_suggestions(kotus_suggs, md_spans)
            if ignore_words:
                iw_lower = {w.strip().lower() for w in ignore_words if w and w.strip()}
                if iw_lower:
                    kotus_suggs = [
                        s for s in kotus_suggs
                        if check_input[s.start:s.end].lower() not in iw_lower
                    ]
            if ignore_rules or min_rank >= 0:
                kotus_suggs = [
                    s for s in kotus_suggs
                    if (not ignore_rules or s.rule not in ignore_rules)
                    and _SEV_RANK.get(s.severity, 0) >= min_rank
                ]
            if kotus_suggs:
                merged = merge_suggestion_spans(suggs) if suggs else ((), ())
                added = [s for s in kotus_suggs if not overlaps_any(s.start, s.end, merged)]
                if added:
                    suggs.extend(added)
                    suggs.sort(key=lambda s: (s.start, s.rule))
        if only_rules is not None:
            suggs = [s for s in suggs if s.rule in only_rules]
        if fail_rank is not None and any(_SEV_RANK.get(s.severity, 0) >= fail_rank for s in suggs):
            should_fail = True
        if args.html:
            from .report import render_html_report
            sys.stdout.write(render_html_report(text, suggs, title=label))
            continue
        if args.diff:
            diff = unified_diff_fixes(text, suggs, filename=label)
            if diff:
                sys.stdout.write(diff)
            elif not multi:
                print('Ei automaattisesti korjattavia yksiselitteisiä havaintoja.')
            continue
        if args.apply:
            fixed, _, _ = apply_fixes(text, suggs)
            sys.stdout.write(fixed)
            continue
        if args.stats:
            st = text_stats(text, suggs)
            if fmt == 'json':
                if multi:
                    json_multi[label] = {'stats': st, 'suggestions': suggestions_as_dicts(suggs)}
                else:
                    print(json.dumps({'stats': st, 'suggestions': suggestions_as_dicts(suggs)},
                                     ensure_ascii=False, indent=2))
            else:
                if multi:
                    print(f'=== {label} ===')
                print(format_stats(st))
                agg_words += st['words']
                agg_sents += st['sentences']
                agg_suggs += st['total_suggestions']
            continue
        total_found += len(suggs)
        if max_issues > 0:
            shown_suggs = suggs[:max(0, max_issues - total_shown)]
        else:
            shown_suggs = suggs
        total_shown += len(shown_suggs)
        if fmt == 'json':
            if multi:
                json_multi[label] = suggestions_as_dicts(shown_suggs)
            else:
                print(json.dumps(suggestions_as_dicts(shown_suggs), ensure_ascii=False, indent=2))
        elif fmt == 'compact':
            starts = _line_starts(text)
            for s in shown_suggs:
                line, col = _line_col(starts, s.start)
                print(f'{label}:{line}:{col}: {s.severity} [{s.rule}] {s.message}')
        elif fmt == 'github':
            starts = _line_starts(text)
            esc_file = _gh_prop_escape(label)
            for s in shown_suggs:
                line, col = _line_col(starts, s.start)
                lvl = _GH_LEVEL.get(s.severity, 'notice')
                esc_title = _gh_prop_escape(s.rule)
                print(f'::{lvl} file={esc_file},line={line},col={col},title={esc_title}::{_gh_escape(s.message)}')
        else:
            if multi and (shown_suggs or not suggs):
                print(f'=== {label} ===')
            if not suggs:
                print('Ei havaittuja virheitä.')
            elif args.context:
                starts = _line_starts(text)
                for s in shown_suggs:
                    _print_context_suggestion(label, text, starts, s)
            else:
                for s in shown_suggs:
                    frag = text[s.start:s.end]
                    print(f'[{s.severity}/{s.rule}] merkit {s.start}-{s.end}: "{frag}"')
                    print(f'    {s.message}')
                    if s.replacements:
                        print(f'    ehdotukset: {", ".join(s.replacements)}')
    if multi and fmt == 'json' and not (args.html or args.diff or args.apply):
        print(json.dumps({'files': json_multi}, ensure_ascii=False, indent=2))
    elif multi and args.stats and fmt != 'json':
        print(f'=== Yhteensä ({len(targets)} tiedostoa) ===')
        print(f'Sanat: {agg_words} | Virkkeet: {agg_sents} | Havainnot: {agg_suggs}')
    elif total_shown < total_found and fmt in ('text', 'compact') and not (args.html or args.diff or args.apply or args.stats):
        print(f'... (näytettiin {total_shown}/{total_found} havaintoa)')
    return 1 if should_fail else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)
