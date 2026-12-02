"""Lexique des jeux Sort It Out! et Word Match de Sous-titres interactifs.

Pour chaque langue (en, es, it, de, pt, fr), seuls les mots de la liste de fréquence de la langue sont gardés :
  - lemma : forme fléchie -> mot du dictionnaire (« cantaba » -> « cantar », « loved » -> « love ») ;
  - pos   : natures possibles du mot, de la plus courante à la moins courante (codes ci-dessous) ;
  - syn   : synonymes du mot du dictionnaire ; ant : antonymes ;
  - field : champs lexicaux (corps, émotions, nourriture…).

Sources :
  - Wiktionnaire anglais, extrait par wiktextract (kaikki.org), CC BY-SA 4.0 : formes, natures, synonymes,
    antonymes, catégories thématiques ;
  - wordnets ouverts (paquet Python « wn ») : synonymes, antonymes, champs lexicaux par les hyperonymes anglais
    (index interlingue ILI). La licence de chaque wordnet est lue dans ses données.

Le Wiktionnaire est lu sur l'entrée standard (fichier JSONL brut de kaikki.org, décompressé).

Usage : gzip -dc raw-wiktextract-data.jsonl.gz | python export_lex.py dossier_listes_de_frequence dossier_de_sortie
"""
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

import wn

try:
    import orjson
    loads = orjson.loads
except ImportError:  # pragma: no cover
    loads = json.loads

LANGS = ['en', 'es', 'it', 'de', 'pt', 'fr']
WORDNETS = {
    'en': 'oewn:2024',
    'es': 'omw-es:1.4',
    'it': 'omw-it:1.4',
    'pt': 'omw-pt:1.4',
    'de': 'odenet:1.4',
    # Pas de wordnet pour le français : WOLF est sous CeCILL-C, qu'on ne mélange pas au fichier CC BY-SA
}
ENGLISH = 'oewn:2024'

# Natures : n nom, p nom propre, v verbe, a adjectif, r adverbe, o pronom, d déterminant, t article,
# s préposition, c conjonction, u nombre, i interjection
POS = {
    'noun': 'n', 'name': 'p', 'verb': 'v', 'adj': 'a', 'adv': 'r', 'pron': 'o', 'det': 'd', 'article': 't',
    'prep': 's', 'postp': 's', 'conj': 'c', 'num': 'u', 'intj': 'i',
}
WN_POS = {'n': 'n', 'v': 'v', 'a': 'a', 's': 'a', 'r': 'r'}

