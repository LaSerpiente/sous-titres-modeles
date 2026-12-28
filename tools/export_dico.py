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

from nettoie import nu

try:
    import orjson
    loads = orjson.loads
except ImportError:  # pragma: no cover
    loads = json.loads

LANGS = os.environ.get('LANGUES', 'en es it de pt fr').split()
TOP = int(os.environ.get('DICO_TOP', '30000'))
# Sens gardés : la nature la plus fournie, puis chacune des autres (assez pour choisir le bon contexte)
MAX_SENSES = 10
MAX_OTHER = 5
MAX_TR = 8
MAX_TR_OTHER = 4
MAX_SYN = 12
MAX_ANT = 8
MAX_LEN = int(os.environ.get('DICO_MAX_LEN', '90'))
POS = {
    'noun': 'n', 'verb': 'v', 'adj': 'a', 'adv': 'r', 'pron': 'o', 'det': 'd', 'article': 't',
    'prep': 's', 'postp': 's', 'conj': 'c', 'num': 'u', 'intj': 'i', 'phrase': 'x', 'prep_phrase': 'x', 'name': 'p',
}
# Noms propres gardés (jours, mois, villes, pays : « Sunday ») sauf les prénoms et noms de famille
PERSON = re.compile(r'given name|surname|family name|forename|patronymic|nickname|diminutive of'
                    r'|prénom|nom de famille|patronyme|nombre de pila|apellido|nombre propio de (?:varón|mujer)'
                    r'|vorname|nachname|familienname|cognome|nome proprio di persona|prenome|sobrenome', re.I)
# Lieux (« Day », « Rope » : localités) : écartés quand le mot a d'autres sens
PLACE = re.compile(r'unincorporated community|census-designated|\bcounty\b|township|\bvillage\b|\btown in\b|\bcity in\b|'
                   r'\bparish\b|\bhamlet\b|\bsuburb\b|locality|\briver in\b|\bcommune\b|paroisse|\bcomté\b|ville d|'
                   r'village d|localité|municipio|\bcomune\b|gemeinde|ortsteil|freguesia|município|cidade|surname|place name',
                   re.I)
# Définitions encore à écrire dans le Wiktionnaire
MISSING = re.compile(r'définition manquante|definition needed|\(ajouter\)', re.I)
# Titres de groupes de sens plutôt que définitions
HEADING = re.compile(r'^(to do with|relating to|senses? relat|in the sense|of or relating to|pertaining to)\b|:\s*$', re.I)
# Mois et jours : le nom propre est gardé à côté des autres sens (« May », « March »)
CALENDAR = re.compile(r'\bmonth\b|day of the week|\bmois\b|jour de la semaine', re.I)
# Domaines trop éloignés du sens courant d'un mot de tous les jours (« Way » : le christianisme) ; les autres domaines
# (anatomie : « heart », le muscle) restent à leur place
FAR_TOPICS = {'christianity', 'religion', 'theology', 'taoism', 'buddhism', 'hinduism', 'judaism', 'islam', 'mythology',
              'heraldry', 'liturgy', 'ecclesiastical', 'biblical', 'philosophy'}
# Sens trop éloignés du sens courant (domaines : religion, marine… ; « Synonym of Tao ») : seulement s'il en manque
FAR_START = re.compile(r'^(synonym of|alternative (form|spelling) of|abbreviation of|initialism of|eye dialect)', re.I)
# Sens à garder en dernier : vieillis, rares, régionaux, familiers
LATE_TAGS = {'obsolete', 'archaic', 'dated', 'rare', 'historical', 'nonstandard', 'dialectal', 'slang', 'vulgar',
             'derogatory', 'offensive', 'humorous', 'jargon', 'regional'}
# Notes d'usage plutôt que définitions
USAGE = re.compile(r'^(As an? (intransitive|transitive|ergative|reflexive|auxiliary)\b|Used (other than|to form|in the)\b|'
                   r'Often (followed|with|used)\b|Followed by\b|With\b)', re.I)
CODES_RE = re.compile(rb'"lang_code":\s*"(' + '|'.join(LANGS).encode() + rb')"')
SINGLE = re.compile(r"^(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+(?:['’-](?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+)*$")
# Expressions de 2 à 4 mots (« look like », « au fond », « give up ») : chaque mot parmi les plus fréquents
TOKEN = r"(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+(?:['’-](?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+)*"
PHRASE = re.compile(rf"^{TOKEN}(?:(?: |(?<=['’])){TOKEN}){{1,6}}$")
EXAMPLES = {
    'en': ['house', 'happy', 'run', 'heart', 'lonely', 'rule', 'look', 'look like', 'give up', 'way', 'day', 'hold',
           'hold up', 'free', 'kid', 'further', 'sunday', 'road', 'may', 'time', 'a', 'want', 'lie', 'lay', 'lay down', 'i', 'you',
           'take someone at their word', "take someone's word for it", 'anytime'],
    'es': ['casa', 'feliz', 'corazón', 'cantar'],
    'it': ['casa', 'felice', 'cuore', 'cantare'],
    'de': ['haus', 'glücklich', 'herz', 'singen'],
    'pt': ['casa', 'feliz', 'coração', 'cantar'],
    'fr': ['maison', 'heureux', 'cœur', 'chanter', 'fond', 'au fond', "qu'on se le dise"],
}


