"""Conjugaisons pour Tense Detective (Sous-titres interactifs) : de chaque forme de verbe, son infinitif et son temps.

Pour chaque langue de chanson (en, es, it, de, pt, fr), les verbes du Wiktionnaire anglais dont l'infinitif est parmi
les TOP mots les plus fréquents ; de leurs tableaux de conjugaison, seules les formes d'un mot présentes dans la liste
de fréquence sont gardées (les formes jamais employées ne servent à rien et alourdiraient le fichier).

Sortie : conj-<langue>.json.gz = {"forms": {forme: [[infinitif, [temps…]], …]}} ; temps (codes communs à toutes les
langues) : inf infinitif, ger gérondif ou participe présent, pp participe passé, pres présent, impf imparfait,
pret prétérit (passé simple, pretérito indefinido, past simple), fut futur, cond conditionnel, plup plus-que-parfait
simple (portugais), subj subjonctif présent, subjimpf subjonctif imparfait, subjfut subjonctif futur, imp impératif,
k1 / k2 subjonctif I / II (allemand).

pers-<langue>.json.gz (es, it, de, pt, fr) = {"pers": {infinitif: {temps: [je, tu, il, nous, vous, ils]}},
"aux": {infinitif: auxiliaire des temps composés}} : les formes de chaque personne, pour traduire un verbe conjugué
(« she plays » : elle joue) ; impératif [_, tu, _, nous, vous, _] ; participe passé et gérondif en une forme [x].

Source (CC BY-SA 4.0) : Wiktionnaire anglais, contributeurs du Wiktionnaire, extrait par wiktextract (kaikki.org).

Usage : gzip -dc raw-wiktextract-data.jsonl.gz | python export_conj.py dossier_listes_de_frequence sortie
"""
import gzip
import json
import os
import re
import sys
from collections import defaultdict

try:
    import orjson
    loads = orjson.loads
except ImportError:  # pragma: no cover
    loads = json.loads

LANGS = ['en', 'es', 'it', 'de', 'pt', 'fr']
TOP = int(os.environ.get('CONJ_TOP', '30000'))
CODES_RE = re.compile(rb'"lang_code":\s*"(en|es|it|de|pt|fr)"')
VERB_RE = re.compile(rb'"pos":\s*"verb"')
WORD = re.compile(r"^[^\W\d_]+(?:['’-][^\W\d_]+)*$")
SKIP_TAGS = {'obsolete', 'archaic', 'dated', 'rare', 'nonstandard', 'dialectal', 'table-tags', 'inflection-template',
             'class', 'romanization', 'multiword-construction', 'perfect', 'pluperfect-perfect',
             'error-unknown-tag', 'misspelling', 'abbreviation', 'contraction'}
EXAMPLES = {
    'en': ['runs', 'ran', 'run', 'running', 'went', 'gone', 'been', 'said', 'loved', 'was', 'had', 'is'],
    'fr': ['chante', 'chantait', 'chanta', 'chantera', 'chanterait', 'chanté', 'chantant', 'fut', 'ai', 'avait', 'sois', 'serait', 'sera', 'fût', 'eu', 'allé'],
    'es': ['canto', 'cantaba', 'cantó', 'cantaré', 'cantaría', 'cante', 'cantara', 'cantado', 'cantando', 'he', 'fui', 'será', 'sería', 'tendría', 'hubiera', 'estoy'],
    'it': ['canto', 'cantavo', 'cantò', 'canterò', 'canterei', 'canti', 'cantato', 'cantando', 'ho', 'hai', 'è', 'fu', 'sarà', 'sarei', 'fosse', 'sto'],
    'de': ['singe', 'sang', 'gesungen', 'singend', 'sänge', 'habe', 'hatte', 'würde', 'wird', 'ist', 'wäre', 'hätte', 'geworden'],
    'pt': ['canto', 'cantava', 'cantei', 'cantara', 'cantarei', 'cantaria', 'cante', 'cantasse', 'cantado', 'cantando', 'será', 'seria', 'fosse', 'tinha', 'tenho', 'estou'],
}


def norm(w):
    return w.replace('’', "'").lower()


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        words = [norm(w.strip()) for w in f if w.strip()]
    return {w: i + 1 for i, w in enumerate(words)}


