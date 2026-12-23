# Prononciations (API) des 60 000 mots les plus fréquents de six langues, formes conjuguées et pluriels compris, tirées des
# Wiktionnaires (kaikki.org, CC BY-SA 4.0). Usage : <wiktextract anglais sur l'entrée standard> export_ipa.py freq out es=… fr=…
import sys, gzip, os
import orjson
LANGS = ['en', 'fr', 'es', 'it', 'de', 'pt']
freq, out = sys.argv[1:3]
natives = dict(a.split('=', 1) for a in sys.argv[3:])
want = {l: {x.split()[0].lower() for x in gzip.open(f'{freq}/freq-{l}.txt.gz', 'rt', encoding='utf-8') if x.strip()} for l in LANGS}
best = {l: {} for l in LANGS}
GOOD = {'en': ('received-pronunciation', 'uk', 'british'), 'es': ('spain', 'castilian'), 'pt': ('brazil',), 'fr': ('france', 'paris'), 'de': ('germany',), 'it': ()}
BAD = ('obsolete', 'archaic', 'dialectal', 'scotland', 'ireland', 'canada', 'australia', 'new-zealand', 'india', 'south-africa', 'weak', 'quebec', 'louisiana', 'swiss', 'southern', 'rare', 'nonstandard', 'hyphenation')

def score(l, s, native, form):
    t = ' '.join(str(x) for k in ('tags', 'raw_tags') for x in (s.get(k) or [])).lower()
    v = 0 if any(b in t for b in BAD) else 4
    v += 3 if any(g in t for g in GOOD[l]) else (2 if not t else 0)
    v += 1 if s['ipa'].startswith('/') else 0
    return v

def take(l, w, e, native):
    k = w.lower()
    if k not in want[l]: return
    # Un nom propre ou un sigle ne donne pas sa prononciation au mot courant
    base = 0 if w == k or l == 'de' else -6
    if e.get('pos') in ('name', 'abbrev', 'symbol', 'character', 'letter') : base -= 5
    for i, s in enumerate(e.get('sounds') or []):
        p = s.get('ipa')
        if not p or not isinstance(p, str): continue
        p = p.strip()
        if len(p) < 2 or p.strip('/[]\\ ').startswith('-') or p.strip('/[]\\ ').endswith('-') or '…' in p: continue
        v = base + score(l, s, native, None) + (0 if native else 1) - i * 0.1
        if k not in best[l] or v > best[l][k][0]: best[l][k] = (v, p)

n = 0
if '--no-stdin' not in sys.argv:
    for line in sys.stdin.buffer:
        if b'"ipa"' not in line: continue
        n += 1
        try: e = orjson.loads(line)
        except Exception: continue
        l = e.get('lang_code')
        if l in want and e.get('word'): take(l, e['word'], e, False)
print('anglais lu', n, {l: len(best[l]) for l in LANGS}, flush=True)
for c, f in natives.items():
    if not os.path.exists(f): continue
    for line in gzip.open(f, 'rb'):
        if b'"ipa"' not in line: continue
        try: e = orjson.loads(line)
        except Exception: continue
        l = e.get('lang_code')
        if l in want and e.get('word'): take(l, e['word'], e, True)
    print(c, {l: len(best[l]) for l in LANGS}, flush=True)
os.makedirs(out, exist_ok=True)
for l in LANGS:
    rows = [f'{w}\t{p[1].strip("/[]").strip()}' for w, p in sorted(best[l].items())]
    with gzip.GzipFile(f'{out}/ipa-{l}.tsv.gz', 'wb', mtime=0) as f: f.write(('\n'.join(rows) + '\n').encode())
    top = [x.split()[0].lower() for x in gzip.open(f'{freq}/freq-{l}.txt.gz', 'rt', encoding='utf-8') if x.strip()][:5000]
    print(l, len(rows), 'des 5000 premiers :', sum(w in best[l] for w in top) / 50, '%', [(w, best[l][w][1]) for w in top[:25] if w in best[l]], 'sans :', [w for w in top if w not in best[l]][:25])
