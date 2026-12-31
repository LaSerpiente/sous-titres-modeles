"""Combien de mots par langue : l'édition de la langue, puis avec l'anglaise, la française, toutes, et les tables de traduction."""
import gzip, os, re, sys
import orjson
d = sys.argv[1]; L23 = 'en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
no = {'name', 'phrase', 'proverb', 'prep_phrase'}
rd = lambda p: (orjson.loads(x) for x in gzip.open(p)) if os.path.exists(p) else ()  # noqa: E731
key = lambda w: w.lower().replace('’', "'")  # noqa: E731
for l in L23:
    W = {}; P = {}
    for e in L23:
        W[e] = set(); P[e] = set()
        for a in rd(f'{d}/{e}-{l}.jsonl.gz'):
            (P if a['p'] in no or ' ' in a['w'] else W)[e].add(key(a['w']))
    t = {}
    for e in L23:
        for w, p, m, s in rd(f'{d}/t-{e}-{l}.jsonl.gz'):
            if p not in no and ' ' not in w: t.setdefault(key(w), set()).add(e)
    U = set().union(*W.values()); three = W[l] | W['en'] | W['fr']
    more = {w: x for w, x in t.items() if w not in U}
    print('MOTS', l, 'propre', len(W[l]), '+en', len(W[l] | W['en']), '+fr', len(three), 'toutes', len(U), '+traductions', len(U) + len(more), '(vus deux fois', sum(len(x) > 1 for x in more.values()), ', en ou fr', sum(bool(x & {'en', 'fr'}) for x in more.values()), ') expressions et noms', len(set().union(*P.values())), {e: len(W[e]) for e in L23 if len(W[e]) > 3000}, flush=True)