def norm(w):
    return nu(w).replace('’', "'").lower()


ALL = {}


def load_freq(d, lang):
    with gzip.open(os.path.join(d, f'freq-{lang}.txt.gz'), 'rt', encoding='utf-8') as f:
        words = [w.strip() for w in f if w.strip()]
    # DICO_ALL : une liste allongée (complements.py) ne change pas les expressions gardées
    ALL[lang] = set(words[:int(os.environ.get('DICO_ALL', TOP * 2))])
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


SLOTS = {'someone', 'somebody', 'something', "someone's", "somebody's", "one's", 'oneself', 'sb', 'sth'}


def known_phrase(w, lang):
    """Expression dont chaque mot est courant (« au fond » ; « qu'on » compte pour « qu' » + « on »)."""
    if ' ' not in w or not PHRASE.match(w):
        return False
    # Jusqu'à quatre mots ; six pour une expression verbale avec des places à remplir (« take someone at their word »)
    n = len(w.split(' '))
    slots = any(t in SLOTS for t in w.split(' '))
    if not 2 <= n <= (6 if slots else 4):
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


# Catégories thématiques des métiers (« Occupations », « en:Occupations », « Healthcare occupations »)
OCC_CAT = re.compile(r'^(?:[a-z]{2,3}:)?(?:[A-Za-z -]+ )?(?:occupations|professions|tradespeople|craftspeople)$', re.I)
OCC_GLOSS = re.compile(
    r'^(?:a|an|one|someone|somebody|a person|a worker|a craftsman|a craftsperson|a tradesman|a tradesperson|a technician|'
    r'a specialist|an expert|a professional|an employee|a mechanic|an artisan)\b[^.;]{0,40}?\b(?:who|that|whose|employed)\b'
    r'[^.;]{0,30}?\b(?:makes?|repairs?|mends?|maintains?|builds?|installs?|operates?|manufactures?|designs?|fits?|'
    r'services?|welds?|assembles?|inspects?|drives?|paints?|cuts?|trims?|treats?|tends?|grows?|raises?|works? (?:as|in|on|with)|'
    r'is employed|is trained|specializes|specialises|deals? in|sells?|cares? for|teaches|cleans?|fixes|handles?|prepares?|'
    r'cooks?|bakes?|sews?|styles?|serves?)\b', re.I)


# Catégories des métiers dans les Wiktionnaires des autres langues (« Lexique en français des métiers »,
# « ES:Profesiones », « Mestieri », « Beruf », « Profissão »)
OCC_CAT_NATIVE = re.compile(r'(?i)\b(occupations|professions|métiers|ocupaciones|profesiones|oficios|mestieri|professioni|'
                            r'berufe|beruf|berufsbezeichnung|profissões|profissão|ocupações)\b')


def _cats(x):
    return [t if isinstance(t, str) else (t.get('name') or '') if isinstance(t, dict) else '' for t in x.get('categories') or []]


def is_occupation(e, wl='en'):
    """Nom de métier : catégorie des métiers du Wiktionnaire, ou (en anglais) définition « Someone who makes or
    repairs… »."""
    word = (e.get('word') or '').strip()
    if e.get('pos') != 'noun' or not re.fullmatch(r"(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])(?:(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])|[ '’-])*(?:[^\W\d_]|[\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])", word):
        return False
    if wl == 'en' and word != word.lower():
        return False
    cat_re = OCC_CAT if wl == 'en' else OCC_CAT_NATIVE
    test = (lambda c: cat_re.search(c)) if wl != 'en' else (lambda c: OCC_CAT.search(c))
    if wl != 'en' and any(test(c) for c in _cats(e)):
        return True
    for s in (e.get('senses') or [])[:3]:
        if any(test(c) for c in _cats(s)) or any('occupation' in (t or '').lower() for t in s.get('topics') or []):
            return True
        gs = s.get('glosses') or []
        if wl == 'en' and gs and OCC_GLOSS.match(gs[-1]):
            return True
    return False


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
    # Exemples et notes collés à la définition (« Influencer: “We are not held up…” », « Note d’usage: … »)
    g = re.sub(r'\s*:\s*[“"«].*$', '', g)
    g = re.sub(r'\s*[.;]?\s*(?:Note d[’\']usage\b|Exemple\s*:|Example\s*:|Usage note\b).*$', '', g)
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
    g = g.strip().rstrip('.;:,').strip()
    full = g
    if len(g) > MAX_LEN:
        cut = g[:MAX_LEN].rsplit(' ', 1)[0].rstrip(',;:')
        g = cut + '…'
    # Texte entier de chaque texte que l'export court (90 caractères) aurait coupé
    if len(full) > 90:
        LONG.setdefault(full[:90].rsplit(' ', 1)[0].rstrip(',;:') + '…', g)
    return g


