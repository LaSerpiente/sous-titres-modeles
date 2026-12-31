"""Pack d'une langue ajoutée : complète ce que donnent les Wiktionnaires avec le dictionnaire complet de la langue (dictionnaires nationaux libres,
wordnets, tables de traduction) et les lexiques de formes libres.
  python tools/enrichit_pack.py <L> <complet-L.wkp> <dossier du pack> <dossier freq> [formes Wikidata]"""
import gzip, json, os, re, struct, sys, zlib
from collections import defaultdict

L, wkp, out, freq = sys.argv[1:5]
wf = sys.argv[5] if len(sys.argv) > 5 else ''
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
rd = lambda p: json.load(gzip.open(p, 'rt', encoding='utf-8'))  # noqa: E731


def wr(p, d):
    with gzip.open(p, 'wt', encoding='utf-8', compresslevel=9) as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


b = open(wkp, 'rb').read()
n = struct.unpack('<I', b[4:8])[0]
p = 8 + n
k = struct.unpack('<I', b[p:p + 4])[0]
pos = struct.unpack(f'<{k + 1}I', b[p + 4:p + 8 + 4 * k])
o = p + 8 + 4 * k
W = {}
for i in range(k):
    for w, a in json.loads(zlib.decompress(b[o + pos[i]:o + pos[i + 1]])):
        W[w] = a
words = [w for w in gzip.open(f'{freq}/freq-{L}.txt.gz', 'rt', encoding='utf-8').read().split('\n') if w]
# Mots abîmés par un mauvais codage des pages (« ðiauliø » pour « šiaulių ») : retirés de la liste de fréquences et du pack
ALPHABET = {'lt': 'ąčęėįšųūž', 'lv': 'āčēģīķļņšūž', 'et': 'äõöüšž', 'fi': 'äöåšž', 'hr': 'čćđšž', 'sl': 'čšž', 'sk': 'áäčďéíĺľňóôŕšťúýž', 'hu': 'áéíóöőúüű', 'da': 'æøåéóáèêüöä', 'no': 'æøåéóáèêòôüöä', 'gl': 'áéíóúñüï', 'id': 'éèê'}
if L in ALPHABET:
    ok_ = set('abcdefghijklmnopqrstuvwxyz' + ALPHABET[L] + "'’-.0123456789éèáíóúöüçñäćčšžåãâêîôëïà")
    pays = {'lt': 'áéèðøæàþûëà', 'lv': 'âçîðèìíïòøûþæë', 'hr': 'æèðþ¹¾', 'sl': 'èðæþ¹¾', 'sk': 'èïò¾¹æø', 'et': 'ðþ¹¾', 'fi': 'ðþ', 'hu': 'õûþð'}.get(L, 'þð')
    mal = [w for w in words if any(c not in ok_ for c in w) or (any(c in pays for c in w) and w not in W)]
    if mal:
        print('ABÎMÉS', L, len(mal), mal[:40], flush=True)
        q_ = set(mal)
        words = [w for w in words if w not in q_]
        for f_ in (f'{freq}/freq-{L}.txt.gz', f'{out}/freq-{L}.txt.gz'):
            if os.path.exists(f_):
                l_ = [w for w in gzip.open(f_, 'rt', encoding='utf-8').read().split('\n') if w and w.split('\t')[0] not in q_]
                with gzip.open(f_, 'wt', encoding='utf-8', compresslevel=9) as fh:
                    fh.write('\n'.join(l_) + '\n')
F = set(words)
d, x = rd(f'{out}/dico-{L}.json.gz'), rd(f'{out}/lex-{L}.json.gz')
vers = rd(f'{out}/vers-{L}.json.gz')
avant = len(d['def']), len(x['lemma'])
entier = lambda w: w in W and ('d' in W[w] or 't' in W[w] or 's' in W[w])  # noqa: E731

# Formes : un mot fréquent qui n'est pas au dictionnaire mène à celui dont il est la forme
from sources_libres2 import FORMES2, formes  # noqa: E402
lem = defaultdict(list)