def code(tags, lang):
    """Temps d'une forme d'après les étiquettes du tableau de conjugaison ; None : forme à laisser."""
    t = set(tags)
    if t & SKIP_TAGS:
        return None
    if 'infinitive' in t:
        return 'inf'
    if 'gerund' in t:
        return 'ger'
    if 'participle' in t:
        if 'past' in t or 'perfect' in t:
            return 'pp'
        if 'present' in t:
            return 'ger'
        return None
    if 'imperative' in t:
        return 'imp'
    if 'subjunctive-i' in t:
        return 'k1'
    if 'subjunctive-ii' in t:
        return 'k2'
    if 'subjunctive' in t:
        if lang == 'de':
            return 'k2' if t & {'past', 'preterite', 'imperfect'} else 'k1'
        if t & {'imperfect', 'past', 'preterite'}:
            return 'subjimpf'
        if 'future' in t:
            return 'subjfut'
        if 'pluperfect' in t:
            return None
        return 'subj'
    if 'conditional' in t:
        return 'cond'
    if 'future' in t:
        return 'fut'
    if 'pluperfect' in t:
        return 'plup'
    if 'imperfect' in t:
        return 'impf'
    if 'preterite' in t or 'historic' in t or 'past' in t:
        return 'pret'
    if 'present' in t:
        return 'pres'
    return None


PERS_LANGS = ['es', 'it', 'de', 'pt', 'fr']
PERS_TOP = int(os.environ.get('PERS_TOP', '20000'))
PERS_CODES = {'pres', 'impf', 'pret', 'fut', 'cond', 'subj', 'subjimpf', 'imp'}
PRON = {'que', "qu'", 'je', "j'", 'tu', 'il', 'elle', 'on', 'nous', 'vous', 'ils', 'elles', 'il/elle/on', 'ils/elles',
        'yo', 'tú', 'él', 'ella', 'usted', 'nosotros', 'vosotros', 'ellos', 'ustedes', 'io', 'lui', 'lei', 'noi', 'voi',
        'loro', 'ich', 'du', 'er', 'sie', 'es', 'wir', 'ihr', 'eu', 'ele', 'ela', 'você', 'nós', 'vós', 'eles', 'elas',
        'che', 'dass', 'que', 'ne', "n'"}


def person(tags):
    """Rang de la personne (0 à 5) d'après les étiquettes ; None sans personne."""
    t = set(tags)
    p = 0 if 'first-person' in t else 1 if 'second-person' in t else 2 if 'third-person' in t else None
    if p is None:
        return None
    if 'plural' in t:
        return p + 3
    if 'singular' in t:
        return p
    return None


