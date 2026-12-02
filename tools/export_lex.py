"""Lexique pour les jeux Sort It Out! et Word Match de Sous-titres interactifs (prototype).

Pour chaque langue, à partir des wordnets ouverts (paquet Python « wn », MIT) :
  - nature des mots pleins (n nom, v verbe, a adjectif, r adverbe) ;
  - synonymes (mots des mêmes synsets, sens les plus courants d'abord) ;
  - antonymes (relations du wordnet de la langue, ou de l'anglais par l'index interlingue ILI) ;
  - champ lexical (corps, émotions, nourriture, animaux…) d'après les hyperonymes anglais (ILI).
Seuls les mots simples présents dans la liste de fréquence de la langue sont gardés.

La licence de chaque wordnet est lue dans ses données et écrite dans SOURCES-LEX.txt.

Usage : python export_lex.py dossier_listes_de_frequence dossier_de_sortie
"""
import gzip
import json
import os
import sys
from collections import defaultdict

import wn

PROJECTS = {
    'en': ['oewn:2024'],
    'es': ['omw-es:1.4'],
    'it': ['omw-it:1.4'],
    'pt': ['omw-pt:1.4'],
    'de': ['odenet:1.4'],
    'fr': ['omw-fr:1.4'],
}
ENGLISH = 'oewn:2024'
EXAMPLES = {
    'en': ['happy', 'big', 'love', 'night', 'run', 'cold', 'heart', 'beautiful'],
    'es': ['feliz', 'grande', 'amor', 'noche', 'correr', 'frío', 'corazón', 'bonito'],
    'it': ['felice', 'grande', 'amore', 'notte', 'correre', 'freddo', 'cuore', 'bello'],
    'de': ['glücklich', 'groß', 'liebe', 'nacht', 'laufen', 'kalt', 'herz', 'schön'],
    'pt': ['feliz', 'grande', 'amor', 'noite', 'correr', 'frio', 'coração', 'bonito'],
    'fr': ['heureux', 'grand', 'amour', 'nuit', 'courir', 'froid', 'cœur', 'beau'],
}

# Champs lexicaux : (identifiant, [(lemme anglais, nature, mot attendu dans la définition)]) ; un synset appartient au
# champ si l'un de ses hyperonymes (ou lui-même) est l'une de ces racines.
FIELDS = [
    ('body', [('body part', 'n', 'part of'), ('external body part', 'n', 'external')]),
    ('feelings', [('feeling', 'n', 'emotion'), ('emotion', 'n', 'feeling')]),
    ('family', [('relative', 'n', 'related'), ('family', 'n', 'parents')]),
    ('people', [('person', 'n', 'human')]),
    ('food', [('food', 'n', 'nutrient'), ('food', 'n', 'solid'), ('beverage', 'n', 'drink')]),
    ('animals', [('animal', 'n', 'living organism')]),
    ('nature', [('plant', 'n', 'living organism'), ('body of water', 'n', 'water'), ('geological formation', 'n', 'geological'),
                ('celestial body', 'n', 'natural objects')]),
    ('weather', [('weather', 'n', 'atmospheric'), ('atmospheric phenomenon', 'n', 'atmosphere'), ('precipitation', 'n', 'water')]),
    ('time', [('time period', 'n', 'time'), ('time unit', 'n', 'unit')]),
    ('colours', [('chromatic color', 'n', 'hue'), ('achromatic color', 'n', 'hue'), ('color', 'n', 'light')]),
    ('clothes', [('clothing', 'n', 'covering'), ('footwear', 'n', 'covering')]),
    ('home', [('furniture', 'n', 'furnishings'), ('room', 'n', 'area within a building'), ('housing', 'n', 'structures')]),
    ('transport', [('vehicle', 'n', 'conveyance'), ('conveyance', 'n', 'transport')]),
    ('music', [('music', 'n', 'sound'), ('musical instrument', 'n', 'musical'), ('song', 'n', 'music')]),
    ('places', [('geographical area', 'n', 'demarcated'), ('building', 'n', 'structure'), ('location', 'n', 'point or extent')]),
    ('jobs', [('worker', 'n', 'works'), ('professional', 'n', 'profession')]),
    ('sport', [('sport', 'n', 'exertion')]),
    ('money', [('money', 'n', 'medium of exchange'), ('monetary unit', 'n', 'unit')]),
]


def ili_of(s):
    i = s.ili
    if not i:
        return None
    return i if isinstance(i, str) else i.id


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        return {w.strip(): i + 1 for i, w in enumerate(f) if w.strip()}


