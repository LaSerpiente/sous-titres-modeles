"""Paquets de définitions hors ligne de Sous-titres interactifs : tout ce que chaque Wiktionnaire dit des mots des six
langues (sens, précisions d'usage, exemples traduits, formes fléchies et leur mot de base, prononciation).

Un paquet par édition du Wiktionnaire et par langue des mots : wk-<édition>-<langue>.wkp (wk-fr-en : les mots anglais
décrits en français par le Wiktionnaire français). Mots retenus : ceux des listes de fréquence (freq-<langue>.txt.gz,
toutes leurs lignes), les mots de base de leurs formes fléchies, et les expressions de 2 à 6 mots faites de ces mots.

Sources : Wiktionnaire (contributeurs du Wiktionary, CC BY-SA 4.0), extraits par wiktextract (T. Ylonen, LREC 2022)
et publiés par kaikki.org.

Format .wkp (lecture par morceaux, sans tout charger) :
  « WKP1 », u32 longueur de l'index, index zlib (lignes « mot<TAB>morceau<TAB>rang »), u32 nombre de morceaux,
  u32 position de chaque morceau (+ fin), puis les morceaux : zlib d'un tableau JSON d'articles.
  Article : {"w": mot, "i": [prononciations], "g": [{"p": nature, "t": titre de la section, "f": 1 si forme fléchie,
  "s": [[définition, profondeur, mot de base ou "", [[exemple, traduction], …]], …]}, …]}

Usage : python export_wikt_pack.py <dossier des listes de fréquence> <sortie> <édition>=<fichier.jsonl.gz> …
        (en=- : l'édition anglaise sur l'entrée standard)
"""
import gzip
import json
import os
import re
import struct
import sys
import zlib
from collections import defaultdict

from nettoie import nu

try:
    import orjson
    loads = orjson.loads
except ImportError:  # pragma: no cover
    loads = json.loads

LANGS = os.environ.get('LANGUES', 'en es it de pt fr').split()
MAX_SENSES = 40
MAX_EX = 3
MAX_GLOSS = 600
MAX_EXAMPLE = 300
BLOCK = 48 * 1024
CODES = re.compile(rb'"lang_code":\s*"(' + '|'.join(LANGS).encode() + rb')"')
TOKEN = r"(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+(?:['’-](?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+)*"
PHRASE = re.compile(rf"^{TOKEN}(?:(?: |(?<=['’])){TOKEN}){{1,5}}$")


def norm(w):
    return w.replace('’', "'").lower()


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        return {norm(w.strip()) for w in f if w.strip()}


def wanted(w, words):
    k = norm(w)
    if k in words:
        return True
    if ' ' in k and PHRASE.match(k):
        toks = [t for t in re.split(r"[ ]|(?<=['])", k) if t]
        return len(toks) <= 6 and all(t in words or t.rstrip("'") in words for t in toks)
    return False


def squash(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def gloss_of(s):
    # Le texte avec ses précisions d'usage (« (transitive) To… », « (Figuré) … ») ; le dernier niveau d'un sens imbriqué
    raw = s.get('raw_glosses') or []
    gl = s.get('glosses') or []
    g = squash(raw[-1] if raw else (gl[-1] if gl else ''))
    if not raw:
        tags = [squash(t) for t in (s.get('raw_tags') or []) if t]
        if tags and g and not g.startswith('('):
            g = f"({', '.join(tags)}) {g}"
    if len(g) > MAX_GLOSS:
        g = g[:MAX_GLOSS].rsplit(' ', 1)[0] + '…'
    return g, max(0, len(gl) - 1)


def examples_of(s):
    out = []
    for e in s.get('examples') or []:
        t = squash(e.get('text'))
        if not t or len(t) > MAX_EXAMPLE:
            continue
        tr = squash(e.get('translation') or e.get('english') or '')
        out.append([t, tr[:MAX_EXAMPLE]])
        if len(out) >= MAX_EX:
            break
    return out


def main():
    freq_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    words = {l: load_freq(freq_dir, l) for l in LANGS}
    for l in LANGS:
        print(l, len(words[l]), 'mots fréquents', flush=True)
    for arg in sys.argv[3:]:
        ed, path = arg.split('=', 1)
        fh = sys.stdin.buffer if path == '-' else gzip.open(path, 'rb')
        # langue -> mot -> [groupes]
        data = {l: defaultdict(list) for l in LANGS}
        ipa = {l: defaultdict(list) for l in LANGS}
        lemmas = {l: set() for l in LANGS}
        n = 0
        for line in fh:
            m = CODES.search(line)
            if not m:
                continue
            wl = m.group(1).decode()
            try:
                e = loads(line)
            except Exception:  # noqa: BLE001
                continue
            if e.get('lang_code') != wl:
                continue
            w = nu(e.get('word') or '')
            if not w or not wanted(w, words[wl]):
                continue
            senses = []
            forms = 0
            for s in e.get('senses') or []:
                g, depth = gloss_of(s)
                if not g:
                    continue
                fo = s.get('form_of') or s.get('alt_of') or []
                base = nu(fo[0].get('word') or '') if fo and isinstance(fo[0], dict) else ''
                if base:
                    forms += 1
                    lemmas[wl].add(norm(base))
                senses.append([g, depth, base, examples_of(s)])
                if len(senses) >= MAX_SENSES:
                    break
            if not senses:
                continue
            grp = {'p': e.get('pos') or '', 's': senses}
            if e.get('pos_title'):
                grp['t'] = e['pos_title']
            if forms == len(senses):
                grp['f'] = 1
            data[wl][w].append(grp)
            for snd in e.get('sounds') or []:
                x = snd.get('ipa')
                if x and x not in ipa[wl][w] and len(ipa[wl][w]) < 3:
                    ipa[wl][w].append(x)
            n += 1
            if n % 100000 == 0:
                print(ed, n, 'articles', flush=True)
        for wl in LANGS:
            entries = sorted(data[wl].items(), key=lambda kv: norm(kv[0]))
            if not entries:
                continue
            write(os.path.join(out_dir, f'wk-{ed}-{wl}.wkp'), entries, ipa[wl])
            print(f'wk-{ed}-{wl} : {len(entries)} mots', flush=True)


def write(path, entries, ipa):
    blocks, index = [], []
    cur, size = [], 0
    for w, groups in entries:
        art = {'w': w, 'g': groups}
        if ipa.get(w):
            art['i'] = ipa[w]
        js = json.dumps(art, ensure_ascii=False, separators=(',', ':'))
        index.append(f'{w}\t{len(blocks)}\t{len(cur)}')
        cur.append(js)
        size += len(js)
        if size >= BLOCK:
            blocks.append(zlib.compress(('[' + ','.join(cur) + ']').encode(), 9))
            cur, size = [], 0
    if cur:
        blocks.append(zlib.compress(('[' + ','.join(cur) + ']').encode(), 9))
    idx = zlib.compress('\n'.join(index).encode(), 9)
    with open(path, 'wb') as f:
        f.write(b'WKP1')
        f.write(struct.pack('<I', len(idx)))
        f.write(idx)
        f.write(struct.pack('<I', len(blocks)))
        pos = 0
        offs = []
        for b in blocks:
            offs.append(pos)
            pos += len(b)
        offs.append(pos)
        f.write(struct.pack(f'<{len(offs)}I', *offs))
        for b in blocks:
            f.write(b)
    print(path, os.path.getsize(path) // 1024, 'Ko', flush=True)


if __name__ == '__main__':
    main()
