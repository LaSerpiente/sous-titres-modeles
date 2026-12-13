"""Complète un dictionnaire publié (dico-v1) sans rien changer d'autre (mêmes sens, même ordre, mêmes liens entre
traductions et définitions) :
- définitions et traductions coupées (« … ») remplacées par leur texte entier (long-map.json.gz de l'export fait avec
  DICO_MAX_LEN plus grand, ou le texte qui le prolonge dans cet export) ;
- noms de métiers de chaque langue (« occ ») : ajoutés avec leurs sens et traductions s'ils manquaient, sinon
  complétés des traductions qui leur manquaient (recherche croisée entre les six langues).

Usage : python3 patch_long_texts.py <dossier dico-v1> <dossier export long> <sortie>
"""
import gzip
import json
import os
import re
import sys


def load(p):
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


LONG = {}


def longer(text, pos, cands):
    if not isinstance(text, str) or not text.endswith('…'):
        return None
    if text in LONG and LONG[text] != text:
        return LONG[text]
    pre = text[:-1].rstrip()
    best = None
    for c in cands or []:
        if not isinstance(c, list) or len(c) < 2 or not isinstance(c[1], str):
            continue
        t = c[1]
        if len(t) > len(text) and t.startswith(pre):
            if best is None or (c[0] == pos and best[0] != pos):
                best = (c[0], t)
    return best[1] if best else None


def patch_lists(old, new, stats):
    for w, lst in old.items():
        for e in lst:
            if isinstance(e, list) and len(e) > 1:
                t = longer(e[1], e[0], new.get(w))
                if t:
                    e[1] = t
                    stats[0] += 1
                elif isinstance(e[1], str) and e[1].endswith('…'):
                    stats[1] += 1


def words_in(texts):
    return {y.strip().lower() for t in texts for y in re.split(r'[,;]', t)}


def main():
    a, b, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    lm = os.path.join(b, 'long-map.json.gz')
    if os.path.exists(lm):
        LONG.update(load(lm))
    print('textes entiers connus :', len(LONG), flush=True)
    for name in sorted(os.listdir(a)):
        if not (name.startswith('dico-') and name.endswith('.json.gz')) or not os.path.exists(os.path.join(b, name)):
            continue
        old, new = load(os.path.join(a, name)), load(os.path.join(b, name))
        stats = [0, 0]
        patch_lists(old.get('def', {}), new.get('def', {}), stats)
        for lang, m in old.get('tr', {}).items():
            patch_lists(m, new.get('tr', {}).get(lang, {}), stats)
        occ = new.get('occ') or []
        added = completed = 0
        for w in occ:
            if not any(w in m for m in new.get('tr', {}).values()):
                continue
            if w not in old.get('def', {}) and new.get('def', {}).get(w):
                # Métier nouveau : ses sens et toutes ses traductions (avec leurs liens), synonymes, prononciation
                old.setdefault('def', {})[w] = new['def'][w]
                for lang, m in new.get('tr', {}).items():
                    if w in m:
                        old.setdefault('tr', {}).setdefault(lang, {})[w] = m[w]
                for k in ('syn', 'ant', 'ipa'):
                    if w in new.get(k, {}) and w not in old.get(k, {}):
                        old.setdefault(k, {})[w] = new[k][w]
                added += 1
                continue
            # Métier connu : les traductions qui lui manquaient, après les siennes (sans lien vers un sens)
            for lang, m in new.get('tr', {}).items():
                if w not in m:
                    continue
                cur = old.setdefault('tr', {}).setdefault(lang, {}).setdefault(w, [])
                have = words_in(x[1] for x in cur if len(x) > 1)
                more = False
                for x in m[w]:
                    if len(x) > 1 and not words_in([x[1]]) <= have:
                        cur.append([x[0], x[1]])
                        have |= words_in([x[1]])
                        more = True
                completed += more
        if occ:
            old['occ'] = occ
        with gzip.open(os.path.join(out, name), 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump(old, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        print(name, 'rallongés', stats[0], '; encore coupés', stats[1], '; métiers ajoutés', added, ', complétés', completed,
              '; taille', os.path.getsize(os.path.join(out, name)), flush=True)


main()
