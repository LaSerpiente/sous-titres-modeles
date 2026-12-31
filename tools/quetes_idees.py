"""Word Quest, première étape : les sens du Wiktionnaire anglais (kaikki.org, CC BY-SA 4.0) traduits dans au moins quatre langues, avec leurs domaines et
leurs traductions rangées par sens. python quetes_idees.py raw-wiktextract-data.jsonl.gz idees.jsonl.gz"""
import collections, gzip, json, sys
import orjson
L = set('fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split())
CODE = {'nb': 'no', 'cmn': 'zh', 'sh': 'hr', 'prs': 'fa'}
MAUVAIS = {'obsolete', 'archaic', 'rare', 'vulgar', 'slang', 'offensive', 'derogatory', 'dated', 'historical', 'misspelling', 'form-of', 'alt-of', 'abbreviation', 'dialectal', 'nonstandard', 'humorous', 'euphemistic', 'proscribed', 'figuratively'}
T, C, n = collections.Counter(), collections.Counter(), 0
with gzip.open(sys.argv[2], 'wt', encoding='utf-8') as out:
    for x in gzip.open(sys.argv[1]):
        if b'"lang_code": "en"' not in x or b'"translations"' not in x: continue
        e = orjson.loads(x)
        if e.get('lang_code') != 'en' or e.get('pos') not in ('noun', 'verb'): continue
        tr = collections.defaultdict(lambda: collections.defaultdict(list))
        def ajoute(l, sens):
            for t in l or []:
                c = t.get('lang_code') or t.get('code') or ''; c = CODE.get(c, c); w = t.get('word') or ''
                if c in L and w and not MAUVAIS & set(t.get('tags') or []) and len(tr[t.get('sense') or sens][c]) < 4: tr[t.get('sense') or sens][c].append(w)
        ajoute(e.get('translations'), '')
        S = []
        for s in e.get('senses') or []:
            g = s.get('glosses') or []; ajoute(s.get('translations'), g[-1] if g else '')
            if not g: continue
            cats = [c if isinstance(c, str) else c.get('name', '') for c in s.get('categories') or []]
            S.append({'g': g[-1], 'p': g[0] if len(g) > 1 else '', 't': s.get('topics') or [], 'c': cats, 'x': sorted(MAUVAIS & set(s.get('tags') or []))})
        tr = {k: v for k, v in tr.items() if len(v) >= 4}
        if not S or not tr: continue
        cats = [c if isinstance(c, str) else c.get('name', '') for c in e.get('categories') or []]
        n += 1; out.write(json.dumps({'w': e['word'], 'pos': e['pos'], 's': S, 'c': cats, 'tr': tr}, ensure_ascii=False) + '\n')
        for s in S: T.update(set(s['t'])); C.update(set(s['c']))
        C.update(set(cats))
print('IDEES', n)
print('DOMAINES', ' '.join(f'{k}:{v}' for k, v in T.most_common(330)))
print('CATEGORIES', ' | '.join(f'{k}:{v}' for k, v in C.most_common(1500) if not k.startswith(('English ', 'Terms with', 'Entries', 'Pages', 'Quotation', 'Rhymes'))))
