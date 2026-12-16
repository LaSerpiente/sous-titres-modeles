"""Équivalences de sens entre les six langues du logiciel (en, fr, es, it, de, pt), tirées de Wikidata (CC0) :

1. les lexèmes de Wikidata : deux sens de deux langues sont équivalents s'ils renvoient au même élément (P5137,
   « élément pour ce sens ») ou si l'un est la traduction de l'autre (P5972) ;
2. les métiers de Wikidata (éléments « occupation » et « profession ») : leur nom dans chaque langue, ses autres noms
   et sa forme féminine (P2521).

Sortie : senses.json.gz, une liste de groupes {"id", "cat", "occ", "w": {langue: [mots]}, "a": {langue: [autres noms]},
"l": {langue: [noms et formes féminines des éléments de métiers]},
"g": {langue: définition}},
chaque groupe étant un même sens dans plusieurs langues (au moins deux).

Usage : python3 export_senses.py <latest-lexemes.json.gz> <sortie>
"""
import collections
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

LANGS = ['en', 'fr', 'es', 'it', 'de', 'pt']
LANG_Q = {'Q1860': 'en', 'Q150': 'fr', 'Q1321': 'es', 'Q652': 'it', 'Q188': 'de', 'Q5146': 'pt'}
CAT_Q = {'Q1084': 'n', 'Q24905': 'v', 'Q34698': 'a', 'Q380057': 'r', 'Q147276': 'p'}
UA = {'User-Agent': 'SousTitresInteractifs-sens/1.0 (https://github.com/LaSerpiente/sous-titres-modeles)',
      'Accept': 'application/sparql-results+json'}


def sparql(q, tries=4):
    url = 'https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': q, 'format': 'json'})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                return json.load(r)['results']['bindings']
        except Exception as e:  # noqa: BLE001
            print('  SPARQL :', e, flush=True)
            time.sleep(20 * (k + 1))
    return []


def qid(uri):
    return uri.rsplit('/', 1)[-1]


class Union:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def claim_values(claims, prop):
    out = []
    for c in claims.get(prop, []) or []:
        dv = (c.get('mainsnak') or {}).get('datavalue') or {}
        v = dv.get('value')
        if isinstance(v, dict) and 'id' in v:
            out.append(v['id'])
    return out


def lexemes(path):
    """Sens des lexèmes des six langues : id du sens -> (langue, lemme, nature, définition, éléments, traductions)."""
    senses = {}
    n = 0
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        for line in f:
            line = line.strip().rstrip(',')
            if not line.startswith('{'):
                continue
            n += 1
            try:
                e = json.loads(line)
            except ValueError:
                continue
            lang = LANG_Q.get(e.get('language'))
            if not lang:
                continue
            lem = (e.get('lemmas') or {}).get(lang) or next(iter((e.get('lemmas') or {}).values()), None)
            if not lem:
                continue
            word = lem.get('value', '').strip()
            cat = CAT_Q.get(e.get('lexicalCategory'), '')
            for s in e.get('senses') or []:
                cl = s.get('claims') or {}
                items = claim_values(cl, 'P5137')
                trs = claim_values(cl, 'P5972')
                gl = (s.get('glosses') or {}).get(lang, {}).get('value', '') or \
                    (s.get('glosses') or {}).get('en', {}).get('value', '')
                if items or trs:
                    senses[s['id']] = (lang, word, cat, gl[:200], items, trs)
            if n % 200000 == 0:
                print('  lexèmes lus', n, '; sens retenus', len(senses), flush=True)
    print('lexèmes', n, '; sens reliés', len(senses), flush=True)
    return senses


def occupations():
    """Métiers de Wikidata : élément -> {langue: [noms]} (nom, autres noms, forme féminine)."""
    occ = collections.defaultdict(lambda: collections.defaultdict(list))
    alt = collections.defaultdict(lambda: collections.defaultdict(list))
    langs = ', '.join(f'"{l}"' for l in LANGS)
    for cls in ('Q12737077', 'Q28640'):
        for rel in ('P31', 'P279'):
            for pred, tag in (('rdfs:label', 'nom'), ('skos:altLabel', 'autre'), ('wdt:P2521', 'féminin')):
                q = (f'SELECT ?item ?l WHERE {{ ?item wdt:{rel} wd:{cls} . ?item {pred} ?l . '
                     f'FILTER(LANG(?l) IN ({langs})) }}')
                rows = sparql(q)
                for r in rows:
                    l = r['l'].get('xml:lang')
                    v = r['l']['value'].strip()
                    it = qid(r['item']['value'])
                    d = alt if tag == 'autre' else occ
                    if l in LANGS and v and len(v) <= 60 and v not in d[it][l]:
                        d[it][l].append(v)
                print(f'métiers {cls} {rel} {tag} :', len(rows), flush=True)
                time.sleep(2)
    print('éléments de métiers', len(occ), flush=True)
    return occ, alt


def main():
    path, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    senses = lexemes(path)
    u = Union()
    for sid, (lang, word, cat, gl, items, trs) in senses.items():
        u.find(sid)
        for it in items:
            u.join(sid, it)
        for t in trs:
            if t in senses:
                u.join(sid, t)
    occ, alt = occupations()
    for it in occ:
        u.find(it)
    groups = collections.defaultdict(lambda: {'w': collections.defaultdict(list), 'a': collections.defaultdict(list),
                                             'l': collections.defaultdict(list), 'g': {}, 'cat': '', 'occ': False, 'items': set()})
    for sid, (lang, word, cat, gl, items, trs) in senses.items():
        g = groups[u.find(sid)]
        if word not in g['w'][lang]:
            g['w'][lang].append(word)
        if gl and lang not in g['g']:
            g['g'][lang] = gl
        g['cat'] = g['cat'] or cat
        g['items'].update(items)
    for it, by in occ.items():
        g = groups[u.find(it)]
        g['occ'] = True
        g['cat'] = g['cat'] or 'n'
        g['items'].add(it)
        for l, ws in by.items():
            for w in ws:
                if w not in g['w'][l]:
                    g['w'][l].append(w)
                if w not in g['l'][l]:
                    g['l'][l].append(w)
        # Autres noms (alias) : pour confirmer une traduction, pas pour en proposer une
        for l, ws in alt.get(it, {}).items():
            for w in ws:
                if w not in g['w'][l] and w not in g['a'][l]:
                    g['a'][l].append(w)
    res = []
    for root, g in groups.items():
        if len(g['w']) < 2:
            continue
        res.append({'id': sorted(g['items'])[0] if g['items'] else root, 'cat': g['cat'], 'occ': g['occ'],
                    'w': {l: v for l, v in g['w'].items()}, 'a': {l: v for l, v in g['a'].items() if v},
                    'l': {l: v for l, v in g['l'].items() if v}, 'g': g['g']})
    with gzip.open(os.path.join(out, 'senses.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    c = collections.Counter(len(r['w']) for r in res)
    print('groupes de sens', len(res), '; dont métiers', sum(r['occ'] for r in res), '; par nombre de langues', dict(c),
          '; taille', os.path.getsize(os.path.join(out, 'senses.json.gz')), flush=True)


main()
