"""Packs de lexique (vocabulaire spécialisé par domaine) dans les langues ajoutées au logiciel : mêmes packs et mêmes colonnes que pour
les six langues de base (tools/terminology/build_packs.py du logiciel).

Point de départ : les termes anglais des packs publiés, avec leurs domaines et leurs traductions. Leur équivalent dans une nouvelle langue
vient de trois sources, et n'est gardé que si la source donne aussi, pour une langue de base, la même traduction que le pack (un
homonyme anglais n'y passe donc pas) :
  - IATE (Union européenne ; état de 2016) : nl sv pl ro cs el ;
  - Wikidata (CC0), titres d'un même sujet : toutes ;
  - Wiktionnaire anglais (CC BY-SA, kaikki.org) : tables de traduction, et mots dont la définition est ce terme.

Usage : python packs_lexique_langues.py <packs> <iate.parquet> <wb_items_per_site.sql.gz> <raw-wiktextract.jsonl.gz> <sortie>"""
import collections, glob, gzip, json, os, re, sys, unicodedata
import orjson
import opencc
import pyarrow.parquet as pq

BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
NEW = 'nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr'.split()
packs, iate, sites, wikt, out = sys.argv[1:6]
os.makedirs(out, exist_ok=True)
T2S = opencc.OpenCC('t2s').convert


def key(t):
    return re.sub(r'\s+', ' ', t.strip().lower().replace('’', "'").replace('‘', "'"))


