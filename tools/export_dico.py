"""Dictionnaire de la fiche vocabulaire de Sous-titres interactifs : définitions, traductions et prononciations.

Pour chaque langue de chanson (en, es, it, de, pt, fr), seuls les mots du dictionnaire (pas les formes fléchies)
parmi les TOP mots les plus fréquents de la liste de fréquence sont gardés :
  - def : définitions dans la langue elle-même, jusqu'à 3 sens [[nature, définition], …] (« house » : a structure
          serving as an abode…) ;
  - tr  : traductions vers les autres langues, par langue d'arrivée, même forme (tr.fr.house = [["n", "Maison…"]]) ;
  - ipa : prononciations en alphabet phonétique international (anglais : britannique puis américain).

Sources (CC BY-SA 4.0, contributeurs du Wiktionnaire, extraits par wiktextract, kaikki.org) :
  - Wiktionnaire anglais (fichier brut, sur l'entrée standard) : définitions anglaises des mots anglais, définitions
    anglaises des mots des autres langues (= traductions vers l'anglais), prononciations ;
  - Wiktionnaire de chaque autre langue (fichiers code=chemin.jsonl.gz en arguments) : définitions des mots de cette
    langue (fr.wiktionary pour le français), et définitions dans cette langue des mots des autres langues
    (= traductions vers cette langue : « house » sur fr.wiktionary donne « Maison »).

Usage : gzip -dc raw-wiktextract-data.jsonl.gz | python export_dico.py dossier_listes_de_frequence sortie fr=fr.jsonl.gz …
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
TOP = int(os.environ.get('DICO_TOP', '30000'))
MAX_SENSES = 3
MAX_TR = 2
MAX_LEN = 90
POS = {
    'noun': 'n', 'verb': 'v', 'adj': 'a', 'adv': 'r', 'pron': 'o', 'det': 'd', 'article': 't',
    'prep': 's', 'postp': 's', 'conj': 'c', 'num': 'u', 'intj': 'i', 'phrase': 'x', 'prep_phrase': 'x', 'name': 'p',
}
# Noms propres gardés (jours, mois, villes, pays : « Sunday ») sauf les prénoms et noms de famille
PERSON = re.compile(r'given name|surname|family name|forename|patronymic|nickname|diminutive of'
                    r'|prénom|nom de famille|patronyme|nombre de pila|apellido|nombre propio de (?:varón|mujer)'
                    r'|vorname|nachname|familienname|cognome|nome proprio di persona|prenome|sobrenome', re.I)
# Sens à garder en dernier : vieillis, rares, régionaux, familiers
LATE_TAGS = {'obsolete', 'archaic', 'dated', 'rare', 'historical', 'nonstandard', 'dialectal', 'slang', 'vulgar',
             'derogatory', 'offensive', 'humorous', 'jargon', 'regional'}
# Notes d'usage plutôt que définitions
USAGE = re.compile(r'^(As an? (intransitive|transitive|ergative|reflexive|auxiliary)\b|Used (other than|to form|in the)\b|'
                   r'Often (followed|with|used)\b|Followed by\b|With\b)', re.I)
CODES_RE = re.compile(rb'"lang_code":\s*"(en|es|it|de|pt|fr)"')
SINGLE = re.compile(r"^[^\W\d_]+(?:['’-][^\W\d_]+)*$")
# Expressions de 2 à 4 mots (« look like », « au fond », « give up ») : chaque mot parmi les plus fréquents
TOKEN = r"[^\W\d_]+(?:['’-][^\W\d_]+)*"
PHRASE = re.compile(rf"^{TOKEN}(?:(?: |(?<=['’])){TOKEN}){{1,3}}$")
EXAMPLES = {
    'en': ['house', 'happy', 'run', 'heart', 'lonely', 'rule', 'look', 'look like', 'give up'],
    'es': ['casa', 'feliz', 'corazón', 'cantar'],
    'it': ['casa', 'felice', 'cuore', 'cantare'],
    'de': ['haus', 'glücklich', 'herz', 'singen'],
    'pt': ['casa', 'feliz', 'coração', 'cantar'],
    'fr': ['maison', 'heureux', 'cœur', 'chanter', 'fond', 'au fond', "qu'on se le dise"],
}


def norm(w):
    return w.replace('’', "'").lower()


ALL = {}


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        words = [w.strip() for w in f if w.strip()]
    ALL[lang] = set(words[:TOP * 2])
    return {w: i + 1 for i, w in enumerate(words[:TOP])}


# Expressions sans intérêt pour une fiche : qui commencent ou finissent par un pronom personnel ou un possessif
# (« you know », « give me », « je suis », « c'est moi ») ou contiennent une interjection (« oh yeah ») ; les verbes
# pronominaux (« se lever ») restent.
PRON = {
    'en': {'i', 'me', 'you', 'he', 'him', 'she', 'her', 'it', 'we', 'us', 'they', 'them', 'my', 'your', 'his', 'its', 'our',
           'their', "i'm", "you're", "it's", "that's", "he's", "she's", "we're", "they're", "i've", "i'll", "don't"},
    'fr': {'je', "j'", 'tu', 'il', 'elle', 'on', 'nous', 'vous', 'ils', 'elles', 'moi', 'toi', 'lui', 'me', "m'", 'te',
           "t'", "c'est", 'mon', 'ma', 'mes', 'ton', 'ta', 'tes'},
    'es': {'yo', 'tú', 'tu', 'él', 'ella', 'nosotros', 'vosotros', 'ellos', 'ellas', 'me', 'te', 'mi', 'mis', 'tus'},
    'it': {'io', 'tu', 'lui', 'lei', 'noi', 'voi', 'loro', 'mi', 'ti', 'me', 'te', 'mio', 'mia', 'tuo', 'tua'},
    'de': {'ich', 'du', 'er', 'sie', 'es', 'wir', 'ihr', 'mich', 'dich', 'mir', 'dir', 'mein', 'dein', 'meine', 'deine'},
    'pt': {'eu', 'tu', 'ele', 'ela', 'nós', 'eles', 'elas', 'me', 'te', 'meu', 'minha', 'teu', 'tua'},
}
INTERJ = {'oh', 'ah', 'yeah', 'hey', 'ooh', 'yo', 'uh', 'eh', 'ay', 'oi', 'ouais', 'hé', 'olé', 'baby', 'bébé'}


# Article suivi d'un seul mot (« le grand », « le dise ») : pas une expression à apprendre
# (articles définis seulement : « a little », « un peu » restent)
ARTICLES = {'le', 'la', 'les', "l'", 'the', 'el', 'los', 'las', 'il', 'lo', 'gli', 'i', 'der', 'die', 'das', 'den', 'dem',
            'o', 'os', 'as'}


def bad_phrase(w, lang):
    toks = w.split(' ')
    if len(toks) == 2 and toks[0] in ARTICLES:
        return True
    pron = PRON.get(lang, set())

    def is_pron(t):
        return t in pron or (("'" in t) and t.split("'")[0] + "'" in pron)

    return is_pron(toks[0]) or is_pron(toks[-1]) or any(t in INTERJ for t in toks)


def known_phrase(w, lang):
    """Expression dont chaque mot est courant (« au fond » ; « qu'on » compte pour « qu' » + « on »)."""
    if ' ' not in w or not PHRASE.match(w):
        return False
    if not 2 <= len(w.split(' ')) <= 4:
        return False
    toks = [t for t in re.split(r"[ ]|(?<=['’])", w) if t]
    return all(t in ALL[lang] or t.rstrip("'’") in ALL[lang] for t in toks)


# Sens vulgaires ou injurieux : le mot est gardé, mais signalé au professeur (liste « vul » du dictionnaire). Étiquettes
# des sens, étiquettes libres, et catégories précises du Wiktionnaire (« English vulgarities », « … offensive terms » ;
# pas « … derived from Vulgar Latin »)
VUL_TAGS = {'vulgar', 'offensive', 'derogatory', 'slur', 'pejorative', 'ethnic-slur'}
VUL_RAW = re.compile(r'vulgar|vulgaire|injurieu|insult|offensive|p[ée]jorati|derogator', re.I)
VUL_CAT = re.compile(r'vulgarities|offensive terms|derogatory terms|slurs|swear ?words|terms of abuse|insults|pejoratives?\b',
                     re.I)


def is_vulgar(s):
    tags = set(s.get('tags') or [])
    if tags & VUL_TAGS:
        return True
    if any(isinstance(t, str) and VUL_RAW.search(t) and 'latin' not in t.lower() for t in s.get('raw_tags') or []):
        return True
    cats = [t if isinstance(t, str) else (t.get('name') or '') if isinstance(t, dict) else '' for t in s.get('categories') or []]
    return any(VUL_CAT.search(c) for c in cats)


# Définitions qui renvoient ailleurs au lieu de définir (Wiktionnaire italien : « casa ( approfondimento) »)
SKIP_GLOSS = re.compile(r'\b(approfondimento|citazioni|etimologia|vedi anche|see also|voir aussi)\b', re.I)


def clean(g):
    g = re.sub(r'\s+', ' ', g or '').strip()
    if SKIP_GLOSS.search(g):
        return ''
    # Numéros d'homonymes (« Corazón₂ ») et renvois aux autres sens (« für [2] »)
    g = re.sub(r'[₀-₉]+', '', g)
    g = re.sub(r'\s*\[\d+(?:[.,–-]\s*\d+)*\]', '', g)
    g = re.sub(r'\(\s+', '(', g)
    g = re.sub(r'\s+\)', ')', g)
    g = re.sub(r'\s*\(\s*\)', '', g)
    g = re.sub(r'\s+([,;:.])', r'\1', g)
    # Précisions d'usage en tête : « (transitive) », « (figuratively) »
    while True:
        m = re.match(r'^\([^()]{1,40}\)\s*', g)
        if not m:
            break
        g = g[m.end():]
    g = g.strip().rstrip('.;:').strip()
    if len(g) > MAX_LEN:
        cut = g[:MAX_LEN].rsplit(' ', 1)[0].rstrip(',;:')
        g = cut + '…'
    return g


class Store:
    """Définitions par (langue du mot, langue de la définition) : mot -> nature -> [(rang, définition)]."""

    def __init__(self):
        self.gl = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        self.ipa = defaultdict(dict)  # langue -> mot -> [prononciations]
        # langue -> mot -> [sens, sens vulgaires ou injurieux, premier sens vulgaire] : signalé quand le premier
        # sens l'est ou au moins la moitié des sens (« dog » a un sens injurieux parmi beaucoup : pas signalé)
        self.vul = defaultdict(lambda: defaultdict(lambda: [0, 0, None]))

    def entry(self, e, wl, freqs, defl, with_ipa):
        """wl : langue de l'entrée (celle du mot) ; defl : langue des définitions (celle du Wiktionnaire lu)."""
        f = freqs.get(wl)
        if f is None:
            return False
        word = (e.get('word') or '').strip()
        w = norm(word)
        if SINGLE.match(word):
            if w not in f:
                return False
        elif not known_phrase(w, wl) or bad_phrase(w, wl):
            return False
        p = POS.get(e.get('pos'))
        if not p:
            return False
        # Mot écrit avec une majuscule : on laisse, sauf les noms allemands, les noms propres, et les noms et adjectifs
        # qui s'écrivent avec une majuscule en anglais (« Sunday », « English ») ; jamais les sigles (« US », « IT »)
        if word[0] != word[0].lower() and not (wl == 'de' and p == 'n') and p != 'p' and not (
                p in ('n', 'a') and word[1:] == word[1:].lower()):
            return False
        if p != 'p' and len(word) > 1 and word[1:] != word[1:].lower() and word.upper() == word:
            return False
        senses = e.get('senses') or []
        kept = []
        for s in senses:
            if s.get('form_of') or s.get('alt_of'):
                continue
            tags = set(s.get('tags') or [])
            if 'form-of' in tags or 'alt-of' in tags:
                continue
            # Nom propre : pas les prénoms ni les noms de famille (« Will », « Mark »)
            if (p == 'p' or word[0] != word[0].lower()) and any(PERSON.search(g) for g in s.get('glosses') or []):
                continue
            # Sens vulgaire ou injurieux : gardé (en dernier), compté pour signaler le mot ; d'après le Wiktionnaire
            # anglais seulement, dont les étiquettes sont fiables pour toutes les langues
            if defl == 'en':
                v = is_vulgar(s)
                cnt = self.vul[wl][w]
                cnt[0] += 1
                cnt[1] += 1 if v else 0
                if cnt[2] is None:
                    cnt[2] = v
            gs = s.get('glosses') or []
            if not gs:
                continue
            # Le sens lui-même (le premier) ; la précision qui suit (« As an intransitive verb, often with at ») sert
            # seulement quand le premier n'est qu'un titre (« Senses relating to… : »)
            g = clean(gs[-1] if len(gs) > 1 and (gs[0].rstrip().endswith(':') or USAGE.match(gs[0])) else gs[0])
            if USAGE.match(g):
                continue
            if len(g) < 2:
                continue
            late = 1 if tags & LATE_TAGS else 0
            kept.append((late, len(kept), g))
        if not kept:
            return False
        dest = self.gl[(wl, defl)][w][p]
        for late, i, g in sorted(kept):
            if g not in [x[1] for x in dest]:
                dest.append((late, g))
        if with_ipa and ' ' not in w and w not in self.ipa[wl]:
            ipas = []
            sounds = e.get('sounds') or []
            if wl == 'en':
                order = [('UK', 'Received-Pronunciation'), ('US', 'General-American')]
                for want in order:
                    for s in sounds:
                        if s.get('ipa') and set(s.get('tags') or []) & set(want):
                            ipas.append(s['ipa'])
                            break
            if not ipas:
                ipas = [s['ipa'] for s in sounds if s.get('ipa')][:1]
            ipas = list(dict.fromkeys(ipas))[:2]
            if ipas:
                self.ipa[wl][w] = ipas
        return True


