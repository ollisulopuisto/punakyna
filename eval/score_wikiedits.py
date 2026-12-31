"""Pisteytä Punakynä aitojen Wikipedia-korjausten aineistolla (eval/wikiedits.py).

Mitat:
- havainto (detection): ehdotuksen alue osuu ihmisen korjaamaan kohtaan
- korjaus (correction): ehdotuksen ENSIMMÄINEN korvaus tuottaa täsmälleen ihmisen
  korjauksen; vertailu tehdään lopputekstistä, joten aluekäytännöt eivät vaikuta
- F0.5 painottaa tarkkuutta; 95 %:n väli sivukohtaisella bootstrapilla
- ylikorjaus: osuus jo korjatuista lauseista, joihin tarjotaan yhä korvausta

Tarkkuus on alaraja ja ylikorjaus yläraja: korjaaja on voinut jättää virheitä.

Sääntöjä saa virittää vain dev-osalla. Test-osan lauseita ei tulosteta.

Käyttö: uv run python -m eval.score_wikiedits [corpus.jsonl] [--split dev|test] [--json]
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

from eval.wikiedits import default_dir

MODES = {
    'own': dict(use_rules=True, use_spelling=False, use_gc=False),
    'voikko': dict(use_rules=False, use_spelling=True, use_gc=True),
    'combined': dict(use_rules=True, use_spelling=True, use_gc=True),
}


def _apply(text, start, end, repl):
    return text[:start] + repl + text[end:]


def _overlaps(s, e):
    if e['start'] == e['end']:
        # Lisäyksellä ei ole leveyttä: viereisen sanan liputus riittää.
        return s.start - 1 <= e['start'] <= s.end
    return s.start < e['end'] and e['start'] < s.end


def score_row(row, source_suggs, target_suggs):
    source, edits = row['source'], row['edits']
    fixed = [_apply(source, e['start'], e['end'], e['replacement']) for e in edits]
    detected, corrected = set(), set()
    n_hit = n_fix = n_fix_ok = 0
    rules = {}
    for s in source_suggs:
        rule = rules.setdefault(s.rule, Counter())
        rule['n'] += 1
        hits = {i for i, e in enumerate(edits) if _overlaps(s, e)}
        if hits:
            detected |= hits
            n_hit += 1
            rule['hit'] += 1
        if s.replacements:
            n_fix += 1
            out = _apply(source, s.start, s.end, s.replacements[0])
            ok = {i for i, f in enumerate(fixed) if f == out}
            if ok:
                corrected |= ok
                n_fix_ok += 1
                rule['corrected'] += 1
    return {
        'pageid': row['pageid'], 'categories': [e['category'] for e in edits],
        'detected': detected, 'corrected': corrected,
        'n_sugg': len(source_suggs), 'n_sugg_hit': n_hit, 'n_fix': n_fix, 'n_fix_ok': n_fix_ok,
        'rules': rules, 'target_rules': Counter(s.rule for s in target_suggs),
        'target_flagged': bool(target_suggs),
        'target_overcorrected': any(s.replacements for s in target_suggs),
    }


def f_beta(p, r, beta=0.5):
    b2 = beta * beta
    return (1 + b2) * p * r / (b2 * p + r) if p + r else 0.0


def _counts(r):
    return (len(r['categories']), r['n_sugg'], r['n_sugg_hit'], len(r['detected']),
            r['n_fix'], r['n_fix_ok'], len(r['corrected']))


def _metrics(c):
    gold, n_sugg, hit, det, n_fix, ok, cor = c

    def prf(tp_p, n_p, tp_r):
        p = tp_p / n_p if n_p else 0.0
        r = tp_r / gold if gold else 0.0
        return {'precision': p, 'recall': r, 'f05': f_beta(p, r)}
    return {'detection': prf(hit, n_sugg, det), 'correction': prf(ok, n_fix, cor)}


def aggregate(rows, bootstrap=1000, seed=7):
    pages = {}
    for r in rows:
        prev = pages.get(r['pageid'])
        cur = _counts(r)
        pages[r['pageid']] = tuple(map(sum, zip(prev, cur))) if prev else cur
    clusters = list(pages.values())
    out = _metrics(tuple(map(sum, zip(*clusters))))
    rng = random.Random(seed)
    boots = [_metrics(tuple(map(sum, zip(*rng.choices(clusters, k=len(clusters))))))
             for _ in range(bootstrap)]
    for kind in ('detection', 'correction'):
        for m in ('precision', 'recall', 'f05'):
            vals = sorted(b[kind][m] for b in boots)
            out[kind][m + '_ci95'] = (vals[int(0.025 * (len(vals) - 1))], vals[int(0.975 * (len(vals) - 1))])
    by_cat, by_rule, target_rules = {}, {}, Counter()
    for r in rows:
        for i, cat in enumerate(r['categories']):
            d = by_cat.setdefault(cat, {'n': 0, 'detected': 0, 'corrected': 0})
            d['n'] += 1
            d['detected'] += i in r['detected']
            d['corrected'] += i in r['corrected']
        for rule, c in r['rules'].items():
            d = by_rule.setdefault(rule, {'n': 0, 'hit': 0, 'corrected': 0})
            for k in d:
                d[k] += c[k]
        target_rules += r['target_rules']
    out.update(
        sentences=len(rows), pages=len(pages), edits=sum(c['n'] for c in by_cat.values()),
        by_category=dict(sorted(by_cat.items(), key=lambda kv: -kv[1]['n'])),
        by_rule=dict(sorted(by_rule.items(), key=lambda kv: -kv[1]['n'])),
        overcorrection_rate=sum(r['target_overcorrected'] for r in rows) / len(rows),
        target_flag_rate=sum(r['target_flagged'] for r in rows) / len(rows),
        target_rules=dict(target_rules.most_common()))
    return out


def _pct(x):
    return f'{100 * x:.1f}'.replace('.', ',')


def format_report(mode, res):
    lines = [f'\n=== {mode}: {res["sentences"]} lausetta, {res["pages"]} artikkelia, {res["edits"]} korjausta ===']
    for kind, name in (('detection', 'havainto'), ('correction', 'korjaus')):
        cells = [f'{label} {_pct(res[kind][k])} % [{_pct(res[kind][k + "_ci95"][0])}–{_pct(res[kind][k + "_ci95"][1])}]'
                 for label, k in (('P', 'precision'), ('R', 'recall'), ('F0.5', 'f05'))]
        lines.append(f'  {name}: ' + '  '.join(cells))
    lines.append(f'  korjatut lauseet: ylikorjaus {_pct(res["overcorrection_rate"])} %, '
                 f'liputus {_pct(res["target_flag_rate"])} %')
    lines += [f'  {cat}: n={d["n"]} havaittu {d["detected"]} korjattu {d["corrected"]}'
              for cat, d in res['by_category'].items()]
    lines += [f'    {rule}: ehdotuksia {d["n"]} osui {d["hit"]} korjasi {d["corrected"]}'
              for rule, d in list(res['by_rule'].items())[:15]]
    return '\n'.join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description='Pisteytä Punakynä aitojen Wikipedia-korjausten aineistolla.')
    p.add_argument('corpus', nargs='?', default=None, help='corpus.jsonl (oletus: eval.wikiedits-hakemisto)')
    p.add_argument('--split', choices=('dev', 'test'), default='dev')
    p.add_argument('--min-severity', choices=('error', 'warning', 'style', 'info'), default='style')
    p.add_argument('--json', action='store_true')
    p.add_argument('--show', type=int, default=0, metavar='N', help='Näytä N ohi mennyttä ehdotusta (vain dev)')
    args = p.parse_args(argv)
    if args.show and args.split == 'test':
        p.error('--show ei ole sallittu test-osalle: sen lauseita ei saa käyttää virittämiseen')
    from punakyna.pipeline import check_text
    path = Path(args.corpus) if args.corpus else default_dir() / 'corpus.jsonl'
    rows = [r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines()) if r['split'] == args.split]
    if not rows:
        print(f'Virhe: aineistossa ei ole {args.split}-osan lauseita.', file=sys.stderr)
        return 1
    results = {}
    for mode, kw in MODES.items():
        scored = []
        for r in rows:
            src = check_text(r['source'], min_severity=args.min_severity, **kw)
            scored.append(score_row(r, src, check_text(r['target'], min_severity=args.min_severity, **kw)))
            if args.show and mode == 'own':
                for s in src:
                    if not any(_overlaps(s, e) for e in r['edits']) and args.show > 0:
                        args.show -= 1
                        print(f'{s.rule}: {r["source"][max(0, s.start - 50):s.end + 40]!r} -> {s.replacements[:1]}')
        results[mode] = aggregate(scored)
    if args.json:
        print(json.dumps({'split': args.split, 'min_severity': args.min_severity, 'modes': results},
                         ensure_ascii=False, indent=2))
    else:
        for mode, res in results.items():
            print(format_report(mode, res))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
