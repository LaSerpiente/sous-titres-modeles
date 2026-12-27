"""Fabrique le pack d'une langue : ce que le logiciel a pour ses six langues, à partir des Wiktionnaires triés (tri_langues.py).

Usage : python pack_langue.py <langue> <dossier trié> <dossier freq> <sortie>
Sorties : freq-L.txt.gz, dico-L.json.gz (définitions, traductions, synonymes, antonymes), lex-L.json.gz (formes, natures, champs),
ipa-L.tsv.gz, vers-L.json.gz (traductions des six langues de base vers L), wk-<édition>-L.wkp (articles complets)."""
import gzip, json, os, re, shutil, subprocess, sys
from collections import defaultdict

from nettoie import nu

L, src, freq, out = sys.argv[1:5]
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
POS = {'noun': 'n', 'verb': 'v', 'adj': 'a', 'adv': 'r', 'pron': 'o', 'det': 'd', 'article': 't', 'prep': 's', 'postp': 's', 'conj': 'c',
       'num': 'u', 'intj': 'i', 'phrase': 'x', 'prep_phrase': 'x', 'name': 'p'}
os.makedirs(out, exist_ok=True)
os.makedirs('tmp', exist_ok=True)
shutil.copy(f'{freq}/freq-{L}.txt.gz', f'{out}/freq-{L}.txt.gz')
norm = lambda w: w.replace('’', "'").lower()  # noqa: E731
eds = sorted(f.split('-')[0] for f in os.listdir(src) if f.endswith(f'-{L}.jsonl.gz'))
words = {}
for b in BASE:
    with gzip.open(f'{freq}/freq-{b}.txt.gz', 'rt', encoding='utf-8') as fh:
        words[b] = {w.strip() for w in fh}

# Traductions des langues de base vers L : tables de traduction de chaque édition, puis définitions de l'édition L
vers = {b: defaultdict(list) for b in BASE}


def put(b, w, p, txt):
    w, txt = norm(w or ''), nu(txt)
    toks = w.split(' ')
    if not w or not p or len(toks) > 4 or not all(t in words[b] for t in toks):
        return
    l = vers[b][w]
    if len(l) < 8 and all(x[1].lower() != txt.lower() for x in l):
        l.append([p, txt[:1].upper() + txt[1:]])


for ed in eds:
    path = f'{src}/{ed}-{L}.jsonl.gz'
    with gzip.open(path, 'rt', encoding='utf-8') as fh, gzip.open(f'tmp/{ed}.jsonl.gz', 'wt', encoding='utf-8', compresslevel=4) as mine:
        for line in fh:
            e = json.loads(line)
            p = POS.get(e.get('pos'))
            if 'table' in e:
                groups = {}
                for t in e['table']:
                    if set(t['tags']) & {'obsolete', 'archaic', 'rare'} or len(t['word']) > 40:
                        continue
                    g = groups.setdefault(t['sense'], [])
                    if t['word'] not in g and len(g) < 3:
                        g.append(t['word'])
                for g in groups.values():
                    put(e['lang_code'], e.get('word'), p, ', '.join(g))
            elif e.get('lang_code') == L:
                mine.write(line)
            elif ed == L:
                for s in e.get('senses') or []:
                    gs = s.get('glosses') or []
                    if gs and not s.get('form_of') and len(gs[-1]) <= 90:
                        put(e['lang_code'], e.get('word'), p, gs[-1].strip().rstrip('.;'))

env = dict(os.environ, LANGUES=f'{L} ' + ' '.join(BASE), DICO_MAX_LEN='200', DICO_TOP='60000')
args = [f'{e}=tmp/{e}.jsonl.gz' for e in eds if e != 'en']
sh = lambda *a, stdin=None, env=env: subprocess.run([sys.executable, *a], stdin=stdin, env=env, check=True)  # noqa: E731


def piped(script, *a, env):
    p = subprocess.Popen(['gzip', '-dc', 'tmp/en.jsonl.gz'], stdout=subprocess.PIPE)
    sh(script, *a, stdin=p.stdout, env=env)


piped('tools/export_dico.py', freq, 'tmp/dico', *args, env=env)
with gzip.open(f'tmp/dico/dico-{L}.json.gz', 'rt', encoding='utf-8') as fh:
    d = json.load(fh)
# Passerelle par l'anglais : un mot traduit en anglais seulement reçoit les traductions du mot anglais (« dom » : house, donc
# « maison »), sens par sens et dans la même nature
with gzip.open(f'{freq}/dico-en.json.gz', 'rt', encoding='utf-8') as fh:
    en = json.load(fh)['tr']
ponts = {}
for t in BASE[1:]:
    cur, n = d['tr'].setdefault(t, {}), 0
    for w, l in d['tr'].get('en', {}).items():
        if w in cur:
            continue
        got = []
        for x in l[:4]:
            for part in re.split(r'[,;(]', x[1])[:2]:
                k = re.sub(r'^(?:to|an?|the) ', '', norm(part.strip()))
                for y in en.get(t, {}).get(k, []):
                    if y[0] == x[0] and all(y[1] != z[1] for z in got):
                        got.append([y[0], y[1]])
                        break
        if got:
            cur[w] = got[:4]
            n += 1
    ponts[t] = n
