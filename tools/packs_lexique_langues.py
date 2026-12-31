"""Packs de lexique (vocabulaire spécialisé par domaine) dans les langues ajoutées au logiciel : mêmes packs et mêmes colonnes que pour
les six langues de base (tools/terminology/build_packs.py du logiciel).

Point de départ : les termes anglais des packs publiés, avec leurs domaines et leurs traductions. Leur équivalent dans une nouvelle langue
vient de trois sources, et n'est gardé que si la source donne aussi, pour une langue de base, la même traduction que le pack (un
homonyme anglais n'y passe donc pas) :
  - IATE (Union européenne ; export du 26/12/2026, 3 et 4 étoiles, sans les termes obsolètes ni déconseillés) : nl sv pl ro cs el ; les douze autres
    langues de l'Union (danois, finnois, hongrois…) ne servent qu'à reconnaître un sujet dans les autres sources ;
  - Wikidata (CC0), titres d'un même sujet : toutes ; le sujet se trouve aussi par les autres noms de l'article (redirections de Wikipédia) ;
  - EuroVoc (Office des publications de l'UE, réutilisation libre) : nl sv pl ro cs el ;
  - AGROVOC (FAO, CC BY 4.0) : ar ru zh seulement, les autres langues appartiennent à leurs auteurs ;
  - JMdict (EDRDG, CC BY-SA 4.0) : ja ;
  - Wiktionnaire anglais (CC BY-SA, kaikki.org) : tables de traduction, et mots dont la définition est ce terme.

Usage : python packs_lexique_langues.py <packs> <iate.parquet> <wb_items_per_site.sql.gz> <raw-wiktextract.jsonl.gz> <sortie> [<dossier des ajouts>]"""
import random, collections, glob, gzip, json, os, re, sys, unicodedata
import orjson
import opencc
import pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from retraits import RETRAITS

BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
NEW = 'nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
PONT = 'da fi ga lt sl mt sk hu et bg lv hr'.split()  # langues de l'Union qui aident aussi à reconnaître un sujet
packs, iate, sites, wikt, out = sys.argv[1:6]
plus = sys.argv[6] if len(sys.argv) > 6 else ''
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
    if l in ('ru', 'uk', 'bg'):
        w = w.replace('\u0301', '')
    if not w or len(w) > 60 or len(w.split()) > 6 or re.search(r'[\d\\()\[\]<>=%]', w) or not w[0].isalpha():
        return ''
    # Écriture attendue
    rng = {'ru': '\u0400-\u04ff', 'uk': '\u0400-\u04ff', 'bg': '\u0400-\u04ff', 'el': '\u0370-\u03ff\u1f00-\u1fff', 'ar': '\u0600-\u06ff', 'fa': '\u0600-\u06ff',
           'he': '\u0590-\u05ff', 'zh': '\u3400-\u9fff', 'ja': '\u3040-\u30ff\u3400-\u9fff', 'ko': '\uac00-\ud7a3', 'th': '\u0e00-\u0e7f', 'hi': '\u0900-\u097f'}.get(l)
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
    if RETRAITS.get(l, {}).get(key(w)) == k:
        return
    # Un titre anglais gardé tel quel n'apprend rien
    if ' ' in w and key(w) == k:
        return
    ws = found[k][l]
    if len(ws) < 4 and all(key(x) != key(w) for x in ws):
        ws.append(w)
        count[src, l] += 1


# --- IATE
want = set(BASE) | set(NEW) | set(PONT)
IATE_NEW = [l for l in NEW if l in 'nl sv pl ro cs el fi hr bg hu da sk sl et lv lt'.split()]


def concepts(path):
    c = collections.defaultdict(list)
    for line in gzip.open(path, 'rt', encoding='utf-8'):
        a = line.rstrip('\n').split('\t')
        if a[0] == '#':
            if c:
                yield c
            c = collections.defaultdict(list)
        elif a[0] in want and a[1][0] in 'fvp' and len(a[2]) < 80:
            # Quatre étoiles d'abord, puis le terme préféré
            m = re.search(r'([-ap])(\d+)$', a[1])
            c[a[0]].append((-int(m[2]), 'pa-'.index(m[1]), a[2]))
    yield c


now, pont = set(), collections.defaultdict(set)
for c in concepts(f'{iate}/iate-2026-12-26.tsv.gz'):
    if 'en' not in c:
        continue
    here = {(l, loose(t)) for l in BASE[1:] for *_, t in c.get(l, ())}
    for *_, e in c['en']:
        k = key(e)
        if k not in terms:
            continue
        for l in IATE_NEW:
            now.update((k, l, loose(t)) for *_, t in c.get(l, ()))
        if here & LOOSE[k]:
            for l in IATE_NEW:
                for *_, t in sorted(c.get(l, ()))[:3]:
                    add('iate', k, l, t)
            # Un nom identique à l'anglais ne prouve rien
            for l in PONT:
                pont[k].update((l, x) for x in (loose(t) for *_, t in c.get(l, ())) if len(x) > 2 and x != loose(k))
