import os, json, glob, yaml, shutil, importlib, urllib.request, numpy as np, onnx, onnxruntime as ort
from PIL import Image, ImageDraw, ImageFont
import rapidocr
os.makedirs('out', exist_ok=True)
root = os.path.dirname(rapidocr.__file__)
y = yaml.safe_load(open(glob.glob(root + '/**/default_models.yaml', recursive=True)[0]))
found = []
def walk(o, p):
    if isinstance(o, dict):
        if 'model_dir' in o: found.append((p, o))
        for k, v in o.items(): walk(v, p + [str(k)])
walk(y, [])
for p, o in found:
    if 'onnx' in p[0].lower() and 'v5' in '/'.join(p).lower(): print('/'.join(p), o['model_dir'])
def pick(*w):
    for p, o in found:
        s = '/'.join(p).lower() + o['model_dir'].lower()
        if 'onnx' in p[0].lower() and all(x in s for x in w): return o['model_dir']
    raise SystemExit(('introuvable', w))
for name, u in (('texte-ou.onnx', pick('v5', 'det', 'mobile')), ('texte-latin.onnx', pick('v5', 'rec', 'mobile', 'latin'))):
    print(name, u); urllib.request.urlretrieve(u, 'out/' + name); print(os.path.getsize('out/' + name))
    m = onnx.load('out/' + name)
    print('entrées', [(i.name, [d.dim_param or d.dim_value for d in i.type.tensor_type.shape.dim]) for i in m.graph.input], 'sorties', [(i.name, [d.dim_param or d.dim_value for d in i.type.tensor_type.shape.dim]) for i in m.graph.output], 'opset', m.opset_import[0].version)
    for k in m.metadata_props:
        print('meta', k.key, len(k.value), repr(k.value[:200]))
        if k.key == 'character': open('out/texte-latin.txt', 'w', encoding='utf-8').write(k.value)
# Image d'essai : phrases inventées, incrustées comme des sous-titres
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
im = Image.new('RGB', (1280, 736), (70, 110, 150)); d = ImageDraw.Draw(im)
rng = np.random.default_rng(1)
for _ in range(60):
    x, yy = rng.integers(0, 1200), rng.integers(0, 700); d.ellipse((x, yy, x + 90, yy + 60), fill=tuple(int(v) for v in rng.integers(40, 200, 3)))
f = ImageFont.truetype(F, 34)
for t, yy in (('Le petit bateau quitte le port,', 610), ('¿où va-t-il ? Señor Müller não sabe.', 654)):
    w = d.textlength(t, font=f); d.text(((1280 - w) / 2, yy), t, font=f, fill='white', stroke_width=3, stroke_fill='black')
im.save('out/essai-texte.png')
from rapidocr import RapidOCR
try:
    e = RapidOCR(params={'Det.model_path': 'out/texte-ou.onnx', 'Rec.model_path': 'out/texte-latin.onnx', 'Rec.lang_type': rapidocr.LangRec.LATIN, 'Rec.ocr_version': rapidocr.OCRVersion.PPOCRV5})
    r = e('out/essai-texte.png'); print('référence', r.txts, r.scores, [b.tolist() for b in r.boxes])
except Exception as x: print('référence impossible', x)
# La même chose à la main, comme en Dart
s = ort.InferenceSession('out/texte-ou.onnx'); a = np.asarray(im.resize((640, 384), Image.BOX))[:, :, ::-1].astype('float32') / 255
for nom, (mu, sd) in {'imagenet': ([.485, .456, .406], [.229, .224, .225]), 'demi': ([.5] * 3, [.5] * 3)}.items():
    import time; t = time.time(); o = s.run(None, {s.get_inputs()[0].name: ((a - np.array(mu, 'float32')) / np.array(sd, 'float32')).transpose(2, 0, 1)[None].astype('float32')})[0]
    p = o[0, 0]; ys, xs = np.where(p > .3); print(nom, o.shape, 'y', ys.min(), ys.max(), 'x', xs.min(), xs.max(), len(ys), round(time.time() - t, 3), 's')
