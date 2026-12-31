"""Word Quest : pour chaque pack de lexique, les termes et leur définition, langue par langue (une définition n'est gardée que si c'est celle du métier).

python quetes.py langue <L> <packs> <complets> <sortie>   : quete0-<pack>-<L>.tsv (idée, terme, définition)
python quetes.py assemble <entrée> <sortie>               : quete-<pack>-<L>.tsv.gz et quetes.json (nombre de termes et de définitions)
Une idée est nommée par son terme anglais : c'est elle qui relie les langues. Les définitions viennent des dictionnaires complets (CC BY-SA 4.0)."""
import collections, glob, gzip, json, os, random, re, struct, sys, zlib
import numpy as np

def key(t): return re.sub(r'\s+', ' ', t.strip().lower().replace('’', "'").replace('‘', "'"))

def wkp(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[4:8])[0]; p = 8 + n; k = struct.unpack('<I', b[p:p + 4])[0]
    pos = struct.unpack(f'<{k + 1}I', b[p + 4:p + 4 + 4 * (k + 1)]); s = p + 4 + 4 * (k + 1)
    for i in range(k):
        for w, r in json.loads(zlib.decompress(b[s + pos[i]:s + pos[i + 1]])): yield w, r

RENVOI = re.compile(r"^(?:\([^)]*\)\s*)*(?:plural|alternative|synonym|variant|abbreviation|initialism|obsolete|archaic|misspelling|diminutive|pluriel|variante|synonyme|abréviation|sigle|féminin|"
                    r"sinónimo|sinonimo|abreviatura|abbreviazione|plurale|Synonym|Abkürzung|Kurzform|sinônimo|sinónimo|zie |se |viz |см\.|див\.)\b", re.I)

def cache(d, term):
    """Le mot à trouver ne se lit pas dans sa définition."""
    t = re.escape(term)
    return re.sub(rf"(?<!\w){t}\w{{0,3}}(?!\w)", '…', d, flags=re.I)

def propre(d, term):
    d = re.sub(r'\s+', ' ', re.sub(r'^(?:\([^)]{1,60}\)\s*)+', '', d)).strip()
    if RENVOI.search(d): return ''
    c = cache(d, term); lettres = sum(x.isalpha() for x in c)
    return c if 14 <= lettres and len(c) <= 420 and c.count('…') <= 2 else ''

if sys.argv[1] == 'langue':
    L, packs, comp, out = sys.argv[2:6]; os.makedirs(out, exist_ok=True)
    from sentence_transformers import SentenceTransformer
    M = SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
    emb = lambda l: M.encode(l, normalize_embeddings=True, batch_size=128, show_progress_bar=False) if l else np.zeros((0, 384), 'float32')
    rows, need = {}, set()
    for f in sorted(glob.glob(f'{packs}/pack-*-{L}.tsv.gz')):
        P = os.path.basename(f)[5:-len(f'-{L}.tsv.gz')]; r = []
        for x in gzip.open(f, 'rt', encoding='utf-8'):
            c = x.rstrip('\n').split('\t')
            if len(c) < 8 or not c[0]: continue
            en = [c[0]] if L == 'en' else [e for e in c[2].split('|') if e]
            r.append((c[0], c[1], en, c[8] if L == 'en' and len(c) > 8 else '')); need.add(key(c[0]))
        rows[P] = r
    DEF = {}
    for w, r in wkp(f'{comp}/complet-{L}.wkp'):
        if key(w) in need:
            d = [x[1] for x in r.get('d', {}).get(L, []) if len(x) > 1 and x[0] != 'p']
            if d: DEF[key(w)] = d
    ANG = json.load(open(f'{comp}/en-defs.json')) if L != 'en' else {}
    choix = {}
    for P, r in rows.items():
        todo = []
        for i, (t, dom, en, own) in enumerate(r):
            ds = [own] if own else [x for x in (propre(d, t) for d in DEF.get(key(t), [])) if x]
            if ds: todo.append((i, t, dom.replace('|', ', '), next((ANG[P][key(e)] for e in en if key(e) in ANG.get(P, {})), ''), list(dict.fromkeys(ds))[:12]))
        E = emb([a or d or P for _, _, d, a, _ in todo]); D = emb([x for *_, ds in todo for x in ds]); k = 0
        for (i, t, dom, a, ds), e in zip(todo, E):
            s = D[k:k + len(ds)] @ e; k += len(ds); j = int(s.argmax()); o = np.sort(s)[::-1]
            if a: ok = s[j] >= (.42 if len(ds) == 1 else .5)
            else: ok = (len(ds) == 1 and s[j] >= .12) or (len(ds) > 1 and s[j] >= .3 and o[0] - o[1] >= .07)
            if ok or r[i][3]: choix[P, i] = ds[j]
        with open(f'{out}/quete0-{P}-{L}.tsv', 'w', encoding='utf-8') as f:
            for i, (t, dom, en, own) in enumerate(r): f.write('\t'.join(['|'.join(map(key, en)), t, choix.get((P, i), '')]) + '\n')
        n = sum((P, i) in choix for i in range(len(r))); ex = [i for i in range(len(r)) if (P, i) in choix]; random.seed(4)
        print('QUETE', L, P, len(r), n, flush=True)
        for i in random.sample(ex, min(3, len(ex))): print('  EX', P, r[i][0], '=', choix[P, i][:160], flush=True)
    if L == 'en':
        json.dump({P: {key(r[i][0]): choix[P, i] for i in range(len(r)) if (P, i) in choix} for P, r in rows.items()}, open(f'{out}/en-defs.json', 'w'), ensure_ascii=False)
else:
    src, out = sys.argv[2:4]; os.makedirs(out, exist_ok=True); A = collections.defaultdict(dict)
    for f in glob.glob(f'{src}/**/quete0-*.tsv', recursive=True):
        P, L = re.match(r'quete0-(.+)-(\w\w)\.tsv', os.path.basename(f)).groups()
        A[P][L] = [x.rstrip('\n').split('\t') for x in open(f, encoding='utf-8')]
    INFO = {}
    for P, by in sorted(A.items()):
        # Une idée = son premier nom anglais connu du pack ; gardée si une langue au moins la définit
        mots = {r[0] for r in by.get('en', [])}
        une = lambda ens: next((e for e in ens.split('|') if e in mots), ens.split('|')[0])
        dit = {une(r[0]) for l in by.values() for r in l if r[2]}
        for L, l in sorted(by.items()):
            seen = {}
            for ens, t, d in l:
                c = une(ens)
                if c and c in dit and (c not in seen or (d and not seen[c][1])): seen[c] = (t, d)
            if not seen: continue
            with gzip.open(f'{out}/quete-{P}-{L}.tsv.gz', 'wt', encoding='utf-8', compresslevel=9) as f:
                for c in sorted(seen): f.write(f'{c}\t{seen[c][0]}\t{seen[c][1]}\n')
            INFO.setdefault(P, {})[L] = [len(seen), sum(1 for x in seen.values() if x[1]), os.path.getsize(f'{out}/quete-{P}-{L}.tsv.gz')]
    json.dump(INFO, open(f'{out}/quetes.json', 'w')); print('QUETES ' + json.dumps(INFO, separators=(',', ':')))