def loose(t):
    """Pour comparer deux traductions : sans accents, tirets, article ni précision entre parenthèses."""
    t = re.sub(r'\s*\([^)]*\)', '', t.lower())
    t = ''.join(c for c in unicodedata.normalize('NFD', t) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", ' ', t).strip()


def clean(l, w):
    w = re.sub(r'\s*[(（][^)）]*[)）]', '', w.replace('\t', ' ').replace('|', '/').replace('_', ' ')).strip(' .,;:«»“”„"')
    if l in ('ar', 'he', 'fa'):
        w = ''.join(c for c in unicodedata.normalize('NFC', w) if not unicodedata.category(c) == 'Mn')
    if l == 'zh':
        w = T2S(w.split('/')[0].strip())
    if l in ('ru', 'uk'):
        w = w.replace('\u0301', '')
    if not w or len(w) > 60 or len(w.split()) > 6 or re.search(r'[\d\\()\[\]<>=%]', w) or not w[0].isalpha():
        return ''
    # Écriture attendue
    rng = {'ru': '\u0400-\u04ff', 'uk': '\u0400-\u04ff', 'el': '\u0370-\u03ff\u1f00-\u1fff', 'ar': '\u0600-\u06ff', 'fa': '\u0600-\u06ff',
           'he': '\u0590-\u05ff', 'zh': '\u3400-\u9fff', 'ja': '\u3040-\u30ff\u3400-\u9fff', 'ko': '\uac00-\ud7a3', 'th': '\u0e00-\u0e7f'}.get(l)
    return w if not rng or re.search(f'[{rng}]', w) else ''


def lower1(w):
    return w[0].lower() + w[1:] if len(w) > 1 and w[1:2].islower() else w


terms = {}  # clé anglaise -> [packs, domaines, {langue de base: [mots]}, définition, {langue de base: {mots comparables}}]
for f in sorted(glob.glob(f'{packs}/pack-*-en.tsv.gz')):
    pid = os.path.basename(f)[5:-10]
    for line in gzip.open(f, 'rt', encoding='utf-8'):
        c = line.rstrip('\n').split('\t')
        c += [''] * (9 - len(c))
        t = terms.setdefault(c[0], [set(), set(), {}, ''])
        t[0].add(pid)
        t[1].update(d for d in c[1].split('|') if d)
        for k, l in enumerate(BASE):
            if c[2 + k] and l != 'en':
                t[2].setdefault(l, c[2 + k].split('|'))
        t[3] = t[3] or c[8]
LOOSE = {k: {(l, loose(w)) for l, ws in t[2].items() for w in ws} for k, t in terms.items()}
print('TERMES', len(terms), flush=True)
found = collections.defaultdict(lambda: collections.defaultdict(list))  # clé -> langue -> [mots]
count = collections.Counter()


def add(src, k, l, w, low=False):
    w = clean(l, lower1(w) if low else w)
    if not w:
        return
    ws = found[k][l]
    if len(ws) < 4 and all(key(x) != key(w) for x in ws):
        ws.append(w)
        count[src, l] += 1


# --- IATE
want = set(BASE) | set(NEW)
cur = collections.defaultdict(lambda: collections.defaultdict(list))
for b in pq.ParquetFile(iate).iter_batches(500000):
    d = b.to_pydict()
    for i, l, t, ty, r in zip(d['term_id'], d['lang'], d['term'], d['term_type'], d['reliability']):
        if l in want and t and (r or 0) >= 3 and ty in (None, 'fullForm', 'phraseologicalUnit', 'variant') and len(t) < 80:
            cur[i][l].append((-(r or 0), t))
for c in cur.values():
    if 'en' not in c or not any(l in c for l in NEW):
        continue
    here = {(l, loose(t)) for l in BASE[1:] for _, t in c.get(l, ())}
    for _, e in c['en']:
        k = key(e)
        if k in terms and here & LOOSE[k]:
            for l in NEW:
                for _, t in sorted(c.get(l, ()), key=lambda x: x[0])[:3]:
                    add('iate', k, l, t)
del cur
print('IATE', dict(count), flush=True)

# --- Wikidata : deux lectures (les sujets dont le titre anglais est un terme, puis leurs titres dans les autres langues)
def rows(langs):
    rx = re.compile(r"\((?:\d+),(\d+),'(" + '|'.join(langs) + r")wiki','((?:[^'\\]|\\.)*)'\)")
    with gzip.open(sites, 'rt', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            for m in rx.finditer(line):
                yield m.group(1), m.group(2), re.sub(r'\\(.)', r'\1', m.group(3))


items = {}
for q, _, t in rows(['en']):
    k = key(re.sub(r'\s*\([^)]*\)$', '', t.replace('_', ' ')))
    if k in terms:
        items[q] = k
print('SUJETS', len(items), flush=True)
got = collections.defaultdict(dict)
for q, l, t in rows(BASE[1:] + NEW):
    if q in items:
        got[q][l] = t
for q, c in got.items():
    k = items[q]
    if {(l, loose(c[l])) for l in BASE[1:] if l in c} & LOOSE[k]:
        for l in NEW:
            if l in c:
                add('wikidata', k, l, c[l], low=True)
del got, items

# --- Wiktionnaire anglais
RX = re.compile(rb'"lang_code":\s*"(' + '|'.join(['en', *NEW]).encode() + rb')"')
BAD = {'obsolete', 'archaic', 'rare', 'dated'}
with gzip.open(wikt, 'rb') as fh:
    for line in fh:
        if not RX.search(line):
            continue
        e = orjson.loads(line)
        l, w = e.get('lang_code'), e.get('word') or ''
        if l == 'en':
            k = key(w)
            if k not in terms:
                continue
            groups = collections.defaultdict(list)
            for t in [*(e.get('translations') or []), *[t for s in e.get('senses') or [] for t in s.get('translations') or []]]:
                c = {'cmn': 'zh'}.get(t.get('lang_code') or t.get('code'), t.get('lang_code') or t.get('code'))
                if t.get('word') and c in want and not BAD & set(t.get('tags') or ()):
                    groups[t.get('sense') or ''].append((c, t['word']))
            for g in groups.values():
                if {(c, loose(x)) for c, x in g if c in BASE} & LOOSE[k]:
                    for c, x in g:
                        if c in NEW:
                            add('wikt', k, c, x)
        elif l in NEW and e.get('pos') in ('noun', 'verb', 'adj'):
            for s in e.get('senses') or []:
                g = (s.get('glosses') or [''])[-1]
                if s.get('form_of') or s.get('alt_of') or BAD & set(s.get('tags') or ()) or len(g) > 80:
                    continue
                ps = [key(re.sub(r'^(?:an?|the|to) ', '', re.sub(r'\s*\([^)]*\)', '', p).strip())) for p in re.split(r'[,;]', g)]
                if len(ps) <= 3:
                    for p in ps:
                        # Un mot seul peut avoir un autre sens que celui du pack : seulement quand il est toute la définition
                        if p in terms and (' ' in p or (len(ps) == 1 and len(p) > 7)):
                            add('wikt-def', p, l, w)
for (s, l), n in sorted(count.items()):
    print('SOURCE', s, l, n)

# --- Écriture
info = collections.defaultdict(dict)
data = {l: collections.defaultdict(dict) for l in NEW}
for k, t in terms.items():
    for l, ws in found.get(k, {}).items():
        for w in ws:
            for p in t[0]:
                e = data[l][p].setdefault(key(w), [set(), collections.defaultdict(list), ''])
                e[0].update(t[1])
                for tl, xs in {'en': [k], **t[2]}.items():
                    for x in xs:
                        if len(e[1][tl]) < 4 and x not in e[1][tl]:
                            e[1][tl].append(x)
                e[2] = e[2] or t[3]
for l in NEW:
    for p, m in sorted(data[l].items()):
        name = f'pack-{p}-{l}.tsv.gz'
        with gzip.open(f'{out}/{name}', 'wt', encoding='utf-8', compresslevel=9) as fh:
            for k in sorted(m, key=lambda s: s.encode()):
                d, tr, de = m[k]
                fh.write('\t'.join([k, '|'.join(sorted(d)[:2]), *['|'.join(tr.get(b, [])) for b in BASE], de]) + '\n')
        info[p][l] = (len(m), os.path.getsize(f'{out}/{name}'))
    print('PACK', l, {p: len(m) for p, m in sorted(data[l].items())}, sum(info[p][l][1] for p in info if l in info[p]), flush=True)
    for p in ('meca-auto', 'informatique', 'maritime', 'medecine'):
        ks = sorted(data[l].get(p, {}))
        print('EXEMPLES', l, p, [(k, data[l][p][k][1]['en'][:2], data[l][p][k][1]['fr'][:1]) for k in ks[:: max(1, len(ks) // 10)]][:10])
json.dump(info, open(f'{out}/packs-langues.json', 'w'))
print('INFO', json.dumps(info, separators=(',', ':')))
