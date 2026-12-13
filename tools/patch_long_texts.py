"""Rallonge les définitions et traductions coupées (« … ») d'un dictionnaire publié (dico-v1) avec leur texte entier,
pris dans un export fait avec DICO_MAX_LEN plus grand : le reste du dictionnaire ne change pas (mêmes sens, même
ordre, mêmes liens entre traductions et définitions).

Usage : python3 patch_long_texts.py <dossier dico-v1> <dossier export long> <sortie>
"""
import gzip
import json
import os
import sys


def load(p):
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def longer(text, pos, cands):
    if not isinstance(text, str) or not text.endswith('…'):
        return None
    pre = text[:-1].rstrip()
    best = None
    for c in cands or []:
        if not isinstance(c, list) or len(c) < 2 or not isinstance(c[1], str):
            continue
        t = c[1]
        if len(t) > len(pre) and t.startswith(pre) and not t.endswith('…') or (len(t) > len(text) and t.startswith(pre)):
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


def main():
    a, b, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    for name in sorted(os.listdir(a)):
        if not (name.startswith('dico-') and name.endswith('.json.gz')) or not os.path.exists(os.path.join(b, name)):
            continue
        old, new = load(os.path.join(a, name)), load(os.path.join(b, name))
        stats = [0, 0]
        patch_lists(old.get('def', {}), new.get('def', {}), stats)
        for lang, m in old.get('tr', {}).items():
            patch_lists(m, new.get('tr', {}).get(lang, {}), stats)
        # Noms de métiers ajoutés (« watchmaker ») : leurs sens, traductions, synonymes et antonymes, tels quels
        occ = new.get('occ') or []
        added = 0
        for w in occ:
            # Seulement avec une traduction (un métier sans traduction n'aide pas en classe)
            if not new.get('def', {}).get(w) or not any(w in m for m in new.get('tr', {}).values()):
                continue
            had_tr = any(w in m for m in old.get('tr', {}).values())
            if w in old.get('def', {}) and had_tr:
                continue
            old.setdefault('def', {})[w] = new['def'][w]
            for lang, m in new.get('tr', {}).items():
                if w in m:
                    old.setdefault('tr', {}).setdefault(lang, {})[w] = m[w]
            for k in ('syn', 'ant'):
                if w in new.get(k, {}) and w not in old.get(k, {}):
                    old.setdefault(k, {})[w] = new[k][w]
            if w in new.get('ipa', {}) and w not in old.get('ipa', {}):
                old.setdefault('ipa', {})[w] = new['ipa'][w]
            added += 1
        if occ:
            print(name, 'métiers ajoutés ou complétés', added, 'sur', len(occ), ':', ', '.join(occ[:400]), flush=True)
        with gzip.open(os.path.join(out, name), 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump(old, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        print(name, 'rallongés', stats[0], '; encore coupés', stats[1], '; taille', os.path.getsize(os.path.join(out, name)),
              flush=True)


main()
