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

from nettoie import nu

try:
    import orjson
    loads = orjson.loads
except ImportError:  # pragma: no cover
    loads = json.loads

LANGS = os.environ.get('LANGUES', 'en es it de pt fr').split()
WORDNETS = {
    'en': 'oewn:2024',
    'es': 'omw-es:1.4',
    'it': 'omw-it:1.4',
    'pt': 'omw-pt:1.4',
    'de': 'odenet:1.4',
    # Pas de wordnet pour le français : WOLF est sous CeCILL-C, qu'on ne mélange pas au fichier CC BY-SA
    # Packs de langues (Open Multilingual Wordnet, licences ouvertes)
    'nl': 'omw-nl:1.4', 'pl': 'omw-pl:1.4', 'sv': 'omw-sv:1.4', 'ro': 'omw-ro:1.4', 'ca': 'omw-ca:1.4', 'el': 'omw-el:1.4',
    'he': 'omw-he:1.4', 'ar': 'omw-arb:1.4', 'th': 'omw-th:1.4', 'ja': 'omw-ja:1.4', 'zh': 'omw-cmn:1.4',
}
WORDNETS = {k: v for k, v in WORDNETS.items() if k in LANGS}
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
    ('animals', ['animal', 'mammal', 'bird', 'insect', 'reptile', 'fish', 'dog', 'cat', 'amphibian', 'livestock']),
    ('nature', ['plant', 'tree', 'flower', 'landform', 'bodies of water', 'nature', 'mountain', 'river', 'sea', 'forest']),
    ('weather', ['weather', 'meteorology', 'climate']),
    ('time', ['time', 'days of the week', 'month', 'season', 'calendar']),
    ('colours', ['color', 'colour']),
    ('clothes', ['clothing', 'clothes', 'footwear', 'headwear', 'garment', 'fashion']),
    ('home', ['furniture', 'room', 'household', 'home', 'house', 'kitchen']),
    ('transport', ['vehicle', 'transport', 'automobile', 'car', 'aircraft', 'watercraft', 'rail transport', 'road transport']),
    ('music', ['music', 'musical instrument', 'singing', 'dance', 'song']),
    ('places', ['building', 'city', 'cities', 'town', 'village', 'architecture', 'landmark']),
    ('jobs', ['occupation', 'profession', 'job']),
    ('sport', ['sport', 'ball games', 'athletics', 'football', 'soccer']),
    ('money', ['money', 'currency', 'currencies', 'finance', 'banking', 'coin']),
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
# Articles donnés dans les listes de formes (noms allemands, « der Kosovo ») : jamais une forme d'un autre mot
NOT_FORMS = {'der', 'die', 'das', 'des', 'dem', 'den', 'ein', 'eine', 'einer', 'eines', 'einem', 'einen', 'the', 'a', 'an'}
CODES_RE = re.compile(rb'"lang_code":\s*"(' + '|'.join(LANGS).encode() + rb')"')
SKIP_FORM_TAGS = {'table-tags', 'inflection-template', 'class', 'romanization', 'auxiliary', 'error-unknown-tag'}
LANG_RE = re.compile(rb'"lang_code":\s*"([a-z]{2,3})"')
SINGLE = re.compile(r"^(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+(?:['’-](?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+)*$")
EXAMPLES = {
    'en': ['happy', 'loved', 'running', 'heart', 'beautiful', 'the', 'could', 'blue'],
    'es': ['feliz', 'cantaba', 'corazón', 'bonita', 'el', 'puedo', 'azul', 'noches'],
    'it': ['felice', 'cantava', 'cuore', 'bella', 'il', 'posso', 'azzurro', 'notti'],
    'de': ['glücklich', 'sang', 'herz', 'liebe', 'leben', 'schöne', 'der', 'kann', 'blau', 'nächte'],
    'pt': ['feliz', 'cantava', 'coração', 'bonita', 'o', 'posso', 'azul', 'noites'],
    'fr': ['heureux', 'chantait', 'cœur', 'belle', 'le', 'peux', 'bleu', 'nuits'],
}


def norm(w):
    return nu(w).replace('’', "'").lower()


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        return {w.strip(): i + 1 for i, w in enumerate(f) if w.strip()}


_FIELD_RE = [(fid, re.compile(r'\b(?:' + '|'.join(re.escape(k) for k in keys) + r')(?:s|es)?\b')) for fid, keys in FIELD_KEYS]