def clean_form(w):
    """« que je parle » : parle ; « parle ! » : parle."""
    w = w.strip().strip('!¡?¿').strip()
    parts = w.split(' ')
    while len(parts) > 1 and norm(parts[0]) in PRON:
        parts = parts[1:]
    if len(parts) == 1 and "'" in parts[0] and norm(parts[0].split("'")[0] + "'") in PRON:
        parts = [parts[0].split("'", 1)[1]]
    return norm(' '.join(parts))


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    freqs = {lc: load_freq(freq_dir, lc) for lc in LANGS}
    forms = {lc: defaultdict(lambda: defaultdict(set)) for lc in LANGS}
    tagsets = {lc: defaultdict(int) for lc in LANGS}
    pers = {lc: {} for lc in PERS_LANGS}
    auxs = {lc: {} for lc in PERS_LANGS}
    n = verbs = 0
    for line in sys.stdin.buffer:
        n += 1
        if n % 1_000_000 == 0:
            print(f'  {n} entrées lues, {verbs} verbes', flush=True)
        if not VERB_RE.search(line) or not CODES_RE.search(line):
            continue
        try:
            e = loads(line)
        except Exception:
            continue
        lc = e.get('lang_code')
        if lc not in freqs or e.get('pos') != 'verb':
            continue
        lemma = norm((e.get('word') or '').strip())
        if not WORD.match(lemma):
            continue
        # Entrée d'une forme (« cantavo » : first-person singular imperfect indicative of cantare) : précieuse pour
        # les langues dont les tableaux de conjugaison ne sont pas développés (italien)
        senses = e.get('senses') or []
        if lemma in freqs[lc]:
            for s in senses:
                for fo in s.get('form_of') or []:
                    base = norm((fo.get('word') or '').strip())
                    # « avere and (obsolete) havere » : le premier verbe
                    if ' ' in base and base.split(' ')[0] in freqs[lc]:
                        base = base.split(' ')[0]
                    r = freqs[lc].get(base)
                    if r is None or r > TOP or not WORD.match(base):
                        continue
                    c = code(s.get('tags') or [], lc)
                    if c:
                        forms[lc][lemma][base].add(c)
        if senses and all(s.get('form_of') or 'form-of' in (s.get('tags') or []) for s in senses):
            continue
        rank = freqs[lc].get(lemma)
        if rank is None or rank > TOP:
            continue
        verbs += 1
        forms[lc][lemma][lemma].add('inf')
        if lc in pers and rank <= PERS_TOP and lemma not in pers[lc]:
            table = {}
            for f in e.get('forms') or []:
                tags = f.get('tags') or []
                raw = (f.get('form') or '').strip()
                if not raw:
                    continue
                if 'auxiliary' in tags and lemma not in auxs[lc]:
                    auxs[lc][lemma] = norm(raw)
                    continue
                c = code(tags, lc)
                if c is None:
                    continue
                w = clean_form(raw)
                if not w or not all(WORD.match(x) for x in w.split(' ')):
                    continue
                if c in ('pp', 'ger'):
                    # Participe passé : le masculin singulier (le premier donné)
                    if c not in table and not ({'feminine', 'plural'} & set(tags)):
                        table[c] = [w]
                    continue
                if c not in PERS_CODES:
                    continue
                p = person(tags)
                if p is None:
                    continue
                row = table.setdefault(c, [''] * 6)
                if not row[p]:
                    row[p] = w
            if table:
                pers[lc][lemma] = table
        for f in e.get('forms') or []:
            w = norm((f.get('form') or '').strip())
            if not w or not WORD.match(w) or w not in freqs[lc]:
                continue
            tags = f.get('tags') or []
            c = code(tags, lc)
            if len(tagsets[lc]) < 4000:
                tagsets[lc][(' '.join(sorted(tags)), c)] += 1
            if c:
                forms[lc][w][lemma].add(c)
    print(f'{n} entrées, {verbs} verbes', flush=True)
    for lc in LANGS:
        # Une forme d'un autre verbe n'est pas aussi un infinitif (« was », « is » : formes de « be »)
        for w, by in forms[lc].items():
            if w in by and by[w] == {'inf'} and any(l != w for l in by):
                del by[w]
        # Le verbe le plus fréquent d'abord (« suis » : être avant suivre)
        rank = freqs[lc]
        data = {'forms': {w: [[l, sorted(cs)] for l, cs in sorted(by.items(), key=lambda kv: (rank.get(kv[0], 10**9), kv[0]))]
                          for w, by in forms[lc].items()}}
        path = os.path.join(out, f'conj-{lc}.json.gz')
        with gzip.open(path, 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        print(f'{lc} : {os.path.getsize(path) / 1e6:.2f} Mo, {len(data["forms"])} formes', flush=True)
        for x in EXAMPLES.get(lc, []):
            print(f'  {x} : {data["forms"].get(x)}')
        # Étiquettes les plus courantes, pour vérifier la correspondance
        for (ts, c), k in sorted(tagsets[lc].items(), key=lambda kv: -kv[1])[:45]:
            print(f'    {k:7d}  {c or "-":8s} {ts}')
    for lc in PERS_LANGS:
        path = os.path.join(out, f'pers-{lc}.json.gz')
        with gzip.open(path, 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump({'pers': pers[lc], 'aux': auxs[lc]}, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        print(f'{lc} : personnes {os.path.getsize(path) / 1e6:.2f} Mo, {len(pers[lc])} verbes, {len(auxs[lc])} auxiliaires', flush=True)
        for x in {'fr': ['parier', 'jouer', 'faire', 'devenir', 'être', 'avoir', 'aller'], 'es': ['jugar', 'ser'],
                  'it': ['giocare', 'essere'], 'de': ['spielen', 'sein'], 'pt': ['jogar', 'ser']}.get(lc, []):
            print(f'  {x} : {pers[lc].get(x)} aux {auxs[lc].get(x)}')
    with open(os.path.join(out, 'SOURCES-CONJ.txt'), 'w', encoding='utf-8') as fh:
        fh.write('Conjugaisons de Tense Detective, Sous-titres interactifs (CC BY-SA 4.0).\n'
                 'Source : Wiktionnaire anglais (Wiktionary), contributeurs du Wiktionnaire, CC BY-SA 4.0, extrait par '
                 'wiktextract (T. Ylonen, LREC 2022) et kaikki.org.\n'
                 'Modifications : verbes parmi les plus fréquents (Leipzig Corpora Collection, CC BY 4.0), formes d\'un '
                 'mot employées dans la liste de fréquence, temps réduits à des codes communs aux six langues.\n')


if __name__ == '__main__':
    main()
