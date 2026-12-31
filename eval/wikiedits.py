"""Aitojen kirjoitusvirheiden aineisto suomenkielisen Wikipedian muokkaushistoriasta.

Poimii viimeisten ~30 päivän muokkaukset, joiden yhteenvedossa ihminen kertoo
korjanneensa kieltä ("typo", "pilkutus", "kielenhuolto"...), ja muodostaa niistä
lausepareja (ennen, jälkeen) sekä luokitellut korjaukset.

Rajoitteet (koskevat kaikkia aineistolla laskettuja lukuja):
- Hopeataso: korjaaja on Wikipedian muokkaaja, ei riippumaton annotoija.
- Korjaaja on voinut jättää lauseeseen muita virheitä, joten niiden liputus
  lasketaan vääräksi hälytykseksi: tarkkuus on alaraja.
- Sisältömuutokset karsitaan heuristiikalla; sanan lisäykset ja poistot
  (paitsi toisto) puuttuvat kokonaan. Luokat spelling/form erottaa Voikko.

Lisenssi: Wikipedian teksti on CC BY-SA 4.0. Aineistoa EI tallenneta repoon;
jokainen tietue säilyttää artikkelin nimen, versionumeron ja diff-osoitteen.

Käyttö: uv run python -m eval.wikiedits [--out-dir DIR] [--max-batches N]
"""
import argparse
import difflib
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from punakyna.kotus import _atomic_write_text, _inside_git_repo
from punakyna.stats import _sentence_bounds

API_URL = 'https://fi.wikipedia.org/w/api.php'
USER_AGENT = 'punakyna-eval/0.1 (https://github.com/ollisulopuisto/punakyna)'
LICENSE = 'CC BY-SA 4.0'
DEV_SHARE = 0.3
MAX_BYTE_DELTA = 200

_FIX_COMMENT = re.compile(
    r'typo|kirjoitusvir|kirjotusvir|lyöntivir|näppäilyvir|kielenhuol|kieliasu|kielioppi|'
    r'oikeinkirj|oikoluk|oikoluettu|pilk|yhdyssan|välimerk|kirjoitusas|kielikorj', re.I)
_HOLE = '\x00'
_MARKUP = re.compile(r'[\x00{}\[\]|<>]|==')
_TOKEN = re.compile(r"[^\W_]+(?:[-’':][^\W_]+)*|\s+|.", re.S)
_NON_PROSE = tuple('|{}!=*#:;<') + ('[[Luokka:', '[[Tiedosto:', '[[Kuva:', '[[File:')


def is_language_fix(change):
    """Kertooko yhteenveto kielikorjauksesta (osion nimeä ei lasketa)?"""
    if 'mw-reverted' in change.get('tags', ()):
        return False
    if abs(change['newlen'] - change['oldlen']) >= MAX_BYTE_DELTA:
        return False
    return bool(_FIX_COMMENT.search(re.sub(r'/\*.*?\*/', '', change.get('comment', ''))))


def split_of(pageid):
    """Vakaa sivukohtainen jako: saman artikkelin lauseet eivät päädy molempiin osiin."""
    h = int(hashlib.sha256(str(pageid).encode()).hexdigest()[:8], 16)
    return 'dev' if h / 0x100000000 < DEV_SHARE else 'test'


def strip_wikitext(s):
    """Näkyvä teksti. Tuntematon rakenne jättää aukkomerkin, joka hylkää lauseen."""
    s = re.sub(r'<!--.*?-->', '', s)
    s = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', s)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r'\{\{[^{}]*\}\}', _HOLE, s)
    s = re.sub(r'\[\[(?:Tiedosto|Kuva|File|Image|Luokka):(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]', _HOLE, s)
    s = re.sub(r'\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]', r'\1', s)
    s = re.sub(r'\[https?://\S+ ([^\]]*)\]', r'\1', s)
    s = re.sub(r"'{2,}", '', s)
    s = re.sub(r'<[^>]*>', _HOLE, s)
    return html.unescape(s).replace('\u00a0', ' ').strip()


def _sentences(line):
    out = []
    start = 0
    for b in (*_sentence_bounds(line), len(line)):
        if line[start:b].strip():
            out.append(line[start:b].strip())
        start = b
    return out


