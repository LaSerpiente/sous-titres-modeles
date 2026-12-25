import json, collections, sacrebleu
from comet import download_model, load_from_checkpoint
rows = json.load(open('rows.json')); m = load_from_checkpoint(download_model('Unbabel/wmt22-comet-da'))
s = m.predict([dict(src=r['src'], mt=r['mt'], ref=r['ref']) for r in rows], batch_size=8, gpus=0, num_workers=1).scores
g = collections.defaultdict(list)
for r, x in zip(rows, s): r['c'] = x; g[r['corpus'], r['dir'], r['sys']].append(r)
for k, v in sorted(g.items()): print('RESULTAT', *k, f"COMET {100*sum(r['c'] for r in v)/len(v):.1f} chrF {sacrebleu.corpus_chrf([r['mt'] for r in v], [[r['ref'] for r in v]]).score:.1f}")
by = collections.defaultdict(dict)
for r in rows: by[r['corpus'], r['dir'], r['src']][r['sys']] = r
bad = sorted(by.values(), key=lambda d: d['relu']['c'] - d['madlad']['c'])
for d in bad[:12] + bad[-12:]: print('ECART', f"{100*(d['relu']['c']-d['madlad']['c']):+.0f} | {d['madlad']['src'][:110]} | {d['madlad']['mt'][:120]} | {d['relu']['mt'][:120]}")