# Champs lexicaux : mots-clés des catégories thématiques du Wiktionnaire (« es:Colors ») et des sujets des sens
FIELD_KEYS = [
    ('body', ['body part', 'anatomy', 'body']),
    ('feelings', ['emotion', 'feeling']),
    ('family', ['family', 'kinship']),
    ('food', ['food', 'drink', 'beverage', 'fruit', 'vegetable', 'cooking', 'dish', 'meal', 'culinary', 'spice']),
    ('animals', ['animal', 'mammal', 'bird', 'insect', 'reptile', 'zoology', 'fish', 'dog', 'cat', 'amphibian']),
    ('nature', ['plant', 'tree', 'flower', 'landform', 'bodies of water', 'botany', 'nature', 'geography']),
    ('weather', ['weather', 'meteorology', 'climate']),
    ('time', ['time', 'days of the week', 'month', 'season', 'calendar']),
    ('colours', ['color', 'colour']),
    ('clothes', ['clothing', 'clothes', 'footwear', 'headwear', 'garment', 'fashion']),
    ('home', ['furniture', 'room', 'household', 'home', 'house']),
    ('transport', ['vehicle', 'transport', 'automobile', 'car', 'aircraft', 'watercraft', 'nautical', 'rail']),
    ('music', ['music', 'musical instrument', 'singing', 'dance', 'song']),
    ('places', ['place', 'building', 'city', 'cities', 'countries', 'country', 'architecture']),
    ('jobs', ['occupation', 'profession', 'job', 'trade']),
    ('sport', ['sport', 'ball games', 'athletics', 'football', 'soccer']),
    ('money', ['money', 'currenc', 'finance', 'banking', 'business']),
    ('love', ['love', 'romance', 'sexuality', 'marriage']),
]
# Racines anglaises des champs (wordnet) : (lemme, nature, mot attendu dans la définition)
FIELD_ROOTS = [
    ('body', [('body part', 'n', 'part of'), ('external body part', 'n', 'external')]),
    ('feelings', [('feeling', 'n', 'emotion'), ('emotion', 'n', 'feeling')]),
    ('family', [('relative', 'n', 'related'), ('family', 'n', 'parents')]),
    ('food', [('food', 'n', 'solid'), ('beverage', 'n', 'drink'), ('foodstuff', 'n', 'substance')]),
    ('animals', [('animal', 'n', 'living organism')]),
    ('nature', [('plant', 'n', 'living organism'), ('body of water', 'n', 'water'), ('geological formation', 'n', 'geological'),
                ('celestial body', 'n', 'natural objects')]),
    ('weather', [('weather', 'n', 'atmospheric'), ('atmospheric phenomenon', 'n', 'atmosphere'), ('precipitation', 'n', 'water')]),
    ('time', [('time period', 'n', 'time'), ('time unit', 'n', 'unit')]),
    ('colours', [('chromatic color', 'n', 'hue'), ('achromatic color', 'n', 'hue'), ('color', 'n', 'light')]),
    ('clothes', [('clothing', 'n', 'covering'), ('footwear', 'n', 'covering')]),
    ('home', [('furniture', 'n', 'furnishings'), ('room', 'n', 'area within a building')]),
    ('transport', [('vehicle', 'n', 'conveyance'), ('conveyance', 'n', 'transport')]),
    ('music', [('music', 'n', 'sound'), ('musical instrument', 'n', 'musical'), ('song', 'n', 'music')]),
    ('places', [('geographical area', 'n', 'demarcated'), ('building', 'n', 'structure')]),
    ('jobs', [('worker', 'n', 'works'), ('professional', 'n', 'profession')]),
    ('sport', [('sport', 'n', 'exertion')]),
    ('money', [('money', 'n', 'medium of exchange'), ('monetary unit', 'n', 'unit')]),
    ('love', [('love', 'n', 'affection')]),
]
SKIP_FORM_TAGS = {'table-tags', 'inflection-template', 'class', 'romanization', 'auxiliary', 'error-unknown-tag'}
LANG_RE = re.compile(rb'"lang_code":\s*"([a-z]{2,3})"')
SINGLE = re.compile(r"^[^\W\d_]+(?:['’-][^\W\d_]+)*$")
EXAMPLES = {
    'en': ['happy', 'loved', 'running', 'heart', 'beautiful', 'the', 'could', 'blue'],
    'es': ['feliz', 'cantaba', 'corazón', 'bonita', 'el', 'puedo', 'azul', 'noches'],
    'it': ['felice', 'cantava', 'cuore', 'bella', 'il', 'posso', 'azzurro', 'notti'],
    'de': ['glücklich', 'sang', 'herz', 'schöne', 'der', 'kann', 'blau', 'nächte'],
    'pt': ['feliz', 'cantava', 'coração', 'bonita', 'o', 'posso', 'azul', 'noites'],
    'fr': ['heureux', 'chantait', 'cœur', 'belle', 'le', 'peux', 'bleu', 'nuits'],
}


def norm(w):
    return w.replace('’', "'").lower()


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        return {w.strip(): i + 1 for i, w in enumerate(f) if w.strip()}


def fields_of(names):
    out = set()
    for name in names:
        n = name.lower()
        for fid, keys in FIELD_KEYS:
            if any(k in n for k in keys):
                out.add(fid)
    return out


def ili_of(s):
    i = s.ili
    if not i:
        return None
    return i if isinstance(i, str) else i.id


class Lang:
    def __init__(self, freq):
        self.freq = freq
        self.lemma = defaultdict(set)
        self.pos = defaultdict(Counter)
        self.syn = defaultdict(set)
        self.ant = defaultdict(set)
        self.field = defaultdict(set)

    def known(self, w):
        return w in self.freq


