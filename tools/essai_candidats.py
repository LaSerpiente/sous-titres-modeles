"""Une langue candidate se traduit-elle assez bien ? Meilleur modèle libre X <-> anglais, MADLAD-400 X <-> anglais, et passerelles
X > anglais > F et F > anglais > X (F : français, japonais) avec les modèles publiés. FLORES-200, 100 phrases, chrF et COMET.
Liste aussi les modèles directs entre X et nos langues (doubles passerelles possibles).   python tools/essai_candidats.py <X>"""
import sys, gc; sys.path.insert(0, 'tools')
import paires as P
from paires import *
N_ = {'da':('da dan','dan_Latn','gmq gem'),'fi':('fi fin','fin_Latn','fiu urj'),'hu':('hu hun','hun_Latn','fiu urj'),'sk':('sk slk','slk_Latn','zlw sla'),'bg':('bg bul','bul_Cyrl','zls sla'),'hr':('hr hrv','hrv_Latn','zls sla sh hbs'),'sl':('sl slv','slv_Latn','zls sla'),'et':('et est','est_Latn','fiu urj'),'lv':('lv lav','lvs_Latn','bat'),'lt':('lt lit','lit_Latn','bat'),'mt':('mt mlt','mlt_Latn','sem'),'no':('no nob nor nb','nob_Latn','gmq gem'),'vi':('vi vie','vie_Latn','aav mkh'),'id':('id ind','ind_Latn','poz map'),'is':('is isl','isl_Latn','gmq gem'),'gl':('gl glg','glg_Latn','itc roa ROMANCE')}
OUR = list(A)
for l, (c, f, g) in N_.items(): P.A[l] = c; P.F[l] = f; P.G[l] = g
X = sys.argv[1]
def comet(rows, m=[]):
    if not m:
        from comet import download_model, load_from_checkpoint
        m.append(load_from_checkpoint(download_model('Unbabel/wmt22-comet-da')))
    return round(100 * m[0].predict([{'src': s, 'mt': h, 'ref': r} for s, h, r in rows], batch_size=8, gpus=0, num_workers=0, progress_bar=False).system_score, 1)
from huggingface_hub import HfApi
ids = [m.id for m in HfApi().list_models(author='Helsinki-NLP', limit=6000)]
def directs(a, b): return [i for i in ids if (y := re.fullmatch(r'Helsinki-NLP/opus-mt-(?:tc-(?:base|big)-)?(\w+)-(\w+)', i)) and y[1].lower() in P.A[a].split() and y[2].lower() in P.A[b].split()]
print('DIRECTS', X, 'vers', ' '.join(l for l in OUR if l != X and directs(X, l)), '| depuis', ' '.join(l for l in OUR if l != X and directs(l, X)), flush=True)
H = {}
for a, b in ((X, 'en'), ('en', X)):
    t = best(cands(a, b), a, b, f'out/{a}-{b}')
    if t: print('CHOIX', a, b, t[2], f'{t[1]:.0f} Mo', flush=True); H[a, b, 'opus'] = t[3]
for f in ('fr', 'ja'):
    if (X, 'en', 'opus') in H: H[X, f, 'opus+' ] = Tr(f'opus-en-{f}')(H[X, 'en', 'opus'], 'en', f)
    if ('en', X, 'opus') in H: H[f, X, 'opus+'] = Tr(f'out/en-{X}')(Tr(f'opus-{f}-en')(flores(f), f, 'en'), 'en', X)
gc.collect(); m = Tr('madlad')
for a, b in ((X, 'en'), ('en', X), (X, 'fr'), ('fr', X)): H[a, b, 'madlad'] = m(flores(a), a, b)
del m; gc.collect()
for (a, b, k), h in H.items(): print('MESURE', X, f'{a}>{b}', k, 'comet', comet(list(zip(flores(a), h, flores(b)))), 'chrf', chrf(h, b), '|', h[3][:120], flush=True)
