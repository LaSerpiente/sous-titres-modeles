"""Ne garde de l'export complété que ce que les fichiers livrés n'ont pas : rien de ce qui existe n'est réécrit.
  python tools/complements_diff.py <complété> <livré> <listes> <sortie>"""
import gzip, json, os, sys
new, old, lists, out = sys.argv[1:5]
load = lambda p: json.load(gzip.open(p))  # noqa: E731
os.makedirs(out, exist_ok=True)
for L in ('en', 'es', 'it', 'de', 'pt', 'fr'):
    n, o = load(f'{new}/dico-{L}.json.gz'), load(f'{old}/dico-{L}.json.gz')
    keep = set(n['def']) - set(o['def'])
    keep = {w for w in keep if ' ' not in w}
    d = {k: {w: v for w, v in n[k].items() if w in keep} for k in ('def', 'syn', 'ant', 'ipa')}
    d['tr'] = {t: {w: v for w, v in m.items() if w in keep} for t, m in n['tr'].items()}
    d['vul'] = [w for w in n['vul'] if w in keep]; d['occ'] = [w for w in n['occ'] if w in keep]
    x, y = load(f'{new}/lex-{L}.json.gz'), load(f'{old}/lex-{L}.json.gz')
    d['lex'] = {k: {w: v for w, v in x[k].items() if w not in y[k]} for k in x}
    # Une forme déjà connue qui est aussi celle d'un mot ajouté
    d['lemmes'] = {w: [b for b in v if b in keep and b not in y['lemma'][w]] for w, v in x['lemma'].items() if w in y['lemma']}
    d['lemmes'] = {w: v for w, v in d['lemmes'].items() if v}
    c, z = load(f'{new}/conj-{L}.json.gz')['forms'], load(f'{old}/conj-{L}.json.gz')['forms']
    d['conj'] = {w: v for w, v in c.items() if w not in z}
    try:
        p, q = load(f'{new}/pers-{L}.json.gz'), load(f'{old}/pers-{L}.json.gz')
        d['pers'] = {k: {w: v for w, v in p[k].items() if w not in q[k]} for k in ('pers', 'aux')}
    except OSError: pass
    d['sons'] = dict(l.rstrip('\n').split('\t', 1) for l in open(f'{lists}/ipa-{L}.tsv', encoding='utf-8'))
    d['voulus'] = [w for w in open(f'{lists}/ajouts-{L}.txt', encoding='utf-8').read().split() if w not in keep and w not in o['def']]
    with gzip.open(f'{out}/complements-{L}.json.gz', 'wt', encoding='utf-8', compresslevel=9) as fh: json.dump(d, fh, ensure_ascii=False, separators=(',', ':'))
    print('COMPL', L, {k: len(v) for k, v in d.items()}, 'tr', {t: len(v) for t, v in d['tr'].items()}, os.path.getsize(f'{out}/complements-{L}.json.gz'), 'sans article', d['voulus'][:20], flush=True)
    if L == 'fr':
        for w in ('puer', 'railler', 'braiser', 'empester'): print('MOT', w, d['def'].get(w), d['syn'].get(w), {t: v.get(w) for t, v in d['tr'].items()}, d['sons'].get(w), 'pue' in d['lex']['lemma'])