LONG = {}

# Noms de métiers tirés de TERMIUM Plus (domaine « Appellations d'emplois ») : gardés même rares
OCC_LISTS = {}
for _l in LANGS:
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'occupations-{_l}.txt'), encoding='utf-8') as _f:
            OCC_LISTS[_l] = {x.strip() for x in _f if x.strip() and not x.startswith('#')}
    except OSError:
        pass


class Store:
    """Définitions par (langue du mot, langue de la définition) : mot -> nature -> [(rang, définition)]."""

    def __init__(self):
        self.gl = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        self.ipa = defaultdict(dict)  # langue -> mot -> [prononciations]
        # langue -> mot -> [sens, sens vulgaires ou injurieux, premier sens vulgaire] : signalé quand le premier
        # sens l'est ou au moins la moitié des sens (« dog » a un sens injurieux parmi beaucoup : pas signalé)
        self.vul = defaultdict(lambda: defaultdict(lambda: [0, 0, None]))
        # Tables de traduction du Wiktionnaire anglais : langue d'arrivée -> mot -> nature -> [traductions groupées]
        self.tt = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        # Synonymes et antonymes : langue -> mot -> nature -> [mots] ; et par sens : (langue, mot, définition) -> listes
        self.syn = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        self.ant = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        self.sense_nyms = {}
        # Précisions de chaque sens : (langue, mot, définition) -> « tr », « intr », « aux », « mod », genre « m »…
        self.sense_tags = {}
        # Genre des noms : (langue, mot) -> « m », « f », « n », « mf »
        self.gender = {}
        # Traduction des tables liée à un sens : (langue d'arrivée, mot, traduction) -> définition
        self.tlink = {}
        self.debug = []
        # Noms de métiers par langue ; traductions des métiers anglais (tables) : langue -> mot anglais -> [mots] ;
        # traductions des métiers des autres Wiktionnaires : langue -> mot -> langue d'arrivée -> [mots] ; mots des
        # autres langues qui traduisent un métier anglais (lus même rares)
        self.occn = defaultdict(set)
        self.occ = self.occn['en']
        self.etw = defaultdict(dict)
        self.ntw = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        self.pivot = {}

    def entry(self, e, wl, freqs, defl, with_ipa):
        """wl : langue de l'entrée (celle du mot) ; defl : langue des définitions (celle du Wiktionnaire lu)."""
        f = freqs.get(wl)
        if f is None:
            return False
        word = nu((e.get('word') or '').strip())
        w = norm(word)
        # Noms de métiers (« watchmaker », « horloger », « Uhrmacher ») gardés même rares (lycées professionnels),
        # comme les traductions des métiers anglais (« horlogère ») et les métiers anglais lus dans un autre Wiktionnaire
        occ_e = wl == defl and (is_occupation(e, wl) or (w in OCC_LISTS.get(wl, ()) and e.get('pos') == 'noun'))
        pivot = w in self.pivot.get(wl, ()) or (wl == 'en' and w in self.occn['en'])
        if occ_e or (pivot and wl == defl):
            self.occn[wl].add(w)
        if w in DEBUG:
            print(f'[porte] {wl}/{defl} {word} {e.get("pos")} : fréquent {w in f}, métier {occ_e}, pivot {pivot}, '
                  f'catégories {[c for c in _cats(e)][:12]} {[c for s_ in (e.get("senses") or [])[:2] for c in _cats(s_)][:12]} '
                  f'gloses {[(s_.get("glosses") or [""])[-1][:60] for s_ in (e.get("senses") or [])[:2]]}', flush=True)
        if SINGLE.match(word):
            if w not in f and not occ_e and not pivot:
                return False
        elif (occ_e or pivot) and len(w.split(' ')) <= 4:
            pass
        elif not known_phrase(w, wl) or (bad_phrase(w, wl) and not any(t in SLOTS for t in w.split(' '))):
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
        sense_g = []
        # Genre d'un nom (« casa f », « Haus n »)
        if p == 'n' and defl in ('en', wl) and (wl, w) not in self.gender:
            gtags = set(e.get('tags') or []) | {t for sn in senses[:1] for t in sn.get('tags') or []}
            g = ''
            if 'masculine' in gtags and 'feminine' in gtags:
                g = 'mf'
            elif 'masculine' in gtags:
                g = 'm'
            elif 'feminine' in gtags:
                g = 'f'
            elif 'neuter' in gtags:
                g = 'n'
            else:
                for ht in e.get('head_templates') or []:
                    m = re.match(r'^\S+(?:\s\S+)*?\s(m|f|n|m or f|m/f|m pl|f pl)\b', ht.get('expansion') or '')
                    if m:
                        g = {'m or f': 'mf', 'm/f': 'mf', 'm pl': 'm', 'f pl': 'f'}.get(m.group(1), m.group(1))
                        break
            if g and wl != 'en':
                self.gender[(wl, w)] = g
        # Sens qui ne sont qu'un titre de leurs sous-sens (« To do with a place or places ») : les sous-sens seuls ;
        # un vrai sens qui a des sous-sens (« A structure serving as an abode ») reste, avant eux
        parents = {gs[0] for s in senses for gs in [s.get('glosses') or []] if len(gs) > 1 and HEADING.match(gs[0])}
        if debug_word(wl, w) and defl == 'en':
            print(f'[brut] {word} {e.get("pos")} : ' + ' ; '.join(
                f'{k}={[(x.get("word"), (x.get("sense") or "")[:25]) for x in e.get(k) or []][:12]}'
                for k in ('synonyms', 'antonyms', 'related', 'coordinate_terms', 'hypernyms') if e.get(k)), flush=True)
            for sn in senses[:10]:
                print(f'   [sens] {(sn.get("glosses") or [""])[-1][:60]} | tags {sn.get("tags")} topics {sn.get("topics")} | '
                      + ' ; '.join(f'{k}={[x.get("word") for x in sn.get(k) or []][:8]}'
                                   for k in ('synonyms', 'antonyms', 'related', 'coordinate_terms') if sn.get(k)), flush=True)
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
            if len(gs) == 1 and gs[0] in parents:
                continue
            # Le sens (le premier) ; pour un sous-sens, le sens qui le chapeaute puis le sous-sens lui-même (après les
            # sens principaux) ; un titre de groupe (« To do with a place or places ») ne compte pas
            topics = {t.lower() for t in s.get('topics') or []}
            # Sigles et abréviations (« a » : Ace, Acre, Ammeter) : seulement s'il n'y a rien d'autre
            far = bool(topics & FAR_TOPICS) or bool(tags & {'abbreviation', 'initialism', 'acronym', 'symbol', 'clipping'})
            base = 2 if far else (1 if tags & LATE_TAGS else 0)
            cands = []
            if not HEADING.match(gs[0]):
                cands.append((base, clean(gs[0])))
            if len(gs) > 1:
                child = clean(gs[-1])
                cands.append((max(base, 0 if HEADING.match(gs[0]) else 1), child))
            g = ''
            for late, x in cands:
                if USAGE.match(x) or len(x) < 2 or MISSING.search(x):
                    continue
                if FAR_START.match(x):
                    late = 2
                kept.append((late, len(kept), x))
                g = x
            if not g:
                continue
            sense_g.append((s, g))
            # Verbe transitif, intransitif, auxiliaire, modal (pour la nature affichée à côté du mot)
            if p == 'v' and (wl, w, g) not in self.sense_tags:
                st = ''
                if 'auxiliary' in tags:
                    st = 'aux'
                elif 'modal' in tags:
                    st = 'mod'
                elif 'transitive' in tags and 'intransitive' not in tags:
                    st = 'tr'
                elif 'intransitive' in tags and 'transitive' not in tags:
                    st = 'intr'
                if st:
                    self.sense_tags[(wl, w, g)] = st
            # Synonymes et antonymes du sens (Wiktionnaire anglais, ou celui de la langue du mot)
            if defl in ('en', wl):
                sy = self.nyms(s.get('synonyms'), wl, w)
                an = self.nyms(s.get('antonyms'), wl, w)
                if sy or an:
                    old = self.sense_nyms.setdefault((wl, w, g), ([], []))
                    old[0].extend(x for x in sy if x not in old[0])
                    old[1].extend(x for x in an if x not in old[1])
                    self.syn[wl][w][p].extend(x for x in sy if x not in self.syn[wl][w][p])
                    self.ant[wl][w][p].extend(x for x in an if x not in self.ant[wl][w][p])
        # Synonymes et antonymes du mot (et du Thésaurus du Wiktionnaire), après ceux des sens
        if defl in ('en', wl) and (kept or p):
            for x in self.nyms(e.get('synonyms'), wl, w):
                if x not in self.syn[wl][w][p]:
                    self.syn[wl][w][p].append(x)
            for x in self.nyms(e.get('antonyms'), wl, w):
                if x not in self.ant[wl][w][p]:
                    self.ant[wl][w][p].append(x)
        # Traductions d'un métier dans le Wiktionnaire de sa langue (« horloger » : watchmaker, relojero, Uhrmacher…)
        if wl == defl and wl != 'en' and w in self.occn[wl]:
            for t in e.get('translations') or []:
                code = t.get('lang_code') or t.get('code')
                tw = (t.get('word') or '').strip()
                if code in LANGS and code != wl and tw and len(tw) <= 40:
                    lst = self.ntw[wl][w][code]
                    if tw not in lst and len(lst) < 6:
                        lst.append(tw)
        # Tables de traduction des mots anglais : « way » -> manière, façon (method) ; chemin, voie (path)
        if defl == 'en' and wl == 'en':
            groups = {}
            links = {}
            # Traductions d'un sens (dans le sens lui-même, ou dans une table dont le titre ressemble au sens)
            items = [(t, None) for t in e.get('translations') or []]
            items += [(t, g) for sn, g in sense_g for t in sn.get('translations') or []]
            for t, g in items:
                code = t.get('lang_code') or t.get('code')
                tw = (t.get('word') or '').strip()
                if code not in LANGS or code == 'en' or not tw or len(tw) > 40:
                    continue
                if set(t.get('tags') or []) & {'obsolete', 'archaic', 'rare'}:
                    continue
                key = (code, t.get('sense') or (g or ''))
                lst = groups.setdefault(key, [])
                if g:
                    links[key] = g
                if tw not in lst and len(lst) < 3:
                    lst.append(tw)
            if w in self.occn['en']:
                for t, g in items:
                    code = t.get('lang_code') or t.get('code')
                    tw = (t.get('word') or '').strip()
                    if code in LANGS and code != 'en' and tw and len(tw) <= 40 and not set(t.get('tags') or []) & {
                            'obsolete', 'archaic', 'rare'}:
                        lst = self.etw[code].setdefault(w, [])
                        if tw not in lst and len(lst) < 6:
                            lst.append(tw)
            for (code, sense), words in groups.items():
                txt = ', '.join(words)
                txt = txt[0].upper() + txt[1:]
                if txt not in self.tt[code][w][p]:
                    self.tt[code][w][p].append(txt)
                # Le sens dont la définition ressemble au titre de la table ; à défaut, dans une entrée de peu de sens
                # (une étymologie : « lie », mentir), son premier sens
                gs_ = [g for _, g in sense_g]
                g = links.get((code, sense)) or link_sense(sense, gs_) or (gs_[0] if 0 < len(gs_) <= 3 else None)
                if g and (code, w, txt) not in self.tlink:
                    self.tlink[(code, w, txt)] = g
        if not kept:
            return False
        # Lieux homonymes (« Day », localité) : seulement pour un mot qui n'est qu'un nom de lieu (« London »)
        if p == 'p' and word[0] != word[0].lower():
            kept = [k for k in kept if not PLACE.search(k[2])] or kept
            if all(PLACE.search(k[2]) for k in kept):
                kept = [(3, i, g) for _, i, g in kept]
        dest = self.gl[(wl, defl)][w][p]
        for late, i, g in sorted(kept):
            if g not in [x[1] for x in dest]:
                dest.append((late, g))
        dest.sort(key=lambda x: x[0])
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