def field_roots(en):
    roots = {}
    for fid, specs in FIELDS:
        for lemma, pos, key in specs:
            found = [s for s in en.synsets(lemma, pos=pos) if key in s.definition()]
            if not found:
                print(f'  champ {fid} : racine introuvable {lemma}/{key}')
                continue
            s = found[0]
            print(f'  champ {fid} : {lemma} = {s.definition()[:70]}')
            roots[s.id] = fid
    return roots


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for specs in PROJECTS.values():
        for p in specs:
            wn.download(p, progress_handler=None)
    en = wn.Wordnet(ENGLISH)
    roots = field_roots(en)
    # Champ et antonymes de chaque synset anglais, indexés par ILI
    ili_field, ili_ant = {}, defaultdict(set)
    for s in en.synsets():
        ili = ili_of(s)
        if not ili:
            continue
        seen = {s.id}
        todo = [s]
        while todo:
            x = todo.pop()
            if x.id in roots:
                ili_field[ili] = roots[x.id]
                break
            for h in x.get_related('hypernym', 'instance_hypernym'):
                if h.id not in seen:
                    seen.add(h.id)
                    todo.append(h)
        for sense in s.senses():
            for a in sense.get_related('antonym'):
                ai = ili_of(a.synset())
                if ai:
                    ili_ant[ili].add(ai)
    sources = []
    for lang, specs in PROJECTS.items():
        lex_info = [l for l in wn.lexicons() if f'{l.id}:{l.version}' in specs]
        for l in lex_info:
            sources.append(f'{lang}: {l.label} ({l.id}:{l.version}) - licence {l.license} - {l.url or ""}')
            print(sources[-1])
        w = wn.Wordnet(specs[0])
        freq = load_freq(freq_dir, lang)
        ok = lambda x: ' ' not in x and '_' not in x and x.lower() in freq
        by_ili = defaultdict(list)
        for s in w.synsets():
            if ili_of(s):
                by_ili[ili_of(s)].append(s)
        pos, syn, ant, field = {}, {}, {}, {}
        for word in w.words():
            lemma = word.lemma()
            if not ok(lemma):
                continue
            k = lemma.lower()
            pos[k] = ''.join(sorted(set(pos.get(k, '') + {'s': 'a'}.get(word.pos, word.pos))))
            syns, ants, fields = [], [], []
            for sense in word.senses()[:3]:
                ss = sense.synset()
                for x in ss.lemmas():
                    if ok(x) and x.lower() != k and x.lower() not in syns:
                        syns.append(x.lower())
                for a in sense.get_related('antonym'):
                    al = a.word().lemma()
                    if ok(al) and al.lower() not in ants:
                        ants.append(al.lower())
                ili = ili_of(ss)
                if ili:
                    for ai in ili_ant.get(ili, ()):
                        for t in by_ili.get(ai, ()):
                            for al in t.lemmas():
                                if ok(al) and al.lower() not in ants and al.lower() != k:
                                    ants.append(al.lower())
                    f = ili_field.get(ili)
                    if f and f not in fields:
                        fields.append(f)
            if syns:
                syn[k] = sorted(set(syn.get(k, [])) | set(syns), key=lambda x: freq.get(x, 1 << 30))[:12]
            if ants:
                ant[k] = sorted(set(ant.get(k, [])) | set(ants), key=lambda x: freq.get(x, 1 << 30))[:6]
            if fields:
                field[k] = sorted(set(field.get(k, [])) | set(fields))
        data = {'pos': pos, 'syn': syn, 'ant': ant, 'field': field}
        with gzip.open(os.path.join(out, f'lex-{lang}.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        top = sorted(freq, key=freq.get)[:3000]
        cover = lambda m: sum(1 for x in top if x in m) / len(top)
        print(f'{lang} : {len(pos)} mots, {len(syn)} avec synonymes, {len(ant)} avec antonymes, {len(field)} avec champ ; '
              f'parmi les 3000 plus fréquents : nature {cover(pos):.0%}, synonymes {cover(syn):.0%}, '
              f'antonymes {cover(ant):.0%}, champ {cover(field):.0%}')
        for x in EXAMPLES.get(lang, []):
            print(f'  {x} : nature {pos.get(x)}, syn {syn.get(x, [])[:6]}, ant {ant.get(x, [])}, champ {field.get(x, [])}')
        counts = defaultdict(int)
        for fs in field.values():
            for x in fs:
                counts[x] += 1
        print(f'  champs : {dict(sorted(counts.items()))}')
    with open(os.path.join(out, 'SOURCES-LEX.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(sources) + '\n')


if __name__ == '__main__':
    main()