def sentence_pairs(old, new):
    """Muuttuneet, yksi yhteen kohdistuvat virkkeet proosariveiltä."""
    a, b = old.split('\n'), new.split('\n')
    pairs = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != 'replace' or i2 - i1 != j2 - j1:
            continue
        for x, y in zip(a[i1:i2], b[j1:j2]):
            if x.lstrip().startswith(_NON_PROSE):
                continue
            sx, sy = _sentences(strip_wikitext(x)), _sentences(strip_wikitext(y))
            if len(sx) != len(sy):
                continue
            pairs += [
                (p, q) for p, q in zip(sx, sy)
                if p != q and 4 <= len(p.split()) <= 60
                and not _MARKUP.search(p) and not _MARKUP.search(q)
            ]
    return pairs


def _alnum(s):
    return ''.join(c for c in s if c.isalnum())


def _category(a, b, before, after, lex):
    """Korjauksen luokka tai None, jos muutos koskee sisältöä."""
    na, nb = _alnum(a), _alnum(b)
    if ''.join(filter(str.isdigit, na)) != ''.join(filter(str.isdigit, nb)):
        return None
    if na == nb:
        if na:
            joined = a.replace(' ', '').replace('-', '') == b.replace(' ', '').replace('-', '')
            return 'compound' if joined else 'punct'
        return 'comma' if set((a + b).replace(' ', '')) == {','} else 'punct'
    if na.lower() == nb.lower():
        return 'case'
    x, y = a.strip(), b.strip()
    if not y and x.isalpha() and x.lower() in (before.lower(), after.lower()):
        return 'repeat'
    if not x or not y or re.search(r'\s', x + y):
        return None
    same_lemma = lex.lemmas(x) & lex.lemmas(y)
    tx, ty = lex.tenses(x), lex.tenses(y)
    if same_lemma and tx and ty and not tx & ty:
        # Aikamuodon vaihto on tyyli- tai sisältövalinta, ei virheen korjaus.
        return None
    if (difflib.SequenceMatcher(None, x.lower(), y.lower()).ratio() < 0.7
            and not same_lemma):
        return None
    return 'form' if lex.spell(x) else 'spelling'


def extract_edits(source, target, lex):
    """Korjaukset lähdelauseen koodipisteinä; None, jos pari sisältää sisältömuutoksen."""
    a, b = _TOKEN.findall(source), _TOKEN.findall(target)
    offs = [0]
    for t in a:
        offs.append(offs[-1] + len(t))
    edits = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        frag, repl = ''.join(a[i1:i2]), ''.join(b[j1:j2])
        words_before = [t for t in a[:i1] if t[0].isalnum()]
        words_after = [t for t in a[i2:] if t[0].isalnum()]
        cat = _category(frag, repl, words_before[-1] if words_before else '',
                        words_after[0] if words_after else '', lex)
        if cat is None:
            return None
        edits.append({'start': offs[i1], 'end': offs[i2], 'replacement': repl, 'category': cat})
    return edits


class VoikkoLex:
    def __init__(self):
        from punakyna.backend_voikko import get_voikko
        self._v = get_voikko()

    def spell(self, word):
        return self._v.spell(word)

    def lemmas(self, word):
        return {a['BASEFORM'] for a in self._v.analyze(word) if a.get('BASEFORM')}

    def tenses(self, word):
        return {a['TENSE'] for a in self._v.analyze(word) if a.get('TENSE')}


def wiki_api(**params):
    """GET-kutsu, joka noudattaa palvelimen Retry-After- ja maxlag-pyyntöjä."""
    params.update(format='json', formatversion=2, maxlag=5)
    req = urllib.request.Request(API_URL + '?' + urllib.parse.urlencode(params),
                                 headers={'User-Agent': USER_AGENT})
    for _ in range(6):
        time.sleep(1)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            retry = e.headers.get('Retry-After') or ''
            time.sleep(min(int(retry) if retry.isdigit() else 15, 120))
            continue
        if data.get('error', {}).get('code') == 'maxlag':
            time.sleep(5)
            continue
        if 'error' in data:
            raise RuntimeError(data['error'])
        return data
    raise RuntimeError('Wikipedian rajapinta ei vastannut uudelleenyrityksistä huolimatta')


def _fetch_changes(api, max_batches):
    changes, cont = [], {}
    for _ in range(max_batches):
        data = api(action='query', list='recentchanges', rcnamespace=0, rctype='edit', rcshow='!bot',
                   rcprop='title|ids|comment|sizes|timestamp|tags', rclimit=500, **cont)
        changes += [c for c in data['query']['recentchanges'] if is_language_fix(c)]
        if 'continue' not in data:
            break
        cont = {'rccontinue': data['continue']['rccontinue']}
    return changes


