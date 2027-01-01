"""Le galicien n'est pas dans Belebele : ses passages viennent de FLORES-200 (Meta, CC BY-SA 4.0), les mêmes textes traduits par des traducteurs."""
import io, re, tarfile, urllib.request, unicodedata
_c = {}
def phrases():
    """{phrase anglaise normalisée: phrase galicienne}"""
    if not _c:
        b = urllib.request.urlopen('https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz').read(); t = tarfile.open(fileobj=io.BytesIO(b))
        f = {m.name.rsplit('/', 1)[-1]: m for m in t.getmembers()}
        for p in ('dev', 'devtest'):
            en, gl = (t.extractfile(f[f'{l}.{p}']).read().decode().splitlines() for l in ('eng_Latn', 'glg_Latn'))
            for a, g in zip(en, gl): _c[net(a)] = g.strip()
    return _c
net = lambda s: re.sub(r'\W+', '', unicodedata.normalize('NFKC', s)).lower()
def passage(anglais):
    """Le passage en galicien, phrases dans l'ordre du passage anglais ; None s'il en manque."""
    P, t, at, out = phrases(), net(anglais), 0, []
    while at < len(t):
        k = max((a for a in P if t.startswith(a, at)), key=len, default=None)
        if k is None: return None
        out.append(P[k]); at += len(k)
    return out