STOP = {'the', 'a', 'an', 'of', 'to', 'or', 'and', 'in', 'on', 'for', 'with', 'by', 'as', 'be', 'something', 'someone',
        'one', 'one\'s', 'that', 'which', 'is', 'from', 'at', 'it', 'not', 'into', 'its'}


def words_of(t):
    return {x for x in re.findall(r"[a-z']+", (t or '').lower()) if len(x) > 2 and x not in STOP}


def link_sense(sense, glosses):
    """Le sens dont la définition partage le plus de mots avec le titre de la table de traduction (« abode » :
    « A structure built or serving as an abode of human beings »)."""
    want = words_of(sense)
    if not want:
        return None
    best_g, best = None, 0.0
    for g in glosses:
        have = words_of(g)
        score = len(want & have) / len(want)
        if score > best:
            best_g, best = g, score
    return best_g if best >= 0.34 else None


def nyms_of(store, items, wl, w):
    out = []
    for x in items or []:
        t = norm((x.get('word') or '').strip())
        if not t or t == w or t in out:
            continue
        if set(x.get('tags') or []) & {'obsolete', 'archaic', 'rare'}:
            continue
        toks = t.split(' ')
        # Mots courants seulement (« road », « path » ; pas « viaduct of the ancients »)
        if len(toks) > 3 or not all(k in ALL[wl] for k in toks):
            continue
        out.append(t)
    return out