def _fetch_texts(api, revids):
    texts = {}
    for i in range(0, len(revids), 20):
        todo = set(revids[i:i + 20])
        while todo:
            data = api(action='query', prop='revisions', rvprop='ids|content', rvslots='main',
                       revids='|'.join(map(str, sorted(todo))))
            got = {r['revid']: r['slots']['main'].get('content', '')
                   for p in data['query'].get('pages', ()) for r in p.get('revisions', ())}
            # Suuri vastaus katkeaa kesken: pyydä puuttuvat uudelleen, kunnes mitään ei enää tule.
            if not got.keys() & todo:
                break
            texts.update(got)
            todo -= got.keys()
    return texts


def build_corpus(api, lex, max_batches=100, log=lambda msg: None):
    changes = _fetch_changes(api, max_batches)
    log(f'kielikorjausmuokkauksia: {len(changes)}')
    texts = _fetch_texts(api, sorted({r for c in changes for r in (c['old_revid'], c['revid'])}))
    log(f'versioita haettu: {len(texts)}')
    rows, seen = [], set()
    rejected = 0
    for c in changes:
        if c['old_revid'] not in texts or c['revid'] not in texts:
            continue
        for source, target in sentence_pairs(texts[c['old_revid']], texts[c['revid']]):
            if source in seen:
                continue
            seen.add(source)
            edits = extract_edits(source, target, lex)
            if not edits:
                rejected += 1
                continue
            rows.append({
                'pageid': c['pageid'], 'title': c['title'], 'revid': c['revid'],
                'timestamp': c['timestamp'], 'license': LICENSE,
                'url': f'https://fi.wikipedia.org/w/index.php?diff={c["revid"]}',
                'split': split_of(c['pageid']), 'source': source, 'target': target, 'edits': edits,
            })
    log(f'lausepareja: {len(rows)}, sisältömuutoksina hylätty: {rejected}')
    return rows


def default_dir():
    base = os.environ.get('PUNAKYNA_DATA')
    root = Path(base).expanduser() if base else Path.home() / '.cache' / 'punakyna'
    return root / 'wikiedits'


def write_corpus(rows, out_dir, meta):
    out_dir = Path(out_dir).expanduser()
    if _inside_git_repo(out_dir):
        raise ValueError(f'Kieltäydytään kirjoittamasta Wikipedia-aineistoa git-repositorion sisään: {out_dir}')
    body = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows)
    meta = dict(meta, license=LICENSE, pairs=len(rows), sha256=hashlib.sha256(body.encode()).hexdigest())
    _atomic_write_text(out_dir / 'corpus.jsonl', body)
    _atomic_write_text(out_dir / 'metadata.json', json.dumps(meta, ensure_ascii=False, indent=2) + '\n')
    _atomic_write_text(out_dir / 'ATTRIBUTION.txt',
                       'Suomenkielisen Wikipedian tekijät, CC BY-SA 4.0. '
                       'Lähdeversio jokaisessa tietueessa (title, revid, url).\n')
    return meta


def main(argv=None):
    p = argparse.ArgumentParser(description='Kokoa aitojen kielikorjausten aineisto Wikipedian muokkauksista.')
    p.add_argument('--out-dir', default=None, help='Kohdehakemisto git-repon ulkopuolella')
    p.add_argument('--max-batches', type=int, default=100, help='Enintään näin monta 500 muokkauksen erää')
    args = p.parse_args(argv)
    out_dir = Path(args.out_dir) if args.out_dir else default_dir()
    rows = build_corpus(wiki_api, VoikkoLex(), args.max_batches, log=lambda m: print(m, file=sys.stderr))
    if not rows:
        print('Virhe: yhtään lauseparia ei löytynyt, aineistoa ei kirjoitettu.', file=sys.stderr)
        return 1
    stamps = [r['timestamp'] for r in rows]
    cats = Counter(f'{r["split"]}/{e["category"]}' for r in rows for e in r['edits'])
    meta = write_corpus(rows, out_dir, {
        'source': API_URL, 'oldest': min(stamps), 'newest': max(stamps),
        'splits': dict(Counter(r['split'] for r in rows)), 'edits': dict(sorted(cats.items()))})
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
