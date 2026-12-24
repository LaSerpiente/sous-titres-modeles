"""Trie une édition du Wiktionnaire (kaikki.org) par langue de pack : les mots de chaque nouvelle langue, et les mots des langues de
base traduits vers elle (tables de traduction, réduites à cette langue).

Usage : gzip -dc edition.jsonl.gz | LANGUES="nl ru pl" python tri_langues.py <édition> <sortie>"""
import gzip, os, re, sys
import orjson

ed, out = sys.argv[1], sys.argv[2]
NEW = os.environ['LANGUES'].split()
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
os.makedirs(out, exist_ok=True)
f = {l: gzip.open(f'{out}/{ed}-{l}.jsonl.gz', 'wb', 5) for l in NEW}
CODE = re.compile(rb'"(?:lang_code|code)":\s*"(' + '|'.join(NEW).encode() + rb')"')
KEEP = ('word', 'lang_code', 'pos', 'pos_title', 'senses', 'sounds', 'synonyms', 'antonyms', 'forms', 'tags', 'head_templates', 'categories')
n = {l: [0, 0] for l in NEW}
for line in sys.stdin.buffer:
    # L'édition d'une nouvelle langue décrit aussi les mots des langues de base (house : дом)
    if ed not in NEW and not CODE.search(line):
        continue
    try:
        e = orjson.loads(line)
    except ValueError:
        continue
    l = e.get('lang_code')
    if l in f or (ed in f and l in BASE):
        d = l if l in f else ed
        x = {k: e[k] for k in KEEP if e.get(k)}
        f[d].write(orjson.dumps(x) + b'\n')
        n[d][0] += 1
    if l == ed and ed in BASE:
        by = {}
        def take(ts, g):
            for t in ts or []:
                c = t.get('lang_code') or t.get('code')
                if c in f and t.get('word'):
                    by.setdefault(c, []).append({'lang_code': c, 'word': t['word'], 'sense': t.get('sense') or g or '', 'tags': t.get('tags') or []})
        take(e.get('translations'), None)
        for s in e.get('senses') or []:
            take(s.get('translations'), (s.get('glosses') or [''])[-1])
        for c, ts in by.items():
            f[c].write(orjson.dumps({'word': e.get('word'), 'lang_code': ed, 'pos': e.get('pos'), 'table': ts}) + b'\n')
            n[c][1] += 1
for l in NEW:
    f[l].close()
print('TRI', ed, {l: tuple(v) for l, v in n.items()}, flush=True)