def read(stream, store, freqs, defl, with_ipa, any_lang):
    n = kept = 0
    for line in stream:
        n += 1
        if n % 1_000_000 == 0:
            print(f'  {defl} : {n} entrées lues, {kept} gardées', flush=True)
        if any_lang and not CODES_RE.search(line):
            continue
        try:
            e = loads(line)
        except Exception:
            continue
        wl = e.get('lang_code')
        if wl not in freqs:
            continue
        if store.entry(e, wl, freqs, defl, with_ipa and (wl == defl or defl == 'en')):
            kept += 1
    print(f'Wiktionnaire {defl} : {n} entrées, {kept} gardées', flush=True)


def best(by_pos, limit, other):
    """Sens de la nature la plus fournie d'abord ([limit] au plus), puis [other] sens de chacune des autres natures :
    « rule » garde ses sens de verbe (« to regulate ») même avec beaucoup de sens de nom."""
    order = sorted(by_pos.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    out = []
    first_p, first = order[0]
    out += [[first_p, g] for late, g in first if late == 0][:limit] or [[first_p, first[0][1]]]
    for p, gs in order[1:]:
        fresh = [g for late, g in gs if late == 0] or [gs[0][1]]
        out += [[p, g] for g in fresh[:other]]
    return out


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    freqs = {lc: load_freq(freq_dir, lc) for lc in LANGS}
    store = Store()
    read(sys.stdin.buffer, store, freqs, 'en', True, True)
    natives = []
    for arg in sys.argv[3:]:
        lc, path = arg.split('=', 1)
        with gzip.open(path, 'rb') as fh:
            read(fh, store, freqs, lc, True, False)
        natives.append(lc)
    for lc in LANGS:
        data = {'def': {}, 'tr': {}, 'ipa': store.ipa.get(lc, {}), 'vul': sorted(w for w, (n, v, first) in store.vul.get(lc, {}).items()
                                                                          if v and (first or v * 2 >= n))}
        for w, by_pos in store.gl[(lc, lc)].items():
            data['def'][w] = best(by_pos, MAX_SENSES, 2)
        for t in LANGS:
            if t == lc or (lc, t) not in store.gl:
                continue
            data['tr'][t] = {w: best(by_pos, MAX_TR, 1) for w, by_pos in store.gl[(lc, t)].items()}
        path = os.path.join(out, f'dico-{lc}.json.gz')
        with gzip.open(path, 'wt', encoding='utf-8', compresslevel=9) as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        f = freqs[lc]
        top = sorted(f, key=f.get)[:3000]
        print(f'{lc} : {os.path.getsize(path) / 1e6:.1f} Mo, définitions {len(data["def"])} dont expressions '
              f'{sum(1 for x in data["def"] if " " in x)}, prononciations '
              f'{len(data["ipa"])}, signalés vulgaires {len(data["vul"])}, traductions ' + ', '.join(f'{t} {len(v)}' for t, v in data['tr'].items())
              + f' ; 3000 plus fréquents : définition {sum(1 for x in top if x in data["def"]) / len(top):.0%}')
        for x in EXAMPLES.get(lc, []):
            print(f'  {x} : def {data["def"].get(x)} ; ipa {data["ipa"].get(x)} ; '
                  + ' ; '.join(f'{t} {v.get(x)}' for t, v in data['tr'].items()))
    with open(os.path.join(out, 'SOURCES-DICO.txt'), 'w', encoding='utf-8') as fh:
        fh.write('Dictionnaire de la fiche vocabulaire de Sous-titres interactifs (CC BY-SA 4.0).\n'
                 'Sources : Wiktionnaire anglais et Wiktionnaires ' + ', '.join(natives) + ' (Wiktionary), '
                 'contributeurs du Wiktionnaire, CC BY-SA 4.0, extraits par wiktextract (T. Ylonen, LREC 2022) et '
                 'kaikki.org.\n'
                 'Modifications : mots du dictionnaire parmi les plus fréquents (Leipzig Corpora Collection, CC BY 4.0), '
                 'définitions abrégées (trois sens au plus, précisions d\'usage retirées), traductions tirées des '
                 'définitions de chaque Wiktionnaire, une ou deux prononciations par mot.\n')


if __name__ == '__main__':
    main()
