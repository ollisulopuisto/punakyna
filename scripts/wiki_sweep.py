"""Tarkkuusmittaus: aja putki fi.wikipedia-artikkeleihin ja raportoi osumat.

Käyttö: uv run python scripts/wiki_sweep.py [--rules TYPO_RANGE_HYPHEN,...] [--limit 40] [--profile virkakieli] [--samples 12] [--json]
Artikkelit on kiinteä lista (toistettavuus); kattavuus ~lajiteltuja aiheita.
Mikään osuma ei ole automaattisesti virhe - raportoi kontekstit silmäilyä varten.
"""
import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request

PROFILES = ('standard', 'writing', 'virkakieli', 'selkokieli')

ARTICLES = [
    'Suomi', 'Helsinki', 'Jääkiekko', 'Formula 1', 'Boeing 737',
    'Suomen historia', 'Toinen maailmansota', 'Nokia', 'Linux', 'Matematiikka',
    'Fysiikka', 'Jean Sibelius', 'Jalkapallo', 'Euroopan unioni', 'Talvisota',
    'Kirjallisuus', 'Aleksis Kivi', 'Tietokone', 'Ohjelmointi', 'Viini',
    'Rautatie', 'Helsinki-Vantaan lentoasema', 'Puhelin', 'Internet',
]


def fetch_all(titles):
    out = {}
    for i in range(0, len(titles), 1):
        batch = titles[i:i + 1]
        url = ('https://fi.wikipedia.org/w/api.php?action=query&prop=extracts'
               '&explaintext=1&exlimit=max&format=json&redirects=1&titles='
               + urllib.parse.quote('|'.join(batch)))
        req = urllib.request.Request(url, headers={
            'User-Agent': 'punakyna-eval/0.1 (github.com/ollisulopuisto/punakyna)'})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise
        for page in data['query']['pages'].values():
            out[page['title']] = page.get('extract', '')
        time.sleep(2)
    return out


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description='Aja punakynä-putki fi.wikipedia-artikkeleihin ja raportoi osumat.',
    )
    parser.add_argument(
        '--rules',
        default=None,
        help='Pilkuilla erotettu lista säännöistä, esim. TYPO_RANGE_HYPHEN,TYPO_UNIT_SPACE',
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=len(ARTICLES),
        help=f'Haettavien artikkelien enimmäismäärä (oletus: {len(ARTICLES)})',
    )
    parser.add_argument(
        '--profile',
        choices=PROFILES,
        default='standard',
        help='Tyyliprofiili (oletus: standard)',
    )
    parser.add_argument(
        '--samples',
        type=int,
        default=12,
        help='Näytekontekstien enimmäismäärä per sääntö (oletus: 12)',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        help='Tulosta rakenteellinen JSON-raportti ilman muuta tulostusta',
    )
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error('--limit täytyy olla >= 0')
    if args.samples < 0:
        parser.error('--samples täytyy olla >= 0')
    return args


def main(argv=None):
    args = parse_args(argv)
    rules = (
        {r.strip() for r in args.rules.split(',') if r.strip()}
        if args.rules is not None
        else None
    )
    from punakyna.pipeline import check_text
    counts = {}
    samples = {}
    words = 0
    texts = fetch_all(ARTICLES[:args.limit])
    for title, text in texts.items():
        words += len(text.split())
        for s in check_text(text, use_spelling=False, style_profile=args.profile):
            if rules is not None and s.rule not in rules:
                continue
            counts[s.rule] = counts.get(s.rule, 0) + 1
            rule_samples = samples.setdefault(s.rule, [])
            if len(rule_samples) < args.samples:
                ctx = text[max(0, s.start - 40):s.end + 40].replace('\n', ' ')
                rule_samples.append((title, ctx))
    sorted_counts = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if args.json:
        payload = {
            'articles': len(texts),
            'words': words,
            'profile': args.profile,
            'rules_filter': sorted(rules) if rules is not None else None,
            'counts': dict(sorted_counts),
            'samples': {
                rule: [{'title': title, 'context': ctx} for title, ctx in samples.get(rule, ())]
                for rule, _ in sorted_counts
            },
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    print('artikkeleita:', len(texts), 'sanoja:', words)
    for rule, n in sorted_counts:
        print(f'{rule}: {n}')
        for title, ctx in samples[rule][:args.samples]:
            print(f'  [{title}] ...{ctx}...')


if __name__ == '__main__':
    main()
