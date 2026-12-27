"""Mots courants absents du dictionnaire livré (« puer », « railler »), que la seule liste de fréquence ne contenait que sous leurs formes ou pas du tout :
chaque mot du Wiktionnaire de la langue, au rang de sa forme la plus fréquente (wordfreq, CC BY-SA 4.0).
  python tools/complements.py <langue> <édition.jsonl.gz> <freq-L.txt.gz> <dico-L.json.gz> <sortie> <nombre> <zipf minimal>
Sorties : freq-L.txt.gz (la liste d'avant, puis les mots ajoutés et leurs formes), ipa-L.tsv (prononciations de ces mots), ajouts-L.txt."""
import gzip, json, os, re, sys
from collections import defaultdict

import orjson
from wordfreq import zipf_frequency

from nettoie import nu

L, src, freq, dico, out, top, floor = sys.argv[1:8]
top, floor = int(top), float(floor)
norm = lambda w: nu(w).replace('’', "'").lower()  # noqa: E731
WORD = re.compile(r"^[^\W\d_]+(?:['-][^\W\d_]+)*$")
KEEP = {'noun', 'verb', 'adj', 'adv', 'intj', 'pron', 'prep', 'conj', 'num'}
LATE = {'obsolete', 'archaic', 'form-of', 'alt-of', 'abbreviation', 'initialism', 'acronym', 'misspelling'}
words = [w.strip() for w in gzip.open(freq, 'rt', encoding='utf-8') if w.strip()]
have = set(json.load(gzip.open(dico))['def'])
code = f'"lang_code": "{L}"'.encode()
real, forms, ipa = set(), defaultdict(set), {}
with gzip.open(src, 'rb') as fh:
    for line in fh:
        if code not in line and code.replace(b': ', b':') not in line: continue
        e = orjson.loads(line)
        if e.get('lang_code') != L or e.get('pos') not in KEEP: continue
        raw = e.get('word') or ''; w = norm(raw)
        if not WORD.match(w) or len(w) < 3: continue
        if raw != raw.lower() and not (L == 'de' and e['pos'] == 'noun' and raw[1:] == raw[1:].lower()): continue
        for s in e.get('sounds') or []:
            if s.get('ipa'): ipa.setdefault(w, s['ipa'].strip('/[]\\ ')); break
        ok = False
        for s in e.get('senses') or []:
            fo = s.get('form_of') or s.get('alt_of') or []
            for f in fo:
                b = norm(f.get('word') or '')
                if WORD.match(b): forms[b].add(w)
            ok |= bool(s.get('glosses')) and not fo and not set(s.get('tags') or []) & LATE
        if ok:
            real.add(w)
            for f in e.get('forms') or []:
                x = norm(f.get('form') or '')
                if WORD.match(x) and x != w: forms[w].add(x)
# wordfreq ne connaît pas les mots à trait d'union : il les estime d'après leurs morceaux, bien trop haut
z = lambda w: zipf_frequency(w, L, wordlist='best') - (2 if '-' in w else 0)  # noqa: E731
# Mots demandés par le professeur, gardés quelle que soit leur fréquence
VOULUS = {'fr': 'puer railler braiser empester refouler poquer cocoter médire dénigrer bastonner'.split()}.get(L, [])
# Une forme qui est aussi un autre mot (« été ») ne dit rien de la fréquence du verbe rare
score = {w: max([z(w), *(z(f) for f in forms[w] if f not in real and f not in have)]) for w in real - have}
new = sorted((w for w, v in score.items() if v >= floor or w in VOULUS), key=lambda w: (w not in VOULUS, -score[w], w))
print('AJOUTS', L, 'articles', len(real), 'déjà là', len(real & have), {t: sum(v >= t for v in score.values()) for t in (3, 2.5, 2.2, 2, 1.8, 1.5, 1.2, 1)}, 'gardés', min(top, len(new)), flush=True)
new = new[:top]
print('EX', L, new[:60], new[len(new) // 2:len(new) // 2 + 40], new[-40:])
if L == 'fr': print('TEST', {w: round(score.get(w, -1), 2) for w in ('puer', 'railler', 'braiser', 'empester', 'refouler', 'poquer', 'cocoter', 'médire', 'dénigrer')})
known = set(words)
plus = list(dict.fromkeys(x for w in new for x in [w, *sorted(f for f in forms[w] if z(f) >= 1)] if x not in known))
os.makedirs(out, exist_ok=True)
with gzip.open(f'{out}/freq-{L}.txt.gz', 'wt', encoding='utf-8') as fh: fh.write('\n'.join([*words, *plus]) + '\n')
with open(f'{out}/ajouts-{L}.txt', 'w', encoding='utf-8') as fh: fh.write('\n'.join(new) + '\n')
with open(f'{out}/ipa-{L}.tsv', 'w', encoding='utf-8') as fh:
    for w in sorted({x for w in new for x in [w, *forms[w]]} & set(ipa)): fh.write(f'{w}\t{ipa[w]}\n')