def add(f, m):
    f, m = f.lower().replace('’', "'"), m.lower().replace('’', "'")
    if f in F and f != m and m not in lem[f] and len(lem[f]) < 4:
        lem[f].append(m)


if L in FORMES2:
    for a, c in formes(L):
        add(a, c)
print('LEXIQUE', L, sum(map(bool, lem.values())), flush=True)
if wf and os.path.exists(wf):
    for line in gzip.open(wf, 'rt', encoding='utf-8'):
        a, c = line.rstrip('\n').split('\t')
        add(a, c)
for w in words:
    if w in W and 'f' in W[w]:
        for m in W[w]['f']:
            add(w, m)
rang = {w: i for i, w in enumerate(words)}
# Une forme peut mener à une autre (lituanien : « vyksta », présent, puis « vykti ») ; et un verbe à préfixe à son infinitif (« pranešė » : pranešti)
suite = lambda m: x['lemma'].get(m) or (W[m]['f'] if m in W and 'f' in W[m] else None)  # noqa: E731
for f in list(lem):
    lem[f] = list(dict.fromkeys(y for m in lem[f] for y in ([m] if entier(m) else [z.lower() for z in suite(m) or [m]])))
PREF = {'lt': ('api', 'ap', 'ati', 'at', 'įsi', 'į', 'iš', 'nu', 'par', 'per', 'pra', 'pri', 'pa', 'su', 'už')}.get(L, ())
for w in words:
    if not PREF or w in d['def'] or w in x['lemma'] or any(entier(m) for m in lem.get(w, [])):
        continue
    for q in PREF:
        r = w[len(q):]
        if w.startswith(q) and len(r) > 3:
            c = [q + m for m in (*lem.get(r, []), *(suite(r) or [])) if entier(q + m)]
            if c:
                lem[w] = c[:2]
                break
P = lambda w: list(dict.fromkeys(y[0] for l in (*W[w].get('d', {}).values(), *W[w].get('t', {}).values()) for y in l)) if w in W else []  # noqa: E731
faits = 0
for f, ms in lem.items():
    # Un vrai mot du dictionnaire, défini, reste lui-même (« haus » n'est pas une forme) ; sinon le mot le plus courant dont il est la forme
    ms = [m for m in ms if entier(m) or m in d['def']]
    if not ms or f in x['lemma'] or f in d['def'] and f not in d['autre'] or entier(f) and L in W[f].get('d', {}):
        continue
    ms.sort(key=lambda m: rang.get(m, 10 ** 9))
    x['lemma'][f] = ms[:2]
    q = [c for c in x['pos'].get(ms[0]) or P(ms[0]) if len(c) == 1]
    if q and f not in x['pos']:
        x['pos'][f] = ''.join(dict.fromkeys(q))[:3] if isinstance(next(iter(x['pos'].values()), ''), str) else q[:3]
    faits += 1

court = lambda g: re.sub(r'^\([^)]*\)\s*', '', g).strip().rstrip('.;')  # noqa: E731


def coupe(g):
    g = re.sub(r'\s+', ' ', g).strip()
    return g if len(g) <= 200 else g[:200].rsplit(' ', 1)[0].rstrip(',;:') + '…'


for w in words:
    a = W.get(w)
    if not a:
        continue
    D, T = a.get('d') or {}, a.get('t') or {}
    if L in D and (w not in d['def'] or w in d['autre']):
        d['def'][w] = [[y[0], coupe(y[1])] for y in D[L][:8]]
        d['autre'].pop(w, None)
    for t in BASE:
        cur = d['tr'].setdefault(t, {})
        if w in cur:
            continue
        l = [[y[0], court(y[1])] for y in (*D.get(t, []), *T.get(t, []))]
        l = [y for y in l if 1 < len(y[1]) <= 70]
        l.sort(key=lambda y: len(y[1]) > 35)
        s, r = set(), []
        for y in l:
            if y[1].lower() not in s:
                s.add(y[1].lower())
                r.append([y[0], y[1][:1].upper() + y[1][1:]])
        if r:
            cur[w] = r[:5]
    if a.get('s') and w not in d['syn']:
        d['syn'][w] = {q: l[:8] for q, l in a['s'].items()} if isinstance(next(iter(d['syn'].values()), {}), dict) else [z for l in a['s'].values() for z in l][:8]
    if a.get('i') and w not in d['ipa']:
        d['ipa'][w] = [a['i'][0]]
