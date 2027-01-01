"""textes.json : les questions du test, langue par langue, en face de leur version anglaise et française, pour un contrôle indépendant."""
import json, re, sys
from pathlib import Path
V = Path(__file__).resolve().parent; I = V.parent / 'items'
EN = [2, 1, 4, 6, 8, 9, 10, 11, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24, 26, 27, 30, 31, 33, 34, 35, 37, 38, 39, 41, 42, 43, 44, 45, 47, 49]
lit = lambda l: [x.split('|')[1:] for x in (I / f'{l}.txt').read_text('utf-8').splitlines()]
net = lambda s: re.sub(r'(^| )[FM]: ', r'\1', s).strip()
en, fr = lit('en'), lit('fr'); T = {p.stem: lit(p.stem) for p in sorted(I.glob('??.txt')) if p.stem not in ('en', 'fr', 'es', 'it', 'de', 'pt')}
R = []
for i, k in enumerate(EN):
    for c in range(len(en[k - 1])): R.append(['test', i * 10 + c, net(fr[k - 1][c]), net(en[k - 1][c]), {l: net(t[i][c]) for l, t in T.items()}])
(V / 'textes.json').write_text(json.dumps(R, ensure_ascii=False)); print(len(R), len(T))
