"""FLORES-200 (Meta, CC BY-SA 4.0) : les mêmes phrases dans toutes les langues, traduites par des traducteurs. Sert au galicien, absent de Belebele, et
aux quatre langues sans enregistrement dans 2M-Belebele ; FLEURS (Google, CC BY 4.0) en donne des lectures par des locuteurs natifs."""
import io, re, tarfile, unicodedata, urllib.request
_c = {}
net = lambda s: re.sub(r'\W+', '', unicodedata.normalize('NFKC', s)).lower()
def phrases(fl='glg_Latn'):
    """{phrase anglaise normalisée: phrase dans la langue}"""
    if 0 not in _c: _c[0] = urllib.request.urlopen('https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz').read()
    if fl not in _c:
        t = tarfile.open(fileobj=io.BytesIO(_c[0])); f = {m.name.rsplit('/', 1)[-1]: m for m in t.getmembers()}; _c[fl] = {}
        for p in ('dev', 'devtest'):
            en, x = (t.extractfile(f[f'{l}.{p}']).read().decode().splitlines() for l in ('eng_Latn', fl))
            for a, g in zip(en, x): _c[fl][net(a)] = g.strip()
    return _c[fl]
def passage(anglais, fl='glg_Latn'):
    """Les phrases du passage dans la langue, dans l'ordre ; None s'il en manque."""
    P, t, at, out = phrases(fl), net(anglais), 0, []
    while at < len(t):
        k = max((a for a in P if t.startswith(a, at)), key=len, default=None)
        if k is None: return None
        out.append(P[k]); at += len(k)
    return out
def lectures(code, voulues):
    """Lectures de FLEURS : {phrase: [(son en octets, 'MALE' ou 'FEMALE'), …]}"""
    from huggingface_hub import hf_hub_download
    v, out = {net(p): p for p in voulues}, {}
    for part in ('train', 'dev', 'test'):
        q = {}
        for l in open(hf_hub_download('google/fleurs', f'data/{code}/{part}.tsv', repo_type='dataset'), encoding='utf-8'):
            c = l.rstrip('\n').split('\t')
            if net(c[2]) in v: q[c[1]] = (v[net(c[2])], c[-1])
        if not q: continue
        with tarfile.open(hf_hub_download('google/fleurs', f'data/{code}/audio/{part}.tar.gz', repo_type='dataset')) as t:
            for m in t:
                n = m.name.rsplit('/', 1)[-1]
                if n in q: out.setdefault(q[n][0], []).append((t.extractfile(m).read(), q[n][1]))
    return out
