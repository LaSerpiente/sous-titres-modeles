"""Publie les modèles de lecture des autres alphabets : lecture-<nom>.zip (modele.onnx + signes.txt). PP-OCRv5 et PP-OCRv6, Apache 2.0."""
import glob, hashlib, json, os, urllib.request, zipfile, yaml, onnx, rapidocr
root = os.path.dirname(rapidocr.__file__); y = yaml.safe_load(open(glob.glob(root + '/**/default_models.yaml', recursive=True)[0])); U = []
def walk(o):
    if isinstance(o, dict):
        if 'model_dir' in o: U.append((o['model_dir'], o.get('SHA256')))
        for v in o.values(): walk(v)
walk(y); os.makedirs('sortie', exist_ok=True)
for nom, f in dict(cyrillique='cyrillic_PP-OCRv5', grec='el_PP-OCRv5', arabe='arabic_PP-OCRv5', coreen='korean_PP-OCRv5', thai='th_PP-OCRv5', hindi='devanagari_PP-OCRv5', asie='PP-OCRv6_rec_small').items():
    u, sha = next((u, s) for u, s in U if f in u and u.endswith('.onnx') and 'rec' in u and 'server' not in u)
    b = urllib.request.urlopen(u).read(); h = hashlib.sha256(b).hexdigest(); assert not sha or sha == h, (nom, sha, h)
    m = onnx.load_from_string(b); ch = next(k.value for k in m.metadata_props if k.key == 'character')
    # Cartouche nomme les entrées et sorties comme son modèle latin
    print('NOMS', nom, u.split('/')[-1], [i.name for i in m.graph.input], [o.name for o in m.graph.output], len(ch.split('\n')))
    i, o = m.graph.input[0].name, m.graph.output[0].name
    for n in m.graph.node:
        n.input[:] = ['x' if a == i else a for a in n.input]; n.output[:] = ['fetch_name_0' if a == o else a for a in n.output]; n.input[:] = ['fetch_name_0' if a == o else a for a in n.input]
    m.graph.input[0].name, m.graph.output[0].name = 'x', 'fetch_name_0'; b = m.SerializeToString(); onnx.checker.check_model(m)
    with zipfile.ZipFile(f'sortie/lecture-{nom}.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr('modele.onnx', b); z.writestr('signes.txt', ch.rstrip('\n'))
    z = open(f'sortie/lecture-{nom}.zip', 'rb').read(); print('MODULE', nom, len(z), hashlib.sha256(z).hexdigest())