print('PASSERELLES', L, ponts, flush=True)
# Pas de définition dans la langue du mot : celle qui existe, en anglais ou en français (« autre » : dans quelle langue)
d['autre'] = {}
for t in ('en', 'fr'):
    for w, l in d['tr'].get(t, {}).items():
        if w not in d['def']:
            d['def'][w] = [[x[0], x[1]] for x in l]
            d['autre'][w] = t
with gzip.open(f'{out}/dico-{L}.json.gz', 'wt', encoding='utf-8', compresslevel=9) as fh:
    json.dump(d, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
with gzip.open(f'{out}/ipa-{L}.tsv.gz', 'wt', encoding='utf-8', compresslevel=9) as fh:
    for w, l in sorted(d['ipa'].items()):
        fh.write(f'{w}\t{l[0].strip("/[]")}\n')
with gzip.open(f'{out}/vers-{L}.json.gz', 'wt', encoding='utf-8', compresslevel=9) as fh:
    json.dump(vers, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
lexargs = [f'{L}=tmp/{L}.jsonl.gz'] if L in eds else []
piped('tools/export_lex.py', freq, 'tmp/lex', *lexargs, env=dict(env, LANGUES=L))
shutil.copy(f'tmp/lex/lex-{L}.json.gz', f'{out}/lex-{L}.json.gz')
shutil.copy('tmp/lex/SOURCES-LEX.txt', f'{out}/SOURCES-LEX-{L}.txt')
shutil.copy('tmp/dico/SOURCES-DICO.txt', f'{out}/SOURCES-DICO-{L}.txt')
sh('tools/export_wikt_pack.py', freq, out, *[f'{e}=tmp/{e}.jsonl.gz' for e in eds], env=dict(env, LANGUES=L))
# Petits mots colles devant (hébreu « בבית » : dans la maison ; arabe « والمدينة » ; catalan « l'any ») : la forme mène au mot du dictionnaire
COLLES = {'he': r'(?:ו?(?:כש|ש|מ|ל|ב|כ)?ה?)', 'ar': r'(?:[وف]?(?:[بلك]?ال|لل|[بلك])?|س)', 'ca': r"(?:[dlsnmt]')"}.get(L)
if COLLES:
    with gzip.open(f'{out}/lex-{L}.json.gz', 'rt', encoding='utf-8') as fh:
        x = json.load(fh)
    colles, avant = 0, set(x['pos'])
    for w in gzip.open(f'{freq}/freq-{L}.txt.gz', 'rt', encoding='utf-8').read().split('\n'):
        if w in d['def'] or w in x['lemma'] or w in avant:
            continue
        # Le moins possible retiré : le mot le plus long qui reste
        for k in range(1, min(6, len(w) - 1)):
            rest = w[k:]
            if len(rest) >= (2 if L == 'ca' else 3) and re.fullmatch(COLLES, w[:k]):
                b = rest if rest in d['def'] else next((y for y in x['lemma'].get(rest, []) if y in d['def']), None)
                if b:
                    x['lemma'][w] = [b]
                    if x['pos'].get(b):
                        x['pos'][w] = x['pos'][b]
                    colles += 1
                    break
    print('COLLES', L, colles, flush=True)
    with gzip.open(f'{out}/lex-{L}.json.gz', 'wt', encoding='utf-8', compresslevel=9) as fh:
        json.dump(x, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
top = gzip.open(f'{freq}/freq-{L}.txt.gz', 'rt', encoding='utf-8').read().split('\n')[:3000]
with gzip.open(f'{out}/lex-{L}.json.gz', 'rt', encoding='utf-8') as fh:
    x = json.load(fh)
base = lambda w: [w, *x['lemma'].get(w, [])]  # noqa: E731
cov = lambda m: sum(any(b in m for b in base(w)) for w in top) * 100 // len(top)  # noqa: E731
propre = {w for w in d['def'] if w not in d['autre']}
print('PROPRE', L, len(propre), cov(propre), '%', flush=True)
print('PACK', L, 'éditions', ' '.join(eds), '| définitions', len(d['def']), 'dont en autre langue', len(d['autre']), '| synonymes', len(d['syn']),
      '| antonymes', len(d['ant']), '| sons', len(d['ipa']), '| formes', len(x['lemma']), '| vers les langues :',
      {t: len(v) for t, v in d['tr'].items()}, '| depuis :', {b: len(v) for b, v in vers.items()},
      '| 3000 plus fréquents : définition', cov(d['def']), 'synonymes', cov(d['syn']), 'français', cov(d['tr'].get('fr', {})), flush=True)
for f_ in sorted(os.listdir(out)):
    print('FICHIER', f_, os.path.getsize(f'{out}/{f_}'), flush=True)