Store.nyms = nyms_of


def debug_word(wl, w):
    return w in DEBUG


DEBUG = set(os.environ.get('DICO_DEBUG', 'way,hold,day,hold up').split(','))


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
    « rule » garde ses sens de verbe (« to regulate ») même avec beaucoup de sens de nom. Les sens trop éloignés
    (domaines, renvois) et les lieux homonymes ne servent que s'il n'y a rien d'autre ; le nom propre d'un mot courant
    (« Way », « Day ») seulement pour un mois ou un jour (« May »)."""
    def pick(gs, n, far_ok):
        fresh = [g for late, g in gs if late == 0]
        later = [g for late, g in gs if late == 1]
        far = [g for late, g in gs if late == 2]
        out = (fresh + later)[:n]
        if not out and far_ok:
            out = far[:n]
        return out

    usable = {p: gs for p, gs in by_pos.items() if any(late < 3 for late, _ in gs)} or by_pos
    common = [p for p in usable if p != 'p']
    if common and 'p' in usable and not any(CALENDAR.search(g) for _, g in usable['p']):
        usable = {p: gs for p, gs in usable.items() if p != 'p'}
    order = sorted(usable.items(), key=lambda kv: (-sum(1 for late, _ in kv[1] if late == 0), -len(kv[1]), kv[0]))
    out = []
    first_p, first = order[0]
    out += [[first_p, g] for g in (pick(first, limit, True) or [first[0][1]])]
    for p, gs in order[1:]:
        out += [[p, g] for g in pick(gs, other, False)]
    return out


def with_tables(native, tables, limit, other):
    """Traductions du Wiktionnaire de la langue d'arrivée, puis celles des tables du Wiktionnaire anglais qui
    apportent un mot nouveau (« Manière, façon » pour « way »)."""
    out = [list(x) for x in native]
    def known(txt):
        have = ' '.join(x[1].lower() for x in out)
        return all(t.strip().lower() in have for t in txt.split(','))
    for p, groups in sorted(tables.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n = sum(1 for x in out if x[0] == p)
        cap = limit if not out or out[0][0] == p else other
        for txt in groups:
            if n >= cap:
                break
            if known(txt):
                continue
            out.append([p, txt])
            n += 1
    # Natures regroupées dans l'ordre de la première apparition
    order = list(dict.fromkeys(x[0] for x in out))
    return [x for p in order for x in out if x[0] == p]


def add_wordnet(store, path):
    """Open English WordNet (CC BY 4.0) : les sens que le Wiktionnaire n'a pas (« lie » : to tell a falsehood, to be
    located…), après les siens, avec les synonymes (les autres mots du même sens) et antonymes de chaque sens."""
    if not path or not os.path.exists(path):
        print('WordNet : pas de fichier', flush=True)
        return
    import xml.etree.ElementTree as ET
    entries = {}   # entrée -> (mot, nature)
    senses = {}    # sens -> (entrée, ensemble de sens)
    order = defaultdict(list)  # (mot, nature) -> [sens]
    ants = defaultdict(list)   # sens -> [sens contraires]
    synsets = {}   # ensemble -> (définition, [entrées])
    cur = None
    opener = gzip.open if path.endswith('.gz') else open
    with opener(path, 'rb') as fh:
        for ev, el in ET.iterparse(fh, events=('start', 'end')):
            tag = el.tag
            if ev == 'start':
                if tag == 'LexicalEntry':
                    cur = el.get('id')
                continue
            if tag == 'Lemma' and cur:
                pos = {'n': 'n', 'v': 'v', 'a': 'a', 's': 'a', 'r': 'r'}.get(el.get('partOfSpeech'))
                if pos:
                    entries[cur] = (norm(el.get('writtenForm') or ''), pos)
            elif tag == 'Sense' and cur in entries:
                sid = el.get('id')
                senses[sid] = (cur, el.get('synset'))
                order[entries[cur]].append(sid)
                for r in el.findall('SenseRelation'):
                    if r.get('relType') == 'antonym':
                        ants[sid].append(r.get('target'))
                el.clear()
            elif tag == 'Synset':
                d = el.find('Definition')
                synsets[el.get('id')] = ((d.text or '') if d is not None else '', (el.get('members') or '').split())
                el.clear()
            elif tag == 'LexicalEntry':
                cur = None
                el.clear()
    print(f'WordNet : {len(entries)} entrées, {len(synsets)} sens', flush=True)
    gl = store.gl[('en', 'en')]
    added = 0
    for (w, p), sids in order.items():
        toks = w.split(' ')
        if len(toks) > 3 or not all(t in ALL['en'] for t in toks):
            continue
        have = gl[w][p]
        for sid in sids:
            _, ss = senses[sid]
            d, members = synsets.get(ss, ('', []))
            d = d.strip()
            if not d:
                continue
            g = clean(d[0].upper() + d[1:])
            if len(g) < 3:
                continue
            # Pas un sens que le Wiktionnaire a déjà (mêmes mots pour l'essentiel)
            want = words_of(g)
            if any(len(want & words_of(x)) >= max(2, 0.5 * len(want)) for _, x in have):
                g = next(x for _, x in have if len(want & words_of(x)) >= max(2, 0.5 * len(want)))
            else:
                have.append((1, g))
                added += 1
            sy = [entries[m][0] for m in members if m in entries and entries[m][0] != w]
            an = [entries[senses[t][0]][0] for t in ants.get(sid, []) if t in senses and senses[t][0] in entries]
            sy = [x for x in sy if all(k in ALL['en'] for k in x.split(' '))]
            an = [x for x in an if all(k in ALL['en'] for k in x.split(' '))]
            if sy or an:
                old = store.sense_nyms.setdefault(('en', w, g), ([], []))
                old[0].extend(x for x in sy if x not in old[0])
                old[1].extend(x for x in an if x not in old[1])
                store.syn['en'][w][p].extend(x for x in sy if x not in store.syn['en'][w][p])
                store.ant['en'][w][p].extend(x for x in an if x not in store.ant['en'][w][p])
    print(f'WordNet : {added} sens ajoutés', flush=True)


def link_natives(native, tables, links):
    """Traductions du Wiktionnaire de la langue d'arrivée (« Mentir ») liées au sens d'une traduction des tables du
    Wiktionnaire anglais qui a le même mot (« mentir » : to tell a falsehood)."""
    by_word = {}
    for txt, g in links.items():
        for t in re.split(r'[,;]\s*', txt.lower()):
            by_word.setdefault(t.strip(), g)
    out = {}
    for x in native:
        for t in re.split(r'[,;]\s*|\s*\(', x[1].lower()):
            g = by_word.get(t.strip())
            if g:
                out[x[1]] = g
                break
    return out


def crossfill(datas, store, out):
    """Recherche croisée des métiers : chaque nom de métier de chaque langue reçoit les équivalents des autres langues,
    directs (table de traduction de son Wiktionnaire) ou par le métier anglais qu'il traduit (« horloger » ->
    watchmaker -> relojero, orologiaio, Uhrmacher, relojoeiro). Écrit la liste des trous qui restent."""
    etw, ntw = store.etw, store.ntw
    en_of = defaultdict(set)   # (langue, mot) -> métiers anglais qu'il traduit
    rev = defaultdict(list)    # (langue, métier anglais) -> mots de cette langue (par son propre Wiktionnaire)
    for code, m in etw.items():
        for ew, xs in m.items():
            for x in xs:
                en_of[(code, norm(x))].add(ew)
    for lc, m in ntw.items():
        for x, by in m.items():
            for ew in by.get('en', []):
                ew = norm(ew)
                en_of[(lc, x)].add(ew)
                if x not in rev[(lc, ew)]:
                    rev[(lc, ew)].append(x)

    def cands(lc, x, t):
        out_ = list(ntw.get(lc, {}).get(x, {}).get(t, []))
        ens = sorted(en_of.get((lc, x), ())) if lc != 'en' else [x]
        for ew in ens:
            if t == 'en':
                out_.append(ew)
            else:
                out_ += etw.get(t, {}).get(ew, [])
                out_ += rev.get((t, ew), [])
        seen, res = set(), []
        for c in out_:
            k = norm(c)
            if k and k != x and k not in seen:
                seen.add(k)
                res.append(c)
        return res

    report = []
    for lc in LANGS:
        data = datas[lc]
        words = sorted(set(data['occ']) | {x for (l, x) in en_of if l == lc and x in data['def']})
        data['occ'] = words
        filled = 0
        gaps = defaultdict(list)
        for x in words:
            for t in LANGS:
                if t == lc:
                    continue
                cur = data['tr'].setdefault(t, {}).get(x, [])
                have = {norm(y.strip()) for e in cur for y in re.split(r'[,;]', e[1] if len(e) > 1 else '')}
                new = [c for c in cands(lc, x, t) if norm(c) not in have]
                if new:
                    txt = ', '.join(new[:4])
                    data['tr'][t].setdefault(x, []).append(['n', txt[0].upper() + txt[1:]])
                    filled += 1
                elif not cur:
                    gaps[t].append(x)
        print(f'{lc} : métiers {len(words)}, traductions ajoutées {filled}, trous ' +
              ', '.join(f'{t} {len(v)}' for t, v in gaps.items()), flush=True)
        report.append(f'## {lc} : {len(words)} métiers, {filled} traductions ajoutées')
        for t, v in gaps.items():
            report.append(f'- vers {t} : {len(v)} sans traduction : ' + ', '.join(v))
    with open(os.path.join(out, 'metiers-trous.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(report) + '\n')
    with gzip.open(os.path.join(out, 'long-map.json.gz'), 'wt', encoding='utf-8') as fh:
        json.dump(LONG, fh, ensure_ascii=False)


def main():
    freq_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    freqs = {lc: load_freq(freq_dir, lc) for lc in LANGS}
    store = Store()
    read(sys.stdin.buffer, store, freqs, 'en', True, True)
    store.pivot = {code: {norm(x) for xs in m.values() for x in xs} for code, m in store.etw.items()}
    print('métiers anglais', len(store.occn['en']), '; traductions :', {c: len(v) for c, v in store.pivot.items()}, flush=True)
    natives = []
    for arg in sys.argv[3:]:
        lc, path = arg.split('=', 1)
        with gzip.open(path, 'rb') as fh:
            read(fh, store, freqs, lc, True, False)
        natives.append(lc)
    add_wordnet(store, os.environ.get('WORDNET', ''))
    datas = {}
    for lc in LANGS:
        data = {'def': {}, 'tr': {}, 'ipa': store.ipa.get(lc, {}), 'vul': sorted(w for w, (n, v, first) in store.vul.get(lc, {}).items()
                                                                          if v and (first or v * 2 >= n))}
        for w, by_pos in store.gl[(lc, lc)].items():
            defs = best(by_pos, MAX_SENSES, MAX_OTHER)
            # Synonymes et antonymes propres à chaque sens, à côté de lui : [nature, définition, synonymes, antonymes]
            for d in defs:
                sy, an = store.sense_nyms.get((lc, w, d[1]), ([], []))
                tag = store.sense_tags.get((lc, w, d[1]), '')
                if d[0] == 'n' and not tag:
                    tag = store.gender.get((lc, w), '')
                if sy or an or tag:
                    d += [sy[:6], an[:4], tag]
            data['def'][w] = defs
        data['occ'] = sorted(w for w in store.occn[lc] if w in data['def'])
        data['syn'] = {w: {p: l[:MAX_SYN] for p, l in by.items() if l} for w, by in store.syn.get(lc, {}).items()
                       if any(by.values())}
        data['ant'] = {w: {p: l[:MAX_ANT] for p, l in by.items() if l} for w, by in store.ant.get(lc, {}).items()
                       if any(by.values())}
        # Synonymes réciproques : « manner » donne « way » comme synonyme, donc « way » reçoit « manner » (après les
        # siens) ; seulement entre mots du dictionnaire de même nature
        rev = defaultdict(lambda: defaultdict(list))
        for w, by in data['syn'].items():
            for p, l in by.items():
                for x in l:
                    if x in data['def'] and x != w and w not in rev[x][p]:
                        rev[x][p].append(w)
        added = 0
        for x, by in rev.items():
            for p, l in by.items():
                cur = data['syn'].setdefault(x, {}).setdefault(p, [])
                new = [w for w in l if w not in cur]
                if new and len(cur) < MAX_SYN:
                    cur.extend(new[:MAX_SYN - len(cur)])
                    added += 1
        print(f'{lc} : synonymes réciproques ajoutés pour {added} mots', flush=True)
        for t in LANGS:
            if t == lc:
                continue
            words = set(store.gl[(lc, t)]) | (set(store.tt[t]) if lc == 'en' else set())
            if not words:
                continue
            data['tr'][t] = {}
            for w in words:
                native = best(store.gl[(lc, t)][w], MAX_TR, MAX_TR_OTHER) if w in store.gl[(lc, t)] else []
                tables = store.tt[t].get(w, {}) if lc == 'en' else {}
                v = with_tables(native, tables, MAX_TR, MAX_TR_OTHER)
                # Traduction liée à une définition : son numéro dans la liste des définitions (une traduction du
                # Wiktionnaire de la langue d'arrivée par le mot qu'elle partage avec une traduction liée)
                glosses = [d[1] for d in data['def'].get(w, [])]
                links = {x[1]: store.tlink[(t, w, x[1])] for x in v if (t, w, x[1]) in store.tlink} if lc == 'en' else {}
                nat = link_natives(v, None, links) if links else {}
                for x in v:
                    g = links.get(x[1]) or nat.get(x[1])
                    if g in glosses:
                        x.append(glosses.index(g))
                if v:
                    data['tr'][t][w] = v
        datas[lc] = data
    crossfill(datas, store, out)
    for lc in LANGS:
        data = datas[lc]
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
            print(f'  {x} : def {data["def"].get(x)} ; syn {data["syn"].get(x)} ; ant {data["ant"].get(x)} ; '
                  f'ipa {data["ipa"].get(x)} ; ' + ' ; '.join(f'{t} {v.get(x)}' for t, v in data['tr'].items()))
    with open(os.path.join(out, 'SOURCES-DICO.txt'), 'w', encoding='utf-8') as fh:
        fh.write('Dictionnaire de la fiche vocabulaire de Sous-titres interactifs (CC BY-SA 4.0).\n'
                 'Sources : Wiktionnaire anglais et Wiktionnaires ' + ', '.join(natives) + ' (Wiktionary), '
                 'contributeurs du Wiktionnaire, CC BY-SA 4.0, extraits par wiktextract (T. Ylonen, LREC 2022) et '
                 'kaikki.org.\n'
                 'Modifications : mots du dictionnaire parmi les plus fréquents (Leipzig Corpora Collection, CC BY 4.0), '
                 'définitions abrégées (six sens au plus, précisions d\'usage retirées), traductions tirées des '
                 'définitions de chaque Wiktionnaire et des tables de traduction du Wiktionnaire anglais, synonymes et '
                 'antonymes du Wiktionnaire, une ou deux prononciations par mot.\n'
                 'Sens, synonymes et antonymes anglais complétés par Open English WordNet (CC BY 4.0, '
                 'https://en-word.net).\n'
                 'Synonymes rendus réciproques (« manner » synonyme de « way » donne « way » synonyme de « manner »).\n')


if __name__ == '__main__':
    main()
