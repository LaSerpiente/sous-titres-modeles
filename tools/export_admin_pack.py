"""Le module TERMIUM Plus® « Organismes, titres de postes, administration » (version termino-v1 : termes anglais
traduits en français, espagnol et portugais) mis au format des packs de lexique : un fichier par langue des termes
(anglais, français, espagnol, portugais), chacun avec ses traductions vers les autres langues.

Format (comme tools/terminology/build_packs.py du logiciel) :
  terme<TAB>domaines (|)<TAB>en<TAB>fr<TAB>es<TAB>it<TAB>de<TAB>pt<TAB>définition
Usage : python3 export_admin_pack.py <sortie>
"""
import collections
import gzip
import json
import os
import re
import sys
import urllib.request

REL = 'https://github.com/LaSerpiente/sous-titres-modeles/releases/download/termino-v1'
LANGS = ['en', 'fr', 'es', 'it', 'de', 'pt']
PID = 'administration'


def key(t):
    t = t.strip().lower().replace('’', "'").replace('‘', "'")
    return re.sub(r'\s+', ' ', t)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    terms = collections.defaultdict(lambda: (set(), collections.defaultdict(list)))
    for l in ['fr', 'es', 'pt']:
        with urllib.request.urlopen(f'{REL}/termino-module-en-{l}.tsv.gz') as r:
            text = gzip.decompress(r.read()).decode('utf-8')
        for line in text.splitlines():
            p = line.split('\t')
            if not p[0]:
                continue
            e = terms[p[0]]
            e[0].update(d for d in (p[2].split('|') if len(p) > 2 and p[2] else []) if d)
            for t in (p[1].split('|') if len(p) > 1 and p[1] else []):
                if t and t not in e[1][l]:
                    e[1][l].append(t)
    data = {l: {} for l in LANGS}

    def add(lang, term, doms, trs):
        k = key(term)
        if not k or '\t' in k:
            return
        e = data[lang].setdefault(k, [set(), collections.defaultdict(list)])
        e[0].update(doms)
        for tl, xs in trs.items():
            if tl == lang:
                continue
            for x in xs:
                x = x.strip().replace('\t', ' ').replace('|', '/')
                if x and x not in e[1][tl] and len(e[1][tl]) < 4:
                    e[1][tl].append(x)

    for t, (doms, trs) in terms.items():
        add('en', t, doms, trs)
        for l, xs in trs.items():
            for x in xs:
                add(l, x, doms, {'en': [t], **{o: v for o, v in trs.items() if o != l}})
    info = {}
    for l in LANGS:
        rows = data[l]
        lines = []
        for k in sorted(rows, key=lambda s: s.encode('utf-8')):
            doms, trs = rows[k]
            cols = ['|'.join(trs.get(x, [])) for x in LANGS]
            if any(cols):
                lines.append('\t'.join([k, '|'.join(sorted(doms)[:2]), *cols, '']))
        if not lines:
            continue
        name = f'pack-{PID}-{l}.tsv.gz'
        path = os.path.join(out, name)
        with gzip.open(path, 'wt', encoding='utf-8', compresslevel=9) as fh:
            fh.write('\n'.join(lines) + '\n')
        info[l] = {'name': name, 'terms': len(lines), 'bytes': os.path.getsize(path)}
    print('INFO ' + json.dumps(info))


if __name__ == '__main__':
    main()