print('IATE', dict(count), 'PONT', len(pont), flush=True)
# État de 2016 : ce que l'export d'aujourd'hui n'a plus est gardé, et signalé (le professeur décide)
cur, left = collections.defaultdict(lambda: collections.defaultdict(list)), []
for b in pq.ParquetFile(f'{iate}/iate.parquet').iter_batches(500000):
    d = b.to_pydict()
    for i, l, t, ty, r in zip(d['term_id'], d['lang'], d['term'], d['term_type'], d['reliability']):
        if l in want and t and (r or 0) >= 3 and ty in (None, 'fullForm', 'phraseologicalUnit', 'variant') and len(t) < 80:
            cur[i][l].append((-(r or 0), t))
for c in cur.values():
    if 'en' not in c or not any(l in c for l in IATE_NEW):
        continue
    here = {(l, loose(t)) for l in BASE[1:] for _, t in c.get(l, ())}
    for _, e in c['en']:
        k = key(e)
        if k in terms and here & LOOSE[k]:
            for l in IATE_NEW:
                for _, t in sorted(c.get(l, ()), key=lambda x: x[0])[:3]:
                    if clean(l, t) and (k, l, loose(t)) not in now:
                        left.append((k, l, t, ' | '.join(found[k][l])))
                    add('iate-2016', k, l, t)
del cur
with open(f'{out}/iate-2016-restes.tsv', 'w', encoding='utf-8') as fh:
    fh.writelines('\t'.join(x) + '\n' for x in sorted(set(left)))
print('RESTES 2016', len(set(left)), collections.Counter(x[1] for x in set(left)), 'sans autre traduction', sum(not x[3] for x in set(left)), flush=True)
random.seed(2)
for x in random.sample(sorted(set(left)), min(40, len(set(left)))):
    print('RESTE', x)
for k, v in pont.items():
    LOOSE[k] = LOOSE[k] | v