# Passerelle par l'anglais pour ce qui manque encore
en = rd(f'{freq}/dico-en.json.gz')['tr']
for t in BASE[1:]:
    cur = d['tr'][t]
    for w, l in d['tr'].get('en', {}).items():
        if w in cur:
            continue
        got = []
        for y in l[:4]:
            for part in re.split(r'[,;(]', y[1])[:2]:
                q = re.sub(r'^(?:to|an?|the) ', '', part.strip().lower())
                for z in en.get(t, {}).get(q, []):
                    if z[0] == y[0] and all(z[1] != g[1] for g in got):
                        got.append([z[0], z[1]])
                        break
        if got:
            cur[w] = got[:4]
for t in ('en', 'fr'):
    for w, l in d['tr'].get(t, {}).items():
        if w not in d['def']:
            d['def'][w] = [[y[0], y[1]] for y in l]
            d['autre'][w] = t
# Des six langues vers celle-ci : ce que disent ses propres mots, à l'envers
fb = {t: {w.strip() for w in gzip.open(f'{freq}/freq-{t}.txt.gz', 'rt', encoding='utf-8')} for t in BASE}
plus = dict.fromkeys(BASE, 0)
inv = {t: defaultdict(list) for t in BASE}
for w, a in W.items():
    if ' ' in w and L != 'vi':
        continue
    for t in BASE:
        for y in (*(a.get('d') or {}).get(t, []), *(a.get('t') or {}).get(t, [])):
            g = court(y[1]).lower()
            if t == 'en':
                g = re.sub(r'^(?:to|an?|the) ', '', g)
            for part in re.split(r'[,;] ', g)[:3]:
                if 1 < len(part) <= 40 and part.count(' ') < 3 and all(z in fb[t] for z in part.split(' ')) and part not in vers.get(t, {}):
                    inv[t][part].append((rang.get(w, 10 ** 9), y[0], w))
for t in BASE:
    for g, l in inv[t].items():
        l.sort()
        vus, r = set(), []
        for _, q, w in l:
            if w not in vus:
                vus.add(w)
                r.append([q, w[:1].upper() + w[1:]])
        vers.setdefault(t, {})[g] = r[:6]
        plus[t] += 1
wr(f'{out}/dico-{L}.json.gz', d); wr(f'{out}/lex-{L}.json.gz', x); wr(f'{out}/vers-{L}.json.gz', vers)
with gzip.open(f'{out}/ipa-{L}.tsv.gz', 'wt', encoding='utf-8', compresslevel=9) as fh:
    for w, l in sorted(d['ipa'].items()):
        fh.write(f'{w}\t{l[0].strip("/[]")}\n')
base = lambda w: [w, *x['lemma'].get(w, [])]  # noqa: E731
cov = lambda m, k=3000: sum(any(b_ in m for b_ in base(w)) for w in words[:k]) * 100 // k  # noqa: E731
propre = {w for w in d['def'] if w not in d['autre']}
print('ENRICHI', L, 'définitions', avant[0], '→', len(d['def']), '(propres', len(propre), ') formes', avant[1], '→', len(x['lemma']), '| vers', {t: len(v) for t, v in d['tr'].items()}, '| depuis', {t: len(v) for t, v in vers.items()}, 'dont', plus,
      '| 3000 plus fréquents : définition', cov(d['def']), 'propre', cov(propre), 'synonymes', cov(d['syn']), 'français', cov(d['tr']['fr']), 'anglais', cov(d['tr']['en']), '| 20000 :', cov(d['def'], 20000), flush=True)
print('SANS RIEN', L, [w for w in words[:3000] if not any(b_ in d['def'] for b_ in base(w))][:70], flush=True)
for f_ in sorted(os.listdir(out)):
    print('FICHIER', f_, os.path.getsize(f'{out}/{f_}'), flush=True)
