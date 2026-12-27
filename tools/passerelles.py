"""Les meilleurs chemins de traduction entre nos langues : passer par une langue de plus que l'anglais fait-il mieux ?
Pour une langue X, avec les modèles publiés (X <-> anglais) et tous les modèles directs libres (OPUS-MT) entre X et nos autres langues :
  départ  : X > G > anglais          contre X > anglais          (premier tiers d'une double passerelle X > G > anglais > F)
  arrivée : anglais > H > X          contre anglais > X          (dernier tiers d'une double passerelle A > anglais > H > X)
  simple  : A > H > X (sans anglais) contre A > anglais > X      pour toutes les langues A qui ont un modèle direct vers H (A > H fait ici)
Choix sur 100 phrases de FLORES-200 (chrF puis COMET) ; les gagnants sont rejugés sur 200 autres phrases, sinon le hasard gagne.
  python tools/passerelles.py <X>"""
import sys, os, re, json, shutil, subprocess, gc
sys.path.insert(0, 'tools')
import paires as P
from paires import *
from huggingface_hub import HfApi
X = sys.argv[1]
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
others = [l for l in A if l not in (X, 'en')]
cand = []  # (genre, base, chemin, phrases source, hyp, réf, étapes)
sx, se = sents(X), sents('en')
if X != 'en':
    base_in, base_out = tr(pub(X, 'en'), sx, X, 'en'), tr(pub('en', X), se, 'en', X)
    b1, b2 = cf(base_in, se), cf(base_out, sx); print('BASE', X, '> en', b1, '; en >', X, b2, flush=True)
    for g in others:
        d = model(X, g)
        if d:
            h = tr(pub(g, 'en'), tr(d, sx, X, g), g, 'en'); s = cf(h, se); print('DEPART', X, '>', g, '> en', s, 'contre', b1, flush=True)
            cand.append(('départ', b1, [X, g, 'en'], s))
        shutil.rmtree(f'dir/{X}-{g}', True)
    eng = {}
    for h_ in others:
        d = model(h_, X)
        if not d: continue
        y = tr(d, tr(pub('en', h_), se, 'en', h_), h_, X); s = cf(y, sx); print('ARRIVEE en >', h_, '>', X, s, 'contre', b2, flush=True)
        cand.append(('arrivée', b2, ['en', h_, X], s))
        for a in others:
            if a == h_: continue
            q = pub(a, h_) if (a, h_) not in eng else eng[a, h_]
            if q is None and directs(a, h_): q = f'dir/{a}-{h_}' if os.path.exists(f'dir/{a}-{h_}/mt.json') else model(a, h_)
            eng[a, h_] = q
            if not q: continue
            k = ('b', a)
            if k not in eng: eng[k] = cf(tr(pub('en', X), tr(pub(a, 'en'), sents(a), a, 'en'), 'en', X), sx)
            s = cf(tr(d, tr(q, sents(a), a, h_), h_, X), sx); print('SIMPLE', a, '>', h_, '>', X, s, 'contre', eng[k], flush=True)
            cand.append(('simple', eng[k], [a, h_, X], s)); shutil.rmtree(f'dir/{a}-{h_}', True) if q.startswith('dir/') else None
        os.system('rm -rf ~/.cache/huggingface/hub/models--Helsinki*')
    # Au moins aussi bons à un demi-point près : rejugés sur le sens, sur d'autres phrases
    cand.sort(key=lambda c: c[1] - c[3])
    for kind, b, path, s in [c for c in cand if c[3] >= c[1] - 1][:12]:
        a, h_, z = path; src, ref = sents(a, 1), sents(z, 1)
        d1, d2 = model(a, h_), model(h_, z)
        y = tr(d2, tr(d1, src, a, h_), h_, z)
        n = tr(pub(a, z), src, a, z) if 'en' in (a, z) else tr(pub('en', z), tr(pub(a, 'en'), src, a, 'en'), 'en', z)
        print('GAGNANT?', kind, ' > '.join(path), json.dumps({'comet': comet(list(zip(src, y, ref))), 'actuel': comet(list(zip(src, n, ref))), 'chrf': cf(y, ref), 'chrf_actuel': cf(n, ref)}), flush=True)
print('FINI', X, len(cand), 'chemins')