# --- Wikidata : deux lectures (les sujets dont le titre anglais est un terme, puis leurs titres dans les autres langues)
def rows(langs):
    rx = re.compile(r"\((?:\d+),(\d+),'(" + '|'.join(langs) + r")wiki','((?:[^'\\]|\\.)*)'\)")
    with gzip.open(sites, 'rt', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            for m in rx.finditer(line):
                yield m.group(1), m.group(2), re.sub(r'\\(.)', r'\1', m.group(3))


def unq(t):
    return re.sub(r'\\(.)', r'\1', t).replace('_', ' ')


def redirects(l, keep):
    """Les autres noms des articles de Wikipédia en [l] que [keep] retient : article -> {nom retenu}. Un renvoi vers une section d'un article
    est un autre sujet : écarté."""
    names, rx = {}, re.compile(r"\((\d+),0,'((?:[^'\\]|\\.)*)',1,")
    with gzip.open(f'{plus}/{l}-page.sql.gz', 'rt', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            for m in rx.finditer(line):
                n = keep(unq(m.group(2)))
                if n:
                    names[int(m.group(1))] = n
    to, rx = collections.defaultdict(set), re.compile(r"\((\d+),0,'((?:[^'\\]|\\.)*)',(?:NULL|''),(?:NULL|'')\)")
    with gzip.open(f'{plus}/{l}-redirect.sql.gz', 'rt', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            for m in rx.finditer(line):
                n = names.get(int(m.group(1)))
                if n:
                    to[unq(m.group(2))].add(n)
    print('REDIRECTIONS', l, len(names), len(to), flush=True)
    return to


bare = lambda t: re.sub(r'\s*\([^)]*\)$', '', t)
also = {}
if plus:
    keyed = lambda t: (lambda k: k if k in terms else '')(key(bare(t)))
    also['en'] = redirects('en', keyed)
    for l in BASE[1:]:
        want_l = {x for v in LOOSE.values() for (a, x) in v if a == l}
        also[l] = redirects(l, lambda t: (lambda x: x if x in want_l else '')(loose(t)))
items = {}
for q, _, t in rows(['en']):
    t = t.replace('_', ' ')
    ks = {k for k in [key(bare(t))] if k in terms} | (also['en'].get(t, set()) if also else set())
    if ks:
        items[q] = ks
print('SUJETS', len(items), flush=True)
got = collections.defaultdict(dict)
for q, l, t in rows(list(dict.fromkeys(BASE[1:] + NEW + PONT))):
    if q in items:
        got[q][l] = t.replace('_', ' ')
for q, c in got.items():
    names = {(l, loose(c[l])) for l in BASE[1:] + PONT if l in c}
    for l in BASE[1:]:
        if also and l in c:
            names |= {(l, x) for x in also[l].get(c[l], ())}
    for k in items[q]:
        if names & LOOSE[k]:
            for l in NEW:
                if l in c:
                    add('wikidata', k, l, c[l], low=True)
del got, items, also


# --- Thésaurus : un sujet, ses noms dans chaque langue
def themes(src, concepts, langs, bases):
    for c in concepts.values():
        ks = {key(e) for e in c.get('en', ())} & terms.keys()
        here = {(l, loose(t)) for l in bases for t in c.get(l, ())}
        for k in ks:
            if here & LOOSE[k]:
                for l in langs:
                    for t in c.get(l, ())[:3]:
                        add(src, k, l, t, low=True)


if plus:
    import csv, glob as g2, xml.etree.ElementTree as ET
    ev = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in g2.glob(f'{plus}/eurovoc-*.csv'):
        l = f[-6:-4]
        for r in list(csv.reader(open(f, encoding='utf-8')))[1:]:
            ev[r[0]][l].append(r[1])
    themes('eurovoc', ev, 'nl sv pl ro cs el fi hr bg hu da sk sl et lv lt'.split(), BASE[1:])
    print('EUROVOC', len(ev), flush=True)
    ag = collections.defaultdict(lambda: collections.defaultdict(list))
    lab, rx = {}, re.compile(r'<([^>]+)> <http://www\.w3\.org/2008/05/skos-xl#(prefLabel|altLabel|literalForm)> (?:<([^>]+)>|"((?:[^"\\]|\\.)*)"@(en|fr|es|ar|ru|zh)\b)')
    links = []
    for line in open(f'{plus}/agrovoc.nt', encoding='utf-8'):
        m = rx.match(line)
        if not m:
            continue
        if m.group(2) == 'literalForm':
            if m.group(5):
                lab[m.group(1)] = (m.group(5), json.loads(f'"{m.group(4)}"') if '\\' in m.group(4) else m.group(4))
        elif m.group(3):
            links.append((m.group(1), m.group(2), m.group(3)))
    for c, k, x in links:
        if x in lab:
            l, t = lab[x]
            ag[c][l].insert(0, t) if k == 'prefLabel' else ag[c][l].append(t)
    # La FAO n'a les droits que sur ses six langues : ni l'allemand, ni l'italien, ni le portugais ne servent, même à vérifier
    themes('agrovoc', ag, ['ar', 'ru', 'zh'], ['fr', 'es'])
    print('AGROVOC', len(ag), flush=True)
    LG = {'eng': 'en', 'fre': 'fr', 'ger': 'de', 'spa': 'es'}
    n = 0
    for _, e in ET.iterparse(gzip.open(f'{plus}/JMdict.gz')):
        if e.tag != 'entry':
            continue
        w = e.findtext('k_ele/keb') or e.findtext('r_ele/reb')
        by = collections.defaultdict(list)
        for s_ in e.iter('sense'):
            field = s_.find('field') is not None
            for x in s_.iter('gloss'):
                l = LG.get(x.get('{http://www.w3.org/XML/1998/namespace}lang', 'eng'))
                if l and x.text:
                    by[l].append((re.sub(r'\s*\([^)]*\)', '', x.text).strip(), field))
        here = {(l, loose(y)) for l in ('fr', 'de', 'es') for t, _ in by[l] for y in re.split(r'[;,]', t)}
        for t, field in by['en']:
            k = key(re.sub(r'^(?:an?|the|to) ', '', t))
            # Un terme de plusieurs mots marqué d'un domaine technique ne prête pas à confusion
            if k in terms and (here & LOOSE[k] or (field and ' ' in k)):
                add('jmdict', k, 'ja', w)
                n += 1
        e.clear()
    print('JMDICT', n, flush=True)

# --- Wiktionnaire anglais
RX = re.compile(rb'"lang_code":\s*"(' + '|'.join(['en', 'nb', *NEW]).encode() + rb')"')
BAD = {'obsolete', 'archaic', 'rare', 'dated'}
with gzip.open(wikt, 'rb') as fh:
    for line in fh:
        if not RX.search(line):
            continue
        e = orjson.loads(line)
        l, w = {'nb': 'no'}.get(e.get('lang_code'), e.get('lang_code')), e.get('word') or ''
        if l == 'en':
            k = key(w)
            if k not in terms:
                continue
            groups = collections.defaultdict(list)
            for t in [*(e.get('translations') or []), *[t for s in e.get('senses') or [] for t in s.get('translations') or []]]:
                c = {'cmn': 'zh', 'nb': 'no'}.get(t.get('lang_code') or t.get('code'), t.get('lang_code') or t.get('code'))
                if t.get('word') and c in want and not BAD & set(t.get('tags') or ()):
                    groups[t.get('sense') or ''].append((c, t['word']))
            for g in groups.values():
                if {(c, loose(x)) for c, x in g if c in BASE or c in PONT} & LOOSE[k]:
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