def read_wiktionary(stream, langs):
    n = kept = 0
    for line in stream:
        n += 1
        if n % 1_000_000 == 0:
            print(f'  Wiktionnaire : {n} entrées lues, {kept} gardées', flush=True)
        m = LANG_RE.search(line)
        if not m:
            continue
        lc = m.group(1).decode()
        L = langs.get(lc)
        if L is None:
            continue
        try:
            e = loads(line)
        except Exception:
            continue
        if e.get('lang_code') != lc:
            continue
        word = e.get('word') or ''
        if not SINGLE.match(word):
            continue
        w = norm(word)
        p = POS.get(e.get('pos'))
        senses = e.get('senses') or []
        lemmas = set()
        topics = []
        for s in senses:
            for k in ('form_of', 'alt_of'):
                for f in s.get(k) or []:
                    lw = f.get('word') if isinstance(f, dict) else None
                    if lw and SINGLE.match(lw):
                        lemmas.add(norm(lw))
            for c in s.get('categories') or []:
                name = c.get('name') if isinstance(c, dict) else c
                kind = c.get('kind') if isinstance(c, dict) else None
                if name and (kind == 'topical' or name.startswith(f'{lc}:')):
                    topics.append(name.split(':', 1)[-1])
            topics.extend(s.get('topics') or [])
        if not lemmas:
            for holder in [e] + senses:
                for k, dest in (('synonyms', L.syn), ('antonyms', L.ant)):
                    for x in holder.get(k) or []:
                        xw = x.get('word') if isinstance(x, dict) else None
                        if xw and SINGLE.match(xw):
                            dest[w].add(norm(xw))
        if L.known(w):
            kept += 1
            if p:
                # Un mot qui n'est qu'une forme d'un autre compte aussi pour sa nature
                L.pos[w][p] += max(1, len(senses))
            for lw in lemmas:
                if lw != w:
                    L.lemma[w].add(lw)
            if not lemmas:
                L.field[w] |= fields_of(topics)
        # Formes fléchies données par l'entrée du mot du dictionnaire
        if not lemmas:
            for f in e.get('forms') or []:
                fw = f.get('form') or ''
                tags = set(f.get('tags') or [])
                if tags & SKIP_FORM_TAGS or not SINGLE.match(fw):
                    continue
                fw = norm(fw)
                if fw != w and L.known(fw):
                    L.lemma[fw].add(w)
                    if p:
                        L.pos[fw][p] += 1
    print(f'Wiktionnaire : {n} entrées, {kept} gardées')


def field_roots(en):
    roots = {}
    for fid, specs in FIELD_ROOTS:
        for lemma, pos, key in specs:
            found = [s for s in en.synsets(lemma, pos=pos) if key in s.definition()]
            if found:
                roots[found[0].id] = fid
            else:
                print(f'  champ {fid} : racine introuvable {lemma}/{key}')
    return roots


