"""Vers le thaï par le suédois : la double passerelle A > anglais > suédois > thaï contre A > anglais > thaï, puis le modèle suédois > thaï publié."""
import sys, os, re, json, shutil, subprocess, gc
sys.path.insert(0, 'tools')
import paires as P
from paires import *
from huggingface_hub import HfApi
def sents(l, lo=0, hi=100):
    flores(l); x = open(glob.glob(f'flores200_dataset/devtest/{F[l]}*')[0], encoding='utf-8').read().split('\n')
    a = x[3:903:9]; return a if lo == 0 else [s for i, s in enumerate(x[:900]) if i % 9 in (0, 6)][:200]
def comet(rows, model=[]):
    if not model:
        from comet import download_model, load_from_checkpoint
        model.append(load_from_checkpoint(download_model('Unbabel/wmt22-comet-da')))
    return round(100 * model[0].predict([{'src': s, 'mt': m, 'ref': r} for s, m, r in rows], batch_size=16, gpus=0, num_workers=0, progress_bar=False).system_score, 1)
def cf(h, ref):
    from sacrebleu.metrics import CHRF
    return round(CHRF().corpus_score(h, [ref]).score, 1)
# Fichiers publiés, listés une fois par le travail « noms » (la limite d'appels de GitHub est vite atteinte à vingt-deux)
NOMS = open('noms.txt').read().split()
def pub(a, b):
    d = f'pub/opus-{a}-{b}'
    if not os.path.exists(d + '/mt.json'):
        os.makedirs(d, exist_ok=True); [subprocess.run(['curl', '-sfL', '--retry', '4', '-o', f'{d}/{n.split("__")[-1]}', f'https://github.com/LaSerpiente/sous-titres-modeles/releases/download/mt-v1/{n}']) for n in NOMS if n.startswith(f'opus-{a}-{b}__')]
        if not os.path.exists(d + '/mt.json'): shutil.rmtree(d); return None
    return d
ids = [m.id for m in HfApi().list_models(author='Helsinki-NLP', limit=6000)]
def directs(a, b):
    out = []
    for i in ids:
        y = re.fullmatch(r'Helsinki-NLP/opus-mt-(?:tc-(?:base|big)-)?(\w+)-(\w+)', i)
        if y and y[1].lower() in A[a].split() and y[2].lower() in A[b].split(): out.append(i)
    return sorted(out, key=len)[:2]
def model(a, b):
    """Modèle direct a > b : le publié, sinon le meilleur modèle libre (dossier), ou None."""
    d = f'dir/{a}-{b}'
    if os.path.exists(d): return d if os.path.exists(d + '/mt.json') else None
    q = pub(a, b)
    if q: return q
    t = best(directs(a, b), a, b, d) if directs(a, b) else None
    if not t: os.makedirs(d, exist_ok=True); return None
    return d
def tr(d, xs, a, b):
    m = Tr(d); h = m(xs, a, b); del m; gc.collect(); return h

d = model('sv', 'th'); print('MODELE', open(d + '/mt.json').read()); win = 0; ref = sents('th', 1); base = {}
for a in ['en', 'sv', 'fr', 'es', 'it', 'de', 'pt', 'nl', 'ru', 'uk', 'ca', 'el', 'pl', 'ro', 'cs', 'ar', 'he', 'fa', 'zh', 'ja', 'ko', 'tr']:
    src = sents(a, 1); en = src if a == 'en' else tr(pub(a, 'en'), src, a, 'en')
    old = tr(pub('en', 'th'), en, 'en', 'th'); new = tr(d, src if a == 'sv' else tr(pub('en', 'sv'), en, 'en', 'sv'), 'sv', 'th')
    x, y = comet(list(zip(src, new, ref))), comet(list(zip(src, old, ref))); win += x > y
    print('DOUBLE', a, '> en > sv > th', x, cf(new, ref), 'contre', y, cf(old, ref), flush=True)
    if a in ('en', 'fr'): [print('  ', p, '|', q, '|', r) for p, q, r in list(zip(src, old, new))[:6]]
print('GAGNE', win, 'sur 22'); shutil.copytree(d, 'pubth/opus-sv-th') if win >= 20 else sys.exit('pas assez')
