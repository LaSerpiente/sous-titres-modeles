"""Dictionnaires complets : tous les mots (hors formes fléchies) qu'une édition du Wiktionnaire décrit, pour les vingt-trois langues du logiciel, et
les mots que ses tables de traduction donnent dans ces langues.

Usage : gzip -dc edition.jsonl.gz | python tri_tout.py <édition> <sortie>
Sorties : <sortie>/<édition>-<langue>.jsonl.gz (articles au format .wkp de export_wikt_pack.py), <sortie>/t-<édition>-<langue>.jsonl.gz ([mot, nature,
mot de l'édition, sens]), <sortie>/f-<édition>-<langue>.txt.gz (« forme<TAB>mot »)."""
import gzip, os, re, sys
import orjson

from export_wikt_pack import examples_of, gloss_of, nu, norm

ed, out = sys.argv[1], sys.argv[2]
L23 = 'en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
SKIP = {'character', 'symbol', 'punct', 'romanization', 'prefix', 'suffix', 'infix', 'interfix', 'affix', 'letter', 'syllable', 'circumfix', 'combining_form', 'root'}
WORD = re.compile(r"[^\W\d_]")
ALIAS = {'cmn': 'zh', 'arb': 'ar', 'pes': 'fa', 'heb': 'he', 'sh': 'hr', 'hbs': 'hr', 'nb': 'no', 'lvs': 'lv', 'ekk': 'et'}
CODE = re.compile(rb'"(?:lang_code|code)":\s*"(' + '|'.join([*L23, *ALIAS]).encode() + rb')"')
# Serbo-croate : pas l'écriture cyrillique, ni les formes propres au serbe (« mleko », où le croate écrit « mlijeko »)
EKAV = re.compile(r'ekavian|serbia\b|serbian|ékavien|bosnia', re.I)


def serbe(w, x):
    return bool(re.search('[\u0400-\u04ff]', w)) or any(EKAV.search(str(t)) for k in ('tags', 'raw_tags') for t in x.get(k) or [])
os.makedirs(out, exist_ok=True)
g = lambda n: gzip.open(f'{out}/{n}', 'wb', 5)  # noqa: E731
if os.environ.get('SEULES'): L23 = os.environ['SEULES'].split()
A = {l: g(f'{ed}-{l}.jsonl.gz') for l in L23}; T = {l: g(f't-{ed}-{l}.jsonl.gz') for l in L23}; F = {l: g(f'f-{ed}-{l}.txt.gz') for l in L23}
n = {l: [0, 0, 0] for l in L23}


def take(ts, e, gl):
    for t in ts or []:
        c = t.get('lang_code') or t.get('code'); c = ALIAS.get(c, c); w = nu(t.get('word') or '').strip()
        if c not in T or c == ed or not w or len(w) > 40 or len(w.split(' ')) > 4 or not WORD.search(w) or re.search(r'[,;/()\[\]:]', w): continue
        if c == 'hr' and serbe(w, t): continue
        T[c].write(orjson.dumps([w, e.get('pos') or '', e['word'], re.sub(r'\s+', ' ', t.get('sense') or gl or '')[:120]]) + b'\n'); n[c][1] += 1


for line in sys.stdin.buffer:
    if not CODE.search(line): continue
    try: e = orjson.loads(line)
    except ValueError: continue
    l = e.get('lang_code'); l = ALIAS.get(l, l)
    w = nu(e.get('word') or '').strip()
    if not w: continue
    if l == ed and e.get('word'):
        take(e.get('translations'), e, None)
        for s in e.get('senses') or []: take(s.get('translations'), e, (s.get('glosses') or [''])[-1])
    if l == 'hr' and serbe(w, e): continue
    if l not in A or e.get('pos') in SKIP or not WORD.search(w) or len(w) > 60: continue
    ss = []
    for s in e.get('senses') or []:
        x, d = gloss_of(s)
        fo = s.get('form_of') or []
        b = nu(fo[0].get('word') or '') if fo and isinstance(fo[0], dict) else ''
        if b:
            if norm(b) != norm(w): F[l].write(f'{w}\t{b}\n'.encode()); n[l][2] += 1
            continue
        if not x or l == 'hr' and serbe('', s): continue
        ao = s.get('alt_of') or []
        ss.append([x, d, nu(ao[0].get('word') or '') if ao and isinstance(ao[0], dict) else '', examples_of(s)[:2]])
        if len(ss) >= 25: break
    if not ss: continue
    art = {'w': w, 'p': e.get('pos') or '', 's': ss}
    if e.get('pos_title'): art['t'] = e['pos_title']
    i = [y['ipa'] for y in e.get('sounds') or [] if y.get('ipa')][:2]
    if i: art['i'] = i
    A[l].write(orjson.dumps(art) + b'\n'); n[l][0] += 1
for x in (A, T, F):
    for f in x.values(): f.close()
print('TOUT', ed, {l: tuple(v) for l, v in n.items()}, flush=True)