def read_wordnets(langs):
    for p in WORDNETS.values():
        wn.download(p, progress_handler=None)
    en = wn.Wordnet(ENGLISH)
    roots = field_roots(en)
    ili_field, ili_ant = {}, defaultdict(set)
    for s in en.synsets():
        ili = ili_of(s)
        if not ili:
            continue
        seen, todo = {s.id}, [s]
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
    for lc, spec in WORDNETS.items():
        L = langs[lc]
        for l in wn.lexicons():  # noqa: E741
            if f'{l.id}:{l.version}' == spec:
                sources.append(f'{lc}: {l.label} ({spec}), licence {l.license}, {l.url or ""}')
                print(sources[-1])
        w = wn.Wordnet(spec)
        by_ili = defaultdict(list)
        for s in w.synsets():
            if ili_of(s):
                by_ili[ili_of(s)].append(s)
        for word in w.words():
            lemma = word.lemma()
            if not SINGLE.match(lemma):
                continue
            k = norm(lemma)
            if not L.known(k):
                continue
            p = WN_POS.get(word.pos)
            if p and not L.pos[k]:
                L.pos[k][p] += 1
            for rank, sense in enumerate(word.senses()[:2]):
                ss = sense.synset()
                for x in ss.lemmas():
                    if SINGLE.match(x) and norm(x) != k:
                        L.syn[k].add(norm(x))
                for a in sense.get_related('antonym'):
                    L.ant[k].add(norm(a.word().lemma()))
                ili = ili_of(ss)
                if ili:
                    for ai in ili_ant.get(ili, ()):
                        for t in by_ili.get(ai, ()):
                            for al in t.lemmas():
                                if SINGLE.match(al) and norm(al) != k:
                                    L.ant[k].add(norm(al))
                    f = ili_field.get(ili)
                    if f and rank == 0:
                        L.field[k].add(f)
    return sources


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    langs = {lc: Lang(load_freq(freq_dir, lc)) for lc in LANGS}
    read_wiktionary(sys.stdin.buffer, langs)
    sources = read_wordnets(langs)
    for lc, L in langs.items():
        f = L.freq
        rank = lambda x: f.get(x, 1 << 30)
        data = {
            'lemma': {w: sorted(ls, key=rank)[:4] for w, ls in L.lemma.items() if ls},
            'pos': {w: ''.join(p for p, _ in c.most_common()) for w, c in L.pos.items() if c},
            'syn': {w: sorted((x for x in s if x in f and x != w), key=rank)[:12] for w, s in L.syn.items() if w in f},
            'ant': {w: sorted((x for x in s if x in f and x != w), key=rank)[:6] for w, s in L.ant.items() if w in f},
            'field': {w: sorted(s) for w, s in L.field.items() if s},
        }
        data['syn'] = {w: v for w, v in data['syn'].items() if v}
        data['ant'] = {w: v for w, v in data['ant'].items() if v}
        with gzip.open(os.path.join(out, f'lex-{lc}.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        top = sorted(f, key=f.get)[:3000]

        def cover(m):
            return sum(1 for x in top if x in m or any(l in m for l in data['lemma'].get(x, []))) / len(top)

        print(f'{lc} : formes {len(data["lemma"])}, natures {len(data["pos"])}, synonymes {len(data["syn"])}, '
              f'antonymes {len(data["ant"])}, champs {len(data["field"])} ; 3000 plus fréquents : nature {cover(data["pos"]):.0%}, '
              f'lemme {sum(1 for x in top if x in data["lemma"]) / len(top):.0%}, synonymes {cover(data["syn"]):.0%}, '
              f'antonymes {cover(data["ant"]):.0%}, champ {cover(data["field"]):.0%}')
        counts = Counter(x for v in data['field'].values() for x in v)
        print(f'  champs : {dict(sorted(counts.items()))}')
        for x in EXAMPLES.get(lc, []):
            lem = data['lemma'].get(x, [])
            base = lem[0] if lem else x
            print(f'  {x} : lemme {lem}, nature {data["pos"].get(x)}, syn {data["syn"].get(base, [])[:6]}, '
                  f'ant {data["ant"].get(base, [])[:3]}, champ {data["field"].get(base, [])}')
    with open(os.path.join(out, 'SOURCES-LEX.txt'), 'w', encoding='utf-8') as fh:
        fh.write('Lexique des jeux de Sous-titres interactifs (CC BY-SA 4.0).\n'
                 'Sources :\n'
                 '- Wiktionnaire anglais (Wiktionary), contributeurs du Wiktionary, CC BY-SA 4.0, extrait par wiktextract '
                 '(T. Ylonen, LREC 2022) et kaikki.org.\n'
                 '- Wordnets :\n' + '\n'.join(sources) + '\n'
                 'Modifications : mots en minuscules, restreints aux listes de fréquence (Leipzig Corpora Collection, '
                 'CC BY 4.0), formes reliées à leur mot du dictionnaire, natures, synonymes, antonymes et champs '
                 'lexicaux regroupés.\n')


if __name__ == '__main__':
    main()
