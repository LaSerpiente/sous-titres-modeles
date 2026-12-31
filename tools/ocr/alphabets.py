"""Modèles de lecture des autres alphabets (PP-OCRv5 mobile, Apache 2.0) : liste, conversion, signes connus et essai sur des images fabriquées."""
import os, sys, glob, yaml, urllib.request, collections, subprocess, numpy as np, onnx, onnxruntime as ort, rapidocr, unicodedata
from PIL import Image, ImageDraw, ImageFont, features
os.makedirs('out', exist_ok=True); root = os.path.dirname(rapidocr.__file__)
y = yaml.safe_load(open(glob.glob(root + '/**/default_models.yaml', recursive=True)[0])); found = []
def walk(o, p):
    if isinstance(o, dict):
        if 'model_dir' in o: found.append(('/'.join(p), o['model_dir'], o.get('SHA256')))
        for k, v in o.items(): walk(v, p + [str(k)])
walk(y, [])
rec = [f for f in found if 'onnx' in f[0].lower() and 'rec' in f[0].lower()]
for f in rec: print('MODELE', f[0], f[1].split('/')[-1])
T = collections.defaultdict(list)
for l in open('flores.tsv', encoding='utf-8'):
    a = l.rstrip('\n').split('\t'); T[a[0]].append(a[2])
def lev(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, z in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != z)))
        p = q
    return p[-1]
NOTO = {'zh': 'Noto Sans CJK SC:bold', 'ja': 'Noto Sans CJK JP:bold', 'ko': 'Noto Sans CJK KR:bold', 'th': 'Noto Sans Thai:bold', 'ar': 'Noto Sans Arabic:bold', 'fa': 'Noto Sans Arabic:bold', 'he': 'Noto Sans Hebrew:bold', 'hi': 'Noto Sans Devanagari:bold'}
print('raqm', features.check('raqm'))
s_nom = ['']
import re
def visuel(r):
    # Le modèle arabe lit de gauche à droite : la ligne est retournée, les nombres et les mots latins restent dans leur sens
    return re.sub(r'[0-9A-Za-z\u00c0-\u024f\u0660-\u0669\u06f0-\u06f9]+(?:[.,:/-][0-9A-Za-z\u0660-\u0669\u06f0-\u06f9]+)*', lambda m: m[0][::-1], r[::-1])
rng = np.random.default_rng(1)
def essai(s, D, l, n=60):
    path = subprocess.run(['fc-match', '-f', '%{file}|%{index}', NOTO.get(l, 'DejaVu Sans:bold')], capture_output=True, text=True).stdout.split('|')
    f = ImageFont.truetype(path[0], 34, index=int(path[1])); e = m = 0; ex = []
    for t in T[l][:n]:
        t = t[:16] if l in ('zh', 'ja', 'th', 'ko') else ' '.join(t.split()[:6]); t = t.strip()
        w = int(f.getlength(t)) + 30; h = 62; im = Image.new('RGB', (w, h), (70, 110, 150)); d = ImageDraw.Draw(im)
        for _ in range(w // 25):
            x, yy = rng.integers(-40, w), rng.integers(-20, 50); d.ellipse((x, yy, x + 90, yy + 60), fill=tuple(int(v) for v in rng.integers(40, 200, 3)))
        d.text((15, 5), t, font=f, fill='white', stroke_width=3, stroke_fill='black')
        W = round(w * 48 / h); a = np.asarray(im.resize((W, 48), Image.BILINEAR))[:, :, ::-1].astype('float32') / 127.5 - 1; P = max(320, (W + 7) // 8 * 8); b = np.zeros((48, P, 3), 'float32'); b[:, :W] = a
        o = s.run(None, {s.get_inputs()[0].name: b.transpose(2, 0, 1)[None]})[0][0].argmax(1); best = None
        r = ''; p = 0
        for k in o:
            if k and k != p and k < len(D): r += D[k]
            p = k
        r = visuel(r) if 'arabic' in s_nom[0] else r
        r = unicodedata.normalize('NFC', r.strip()); t = unicodedata.normalize('NFC', t); e += lev(r, t); m += len(t)
        if r != t and len(ex) < 3: ex.append((t, r))
    return 100 * e / max(1, m), ex, path[0].split('/')[-1]
L = 'en fr pl tr sv lt ru uk bg el ar fa he zh ja ko th hi vi lv ro'.split()
for name, u, _ in rec:
    if not ('v6' in u or 'arabic_PP-OCRv5' in u or 'latin_PP-OCRv5' in u): continue
    fn = 'out/' + u.split('/')[-1]; s_nom[0] = fn
    try:
        urllib.request.urlretrieve(u, fn); m = onnx.load(fn); ch = next((k.value for k in m.metadata_props if k.key == 'character'), None)
        if ch is None: print('SANS SIGNES', fn); continue
        D = [''] + ch.rstrip('\n').split('\n') + [' ']; S = set(ch); s = ort.InferenceSession(fn)
        for l in L:
            c = [x for t in T[l] for x in t if x.isalpha()]; miss = 100 * sum(x not in S for x in c) / len(c)
            print('SIGNES', l, fn[4:], f'{miss:.1f}');
            if miss < 20 and any(k in u for k in ('v6', 'latin')) or 'arabic' in u and l in ('ar', 'fa'):
                er, ex, ft = essai(s, D, l); print(f'LECTURE {l} {fn[4:]} {os.path.getsize(fn)} absents {miss:.1f} % erreurs {er:.1f} % {ft} {ex}', flush=True)
    except Exception as x: print('ECHEC', fn, repr(x)[:300], flush=True)