def fields_of(names):
    out = set()
    for name in names:
        n = name.lower()
        for fid, rx in _FIELD_RE:
            if rx.search(n):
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
        self.formof = defaultdict(set)   # forme -> mots du dictionnaire (sens « form of » de ses propres entrées)
        self.forms = defaultdict(set)    # forme -> mots du dictionnaire (listes de formes des autres entrées)
        self.is_lemma = set()            # mots qui ont une entrée à eux, qui n'est pas une forme d'un autre
        self.pos = defaultdict(Counter)
        # Par (mot, nature) : synonymes, antonymes, champs
        self.syn = defaultdict(list)
        self.ant = defaultdict(list)
        self.field = defaultdict(set)

    def known(self, w):
        return w in self.freq


def add_unique(lst, xs):
    for x in xs:
        if x not in lst:
            lst.append(x)


def read_wiktionary(stream, langs):
    n = kept = 0
    for line in stream:
        n += 1
        if n % 1_000_000 == 0:
            print(f'  Wiktionnaire : {n} entrées lues, {kept} gardées', flush=True)
        # Le code de langue peut aussi apparaître dans les traductions : on lit l'entrée et on prend le sien
        if not CODES_RE.search(line):
            continue
        try:
            e = loads(line)
        except Exception:
            continue
        lc = e.get('lang_code')
        L = langs.get(lc)
        if L is None:
            continue
        word = nu(e.get('word') or '')
        if not SINGLE.match(word):
            continue
        w = norm(word)
        p = POS.get(e.get('pos'))
        senses = e.get('senses') or []
        # Nom propre, ou mot écrit avec une majuscule (sauf les noms allemands) : compte peu
        proper = p == 'p' or (word[0] != word[0].lower() and not (lc == 'de' and p == 'n'))
        lemmas = set()
        topics = []
        for s_ in senses:
            for k in ('form_of', 'alt_of'):
                for f in s_.get(k) or []:
                    lw = nu(f.get('word')) if isinstance(f, dict) else None
                    if lw and SINGLE.match(lw):
                        lemmas.add(norm(lw))
            for c in s_.get('categories') or []:
                name = c.get('name') if isinstance(c, dict) else c
                kind = c.get('kind') if isinstance(c, dict) else None
                if name and (kind == 'topical' or name.startswith(f'{lc}:')):
                    topics.append(name.split(':', 1)[-1])
            topics.extend(s_.get('topics') or [])
        form_only = bool(lemmas) and all(s_.get('form_of') or s_.get('alt_of') for s_ in senses)
        if L.known(w):
            kept += 1
            if p:
                # Un nom allemand (écrit avec sa majuscule) l'emporte sur les formes de verbe homonymes (Liebe, liebe)
                de_noun = lc == 'de' and p == 'n' and word[0] != word[0].lower()
                L.pos[w][p] += (0.2 if proper else (4.0 if de_noun else 1.0)) + 0.05 * len(senses)
            for lw in lemmas:
                if lw != w:
                    L.formof[w].add(lw)
            if not form_only and not proper:
                L.is_lemma.add(w)
                if p:
                    L.field[(w, p)] |= fields_of(topics)
                    for holder in [e] + senses:
                        for k, dest in (('synonyms', L.syn), ('antonyms', L.ant)):
                            add_unique(dest[(w, p)], [norm(x['word']) for x in holder.get(k) or []
                                                      if isinstance(x, dict) and x.get('word') and SINGLE.match(x['word'])])
        # Formes fléchies données par l'entrée du mot du dictionnaire
        if not form_only and not proper:
            seen_forms = set()  # une forme répétée dans le tableau (plusieurs personnes) ne compte qu'une fois
            for f in e.get('forms') or []:
                fw = nu(f.get('form') or '')
                tags = set(f.get('tags') or [])
                if tags & SKIP_FORM_TAGS or not SINGLE.match(fw):
                    continue
                fw = norm(fw)
                if fw != w and fw not in NOT_FORMS and fw not in seen_forms and L.known(fw):
                    seen_forms.add(fw)
                    L.forms[fw].add(w)
                    if p:
                        L.pos[fw][p] += 0.5
    print(f'Wiktionnaire : {n} entrées, {kept} gardées')


