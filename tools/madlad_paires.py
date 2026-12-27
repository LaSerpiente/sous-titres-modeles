"""MADLAD-400 contre les modèles par paire publiés, vers une langue, depuis l'anglais et le français (FLORES-200, 100 phrases).
chrF pénalise les synonymes dans les écritures à mots courts : COMET (wmt22-comet-da, Apache 2.0) juge le sens."""
import sys, json, time, gc; sys.path.insert(0, 'tools')
from paires import *
l = sys.argv[1]; H = {}; S = {}
en, fr = Tr(f'opus-en-{l}'), Tr('opus-fr-en') if l != 'fr' else None
def run(k, f):
    t = time.time(); H[k] = f(); S[k] = round((time.time() - t) / N, 2)
run('en paire', lambda: en(flores('en'), 'en', l))
if l != 'fr': run('fr paire', lambda: en(fr(flores('fr'), 'fr', 'en'), 'en', l))
del en, fr; gc.collect()
m = Tr('madlad')
run('en madlad', lambda: m(flores('en'), 'en', l))
if l != 'fr': run('fr madlad', lambda: m(flores('fr'), 'fr', l))
del m; gc.collect()
from comet import download_model, load_from_checkpoint
c = load_from_checkpoint(download_model('Unbabel/wmt22-comet-da'))
ref = flores(l)
for k, h in H.items():
    r = c.predict([{'src': s, 'mt': x, 'ref': y} for s, x, y in zip(flores(k[:2]), h, ref)], batch_size=8, gpus=0, num_workers=0, progress_bar=False)
    print('MESURE', l, k, json.dumps({'comet': round(r.system_score * 100, 1), 'chrf': chrf(h, l), 's': S[k], 'faibles': sum(x < .6 for x in r.scores), 'phrases': [round(x, 3) for x in r.scores]}), flush=True)
    print('EXEMPLE', l, k, '|', h[3][:150], flush=True)