def read_native(stream, lc, L):
    """Synonymes et contraires du Wiktionnaire de la langue elle-même (fr.wiktionary pour le français…)."""
    n = kept = 0
    for line in stream:
        n += 1
        try:
            e = loads(line)
        except Exception:
            continue
        if e.get('lang_code') != lc:
            continue
        word = nu(e.get('word') or '')
        p = POS.get(e.get('pos'))
        if not SINGLE.match(word) or p not in ('n', 'v', 'a', 'r') or word[0] != word[0].lower() and not (lc == 'de' and p == 'n'):
            continue
        w = norm(word)
        if not L.known(w):
            continue
        kept += 1
        for holder in [e] + (e.get('senses') or []):
            for k, dest in (('synonyms', L.syn), ('antonyms', L.ant)):
                add_unique(dest[(w, p)], [norm(x['word']) for x in holder.get(k) or []
                                          if isinstance(x, dict) and x.get('word') and SINGLE.match(x['word'])])
    print(f'Wiktionnaire {lc} : {n} entrées, {kept} gardées')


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
    for p in {ENGLISH, *WORDNETS.values()}:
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
        # Adjectif satellite (« glad ») : contraires de l'adjectif central de son groupe (« happy » -> « unhappy »)
        if s.pos == 's':
            for h in s.get_related('similar'):
                for sense in h.senses():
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
            if not p:
                continue
            if not L.pos[k]:
                L.pos[k][p] += 1
            L.is_lemma.add(k)
            senses = word.senses()
            if senses:
                add_unique(L.syn[(k, p)], [norm(x) for x in senses[0].synset().lemmas() if SINGLE.match(x) and norm(x) != k])
            for rank, sense in enumerate(senses[:2]):
                ss = sense.synset()
                add_unique(L.ant[(k, p)], [norm(a.word().lemma()) for a in sense.get_related('antonym')])
                ili = ili_of(ss)
                if ili:
                    for ai in ili_ant.get(ili, ()):
                        for t in by_ili.get(ai, ()):
                            add_unique(L.ant[(k, p)], [norm(al) for al in t.lemmas() if SINGLE.match(al) and norm(al) != k])
                    f = ili_field.get(ili)
                    if f and rank == 0:
                        L.field[(k, p)].add(f)
    return sources


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    langs = {lc: Lang(load_freq(freq_dir, lc)) for lc in LANGS}
    read_wiktionary(sys.stdin.buffer, langs)
    # Wiktionnaires des langues elles-mêmes (fichiers donnés en arguments : code=chemin.jsonl.gz)
    natives = []
    for arg in sys.argv[3:]:
        lc, path = arg.split('=', 1)
        with gzip.open(path, 'rb') as fh:
            read_native(fh, lc, langs[lc])
        natives.append(lc)
    sources = read_wordnets(langs)
    for lc, L in langs.items():
        f = L.freq
        rank = lambda x: f.get(x, 1 << 30)
        def main_pos(w):
            c = L.pos.get(w)
            if not c:
                return None
            for p, _ in c.most_common():
                if p in 'nvar':
                    return p
            return None

        lemma = {}
        for w in set(L.formof) | set(L.forms):
            ls = set(L.formof.get(w, ()))
            if w not in L.is_lemma:
                ls |= L.forms.get(w, set())
            ls.discard(w)
            ls = [x for x in ls if x in f or x in L.is_lemma]
            if not ls:
                continue
            ls = sorted(ls, key=rank)[:4]
            # Un mot qui est aussi lui-même un mot du dictionnaire passe en premier (« azzurro »)
            lemma[w] = ([w] if w in L.is_lemma else []) + ls
        syn, ant, field = {}, {}, {}
        for w in L.is_lemma:
            p = main_pos(w)
            if not p:
                continue
            def ok(x):
                return x in f and x != w and x in L.is_lemma and len(x) >= 3
            sy = [x for x in L.syn.get((w, p), []) if ok(x)][:12]
            an = [x for x in L.ant.get((w, p), []) if ok(x)][:6]
            if not an:
                # Le contraire d'un synonyme est un contraire (« big » : « large » -> « small »)
                for x in sy[:4]:
                    an += [y for y in L.ant.get((x, p), []) if ok(y) and y not in sy and y not in an]
                an = an[:6]
            fi = sorted(L.field.get((w, p), set()))
            if sy:
                syn[w] = sy
            if an:
                ant[w] = an
            if fi:
                field[w] = fi
        data = {
            'lemma': lemma,
            'pos': {w: ''.join(p for p, _ in c.most_common()) for w, c in L.pos.items() if c},
            'syn': syn,
            'ant': ant,
            'field': field,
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
                 '- Wiktionnaires ' + ', '.join(natives) + ' (synonymes et contraires), mêmes contributeurs, licence et '
                 'extraction.\n'
                 '- Wordnets :\n' + '\n'.join(sources) + '\n'
                 'Modifications : mots en minuscules, restreints aux listes de fréquence (Leipzig Corpora Collection, '
                 'CC BY 4.0), formes reliées à leur mot du dictionnaire, natures, synonymes, antonymes et champs '
                 'lexicaux regroupés.\n')


if __name__ == '__main__':
    main()
