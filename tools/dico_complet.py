"""Dictionnaire complet d'une langue : tous les mots que décrivent les vingt-trois Wiktionnaires, et ceux des dictionnaires libres (sources_libres.py).

Usage : python dico_complet.py <langue> <dossier trié par tri_tout.py> <sortie>

complet-L.wkp, lu par morceaux sans tout charger : « WKP2 », u32 longueur de l'index, index zlib (JSON [nombre de mots, nombre de formes, [première
clé de chaque morceau]]), u32 nombre de morceaux, u32 position de chaque morceau (+ fin), puis les morceaux : zlib d'un tableau JSON de
[clé, article], clés dans l'ordre des unités UTF-16. Article : {"w": graphies, "i": prononciations, "d": {langue des définitions: [[nature, définition,
exemple], …]}, "t": {langue: [[nature, traduction], …]}, "s": {nature: [synonymes]}, "f": [mots dont c'est une forme]}."""
import gzip, json, os, re, struct, sys, zlib
from collections import Counter, defaultdict

import orjson

from nettoie import nu
from sources_libres import PAR_LANGUE, PAR_SYN

L, src, out = sys.argv[1:4]
L23 = 'en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
POS = {'noun': 'n', 'verb': 'v', 'adj': 'a', 'adv': 'r', 'pron': 'o', 'det': 'd', 'article': 't', 'prep': 's', 'postp': 's', 'conj': 'c', 'num': 'u', 'intj': 'i',
       'phrase': 'x', 'prep_phrase': 'x', 'name': 'p', 'proverb': 'x', 'particle': 'r', 'contraction': 'x', 'abbrev': 'b', 'classifier': 'n', 'counter': 'n'}
BLOCK = 40 * 1024
SELF = [L, *[b for b in BASE if b != L]]
os.makedirs(out, exist_ok=True)


def key(w):
    return re.sub(r'\s+', ' ', nu(w).replace('İ', 'i').lower().replace('’', "'").replace('‘', "'").replace('`', "'").replace('´', "'").replace('\u200e', '').replace('\u200f', '')).strip()


def rd(p):
    if os.path.exists(p):
        with gzip.open(p) as f:
            for x in f:
                yield orjson.loads(x)


# Une forme décrite en toutes lettres (« Nominatif neutre singulier de l’adjectif X », « First-person singular future of X ») n'est pas un mot de plus
FORME = re.compile(
    r"^(?:\([^)]*\) *)*(?:(?:(?:nominative|accusative|genitive|dative|instrumental|locative|prepositional|vocative|partitive|oblique|definite|indefinite|strong|weak|mixed|animate|inanimate"
    r"|(?:first|second|third|1st|2nd|3rd)[- ]person|singular|plural|masculine|feminine|neuter|past (?:tense|participle)|simple past|present|gerund|imperative|inflection|supine"
    r"|comparative|superlative)\b[^:;]*\bof (?:the (?:verb|noun|adjective) )?([^\s:;,]+)(?: (?:impf|pf)\b)?)"
    r"|(?:(?:nominatif|accusatif|génitif|datif|instrumental|locatif|prépositionnel|vocatif|ablatif|(?:première|deuxième|troisième) personne|participe (?:passé|présent)|pluriel|singulier"
    r"|féminin|masculin|neutre|gérondif|impératif|comparatif|superlatif)\b[^:;]*\bd(?:e la |e l[’'] ?|u |es |e |[’'])(?:(?:verbe|adjectif|nom|substantif|pronom|participe passé|mot) )?([^\s:;,]+?)))"
    r"(?: \([^)]*\))?\.?$", re.I)
# Les mêmes, dites en turc (« Gençleşmek fiilinin … çekimi ») et en russe (« Действ. прич. наст. вр. от недопекаться »)
FORMES = {'tr': re.compile(r"^(?:\([^)]*\) *)?(\S+) (?:fiilinin|sözcüğünün|sözcüğü|adının|kelimesinin)\b.*(?:çekimi|hâli|hali|biçimi)\.?$", re.I),
          'ru': re.compile(r"^.*\b(?:прич|дееприч|форма|мн\. ч|ед\. ч|род\. п|страд|действ)\b.* (?:от|гл\.|глагола|слова|прил\.|сущ\.) ([\w-]+)\.?$", re.I)}
ECRIT = {'hi': '\u0900-\u097f', 'ar': '\u0600-\u06ff', 'fa': '\u0600-\u06ff', 'he': '\u0590-\u05ff', 'ru': '\u0400-\u04ff', 'bg': '\u0400-\u04ff', 'uk': '\u0400-\u04ff', 'el': '\u0370-\u03ff\u1f00-\u1fff', 'th': '\u0e00-\u0e7f',
         'zh': '\u3400-\u9fff\U00020000-\U0003ffff', 'ja': '\u3040-\u30ff\u3400-\u9fff\U00020000-\U0003ffff', 'ko': '\uac00-\ud7a3\u3130-\u318f\u3400-\u9fff'}.get(L)
if L in 'fi hr hu da id gl no vi sk sl et lv lt'.split():
    ECRIT = 'A-Za-zÀ-ɏḀ-ỿ'
ECRIT = ECRIT and re.compile(f'[{ECRIT}]')
NOMF = re.compile('Επώνυμο|soyad|^Nazwisko|[Фф]амилия')
# Ce qu'un Wiktionnaire écrit à la place d'une définition qui manque
VIDE = re.compile(r"Définition manquante ou à compléter\.? ?(?:\(Ajouter\))?…?|(?:\([^)]*\) *)?definizione mancante; se vuoi, aggiungila tu\.?|Bu tanımın Türkçe çevirisi şimdilik.*"
                  r"|\(?หน่วยข้อมูลนี้เป็นศูนย์กลางของคำแปล\)?|\(?(?:This term needs a (?:definition|translation)|Please add a definition)[^)]*\)?\.?|^(?:In)?[Tt]ransitiv:?$|^And--$", re.I)
# Dans ces langues, un nom qui prend toujours une majuscule est un nom propre (« Ока » : rivière de Russie)
PROPRES = L in ('ru', 'uk', 'cs', 'es', 'pt', 'it', 'sv', 'nl', 'ca', 'ro', 'pl', 'el', 'tr', 'fi', 'hr', 'bg', 'hu', 'da', 'id', 'gl', 'no', 'vi', 'sk', 'sl', 'et', 'lv', 'lt')
AJOUTS = 'fi hr bg hu da id gl no vi sk sl et lv lt'.split()
W = {}  # clé -> article en construction
who = defaultdict(set)
cap = lambda s: s[:1].upper() + s[1:]  # noqa: E731


def rec(w):
    k = key(w)
    if not k or ECRIT and not ECRIT.search(k) or len(k) > 60 or '\t' in k or '\n' in k:
        return None, None
    r = W.get(k)
    if r is None:
        r = W[k] = {'w': [], 'i': [], 'd': {}, 't': {}}
    w = nu(w).strip()
    if w not in r['w'] and len(r['w']) < 4:
        r['w'].append(w)
    return k, r


def addd(r, lang, p, g, ex=None, limit=12):
    l = r['d'].setdefault(lang, [])
    g = g.strip()
    if g and len(l) < limit and all(x[1].lower() != g.lower() for x in l):
        l.append([p, cap(g)] + ([ex] if ex else []))


def addt(r, lang, p, t, limit=6):
    t = re.sub(r'\s*\[(?:[mfn]|la|el|il|lo|le|der|die|das|l.)(?:[ ./]*(?:pl|sg|[mf]))*\.?\]$', '', re.sub(r'\s+', ' ', t).strip(' .;,'))
    if not t or len(t) > 70:
        return
    l = r['t'].setdefault(lang, [])
    if len(l) < limit and all(x[1].lower() != t.lower() for x in l):
        l.append([p, cap(t)])


loin = defaultdict(list)
textes = defaultdict(list)
for ed in [L, *[e for e in L23 if e != L]]:
    for a in rd(f'{src}/{ed}-{L}.jsonl.gz'):
        k, r = rec(a['w'])
        if r is None:
            continue
        p = POS.get(a['p'], 'x' if ' ' in a['w'] else 'n')
        who[k].add(ed)
        for x in a.get('i') or []:
            x = x.strip('/[]\\ ')
            if x and x != '…' and x not in r['i'] and len(r['i']) < 2:
                r['i'].append(x)
        if PROPRES and p == 'n' and a['w'][:1].isupper() and not a['w'].isupper():
            p = 'p'
        for n, s in enumerate(a['s']):
            if VIDE.search(s[0]):
                s[0] = VIDE.sub('', s[0]).strip(' …')
                if len(s[0]) < 3:
                    continue
            if (ed != L or L in ('en', 'fr')) and ed in ('en', 'fr') and (m := FORME.match(s[0])):
                b = key(m[1] or m[2]).strip('.')
                # (la même initiale : « A present state of affairs » définit bien un mot)
                if b and b != k and b[0] == k[0]:
                    if len(textes[k]) < 3:
                        textes[k].append(b)
                    continue
            if ed in FORMES and (m := FORMES[ed].match(s[0])):
                b = key(m[1])
                if b and b != k and b[0] == k[0]:
                    if len(textes[k]) < 3:
                        textes[k].append(b)
                    continue
            if ed != L and NOMF.search(s[0]):
                continue
            if ed in SELF:
                ex = None
                if n < 8 and s[3]:
                    e = min(s[3], key=lambda e: len(e[0]))
                    if len(e[0]) <= 180:
                        ex = e if e[1] else [e[0]]
                addd(r, ed, p, s[0], ex, 14 if ed == L else 10)
            else:
                g = re.sub(r'^\([^)]*\)\s*', '', s[0])
                if len(g) <= 45:
                    addt(r, ed, p, g, 4)
                if n < 2:
                    loin[k].append((ed, p, s[0]))
wikt = len(W)

# Tables de traduction : celles de l'édition de la langue, puis celles des autres
for t in L23:
    if t == L:
        continue
    for w, p, m, s in rd(f'{src}/t-{L}-{t}.jsonl.gz'):
        k = key(m)
        if k in W:
            addt(W[k], t, POS.get(p, 'n'), w)
    # (l'édition chinoise découpe ses traductions russes en mots fléchis : inutilisables)
    for w, p, m, s in () if (t, L) == ('zh', 'ru') else rd(f'{src}/t-{t}-{L}.jsonl.gz'):
        k, r = rec(w)
        if r is not None:
            who[k].add('t' + t)
            addt(r, t, POS.get(p, 'n'), m)
tables = len(W)

# Dictionnaires libres
libres = 0
for l, p, g in rd(f'{src}/wd-{L}.jsonl.gz'):
    k, r = rec(l)
    if r is None:
        continue
    who[k].add('wikidata')
    for t, gs in g.items():
        if t in SELF:
            if t not in r['d']:
                for x in gs[:4]:
                    addd(r, t, p, x)
        else:
            for x in gs[:2]:
                addt(r, t, p, x)
if L in PAR_LANGUE:
    for w, p, dl, gs, ipa, tr in PAR_LANGUE[L]():
        k, r = rec(w)
        if r is None:
            continue
        who[k].add('libre')
        libres += 1
        if ipa and not r['i']:
            r['i'].append(ipa)
        if dl and dl[-1] == '?':
            if not r['d'] and (not r['t'] or dl == 'en?'):
                addd(r, dl[:-1], p, gs[0])
        elif dl:
            for g in gs:
                addd(r, dl, p, g, None, 16)
        for t, l in tr.items():
            for x in l:
                addt(r, t, p, x)
    print('LIBRES', L, libres, 'articles', flush=True)
    assert libres > 5000

# Wordnets ouverts : synonymes, et définition anglaise du sens
syn = defaultdict(lambda: defaultdict(list))
if L in PAR_SYN:
    for w, p, l in PAR_SYN[L]():
        k, r = rec(w)
        if r is not None:
            who[k].add('libre')
            syn[k][p] += [x for x in l if x not in syn[k][p]][:8 - len(syn[k][p])]
try:
    import wn
    wn.config.allow_multithreading = True
    wn.download('oewn:2024', progress_handler=None)
    lid = {'en': 'oewn:2024', 'de': 'odenet:1.4', 'ar': 'omw-arb:1.4', 'zh': 'omw-cmn:1.4', 'fr': None, 'uk': None, 'ru': None, 'cs': None, 'tr': None, 'fa': None, 'ko': None, 'hu': None, 'vi': None, 'da': None, 'et': None, 'sl': None, 'lv': None,
           'no': 'omw-nb:1.4'}.get(L, f'omw-{L}:1.4')
    if lid:
        if L != 'en':
            wn.download(lid, progress_handler=None)
        lib = wn.Wordnet(lid, expand='')
        endef, enmots = {}, {}
        if L != 'en':
            for s in wn.Wordnet('oewn:2024').synsets():
                i = s.ili
                i = getattr(i, 'id', i)
                if i and s.definition():
                    endef[i] = s.definition()
                    enmots[i] = [x.replace('_', ' ') for x in s.lemmas()][:3]
        for s in lib.synsets():
            p = {'n': 'n', 'v': 'v', 'a': 'a', 's': 'a', 'r': 'r'}.get(s.pos, 'x')
            lem = [x.replace('_', ' ').replace('+', '') for x in s.lemmas()]
            i = s.ili
            i = getattr(i, 'id', i)
            g = s.definition() if L in ('en', 'de') else endef.get(i)
            for w in lem:
                k = key(w)
                if k not in W and not g:
                    continue
                k, r = rec(w)
                if r is None:
                    continue
                who[k].add('wordnet')
                if L in AJOUTS and 'en' not in r['d']:
                    for x in enmots.get(i, []):
                        addt(r, 'en', p, x)
                if g and not r['d']:
                    addd(r, 'de' if L == 'de' else 'en', p, g)
                for x in lem:
                    if x != w and x not in syn[k][p] and len(syn[k][p]) < 8:
                        syn[k][p].append(x)
        print('WORDNET', L, lid, len(list(lib.synsets())), flush=True)
except Exception as e:  # noqa: BLE001
    print('WORDNET', L, 'indisponible :', type(e).__name__, str(e)[:200], flush=True)

# Formes fléchies : celles des mots du dictionnaire. Un mot qu'une seule édition lointaine décrit, et qui est une forme, en est une
forms = defaultdict(list)
for ed in L23:
    p = f'{src}/f-{ed}-{L}.txt.gz'
    if os.path.exists(p):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            for x in f:
                a, _, b = x.rstrip('\n').partition('\t')
                a, b = key(a), key(b)
                if a and b and a != b and ' ' not in a and b not in forms[a] and len(forms[a]) < 3:
                    forms[a].append(b)
for k, l in textes.items():
    forms[k] = [*forms[k], *[b for b in l if b not in forms[k]]][:3]
if L == 'hr':
    from sources_libres2 import formes as lexique
    connus, lemmes = set(), set()
    for a, b in lexique('hr'):
        connus.update((key(a), key(b)))
        lemmes.add(key(b))
    otes, flechis = [], []
    for k in list(W):
        if 'hr' in who[k]:
            continue
        ms = re.findall(r"[^\W\d_]+", k)
        # Deux mots de suite (hrLex ne va que jusqu'à cent mille mots) : gardé quand rien ne le dit serbe, et que le français ou l'anglais le décrit
        if any(y not in connus for y in ms) and not (who[k] & {'en', 'fr'} and not re.search(r'\bekav', k)):
            otes.append(k)
        elif len(ms) == 1 and k in connus and k not in lemmes and all(len(x) == 3 and x[0] == 't' for x in who[k]):
            flechis.append(k)
    import random
    random.seed(2)
    print('HRLEX', len(connus), 'formes ; mots écartés', len(otes), random.sample(otes, 60), '; formes', len(flechis), random.sample(flechis, 20), flush=True)
    for k in otes + flechis:
        del W[k]
near = {L, 'en', 'fr', 'wikidata', 'libre', 'wordnet'}
ote = 0
for k in list(W):
    r = W[k]
    if not r['d'] and not r['t'] and k in loin:
        ed, p, g = loin[k][0]
        addd(r, ed, p, g)
    if k in forms and not (who[k] & near) and not any(x[0] == 't' and len(x) == 3 for x in who[k]):
        del W[k]
        ote += 1
    elif not r['d'] and not r['t'] and not syn.get(k):
        del W[k]
nf = 0
for k, b in forms.items():
    b = [x for x in b if x in W]
    if not b:
        continue
    if k in W:
        W[k]['f'] = b
    else:
        W[k] = {'f': b}
        nf += 1

# (en vietnamien, un mot s'écrit en plusieurs syllabes séparées : « nhà hàng »)
mots = [k for k, r in W.items() if 'd' in r and (' ' not in k or L == 'vi' and k.count(' ') < 3)]
noms = 0
c = Counter()
for k in mots:
    r = W[k]
    ps = {x[0] for l in (*r['d'].values(), *r['t'].values()) for x in l}
    if ps == {'p'}:
        noms += 1
        continue
    c['mots'] += 1
    c['def'] += L in r['d']
    for b in BASE:
        if b != L and (b in r['d'] or b in r['t']):
            c['vers ' + b] += 1
expr = sum('d' in r and ' ' in k for k, r in W.items()) - (sum(' ' in k for k in mots) if L == 'vi' else 0)
print('COMPLET', L, 'mots', c['mots'], '| noms propres', noms, '| expressions', expr, '| formes', nf, '| wiktionnaires', wikt, 'avec tables', tables, 'libres', libres, '| formes ôtées', ote,
      '|', dict(c), flush=True)

blocks, first, cur, size = [], [], [], 0
for k in sorted(W, key=lambda k: k.encode('utf-16-be', 'surrogatepass')):
    r = W[k]
    if 'd' in r:
        o = {}
        w = [x for x in r['w'] if x != k]
        if w:
            o['w'] = r['w']
        for f in 'idt':
            if r[f]:
                o[f] = r[f]
        if k in syn:
            o['s'] = {p: l for p, l in syn[k].items() if l}
        if 'f' in r:
            o['f'] = r['f']
        # Définitions : celles de la langue du mot, puis les six langues du logiciel
        o['d'] = {l: r['d'][l] for l in (*SELF, *r['d']) if r['d'].get(l)}
        if not o['d']:
            del o['d']
    else:
        o = r
    js = json.dumps([k, o], ensure_ascii=False, separators=(',', ':'))
    if not cur:
        first.append(k)
    cur.append(js)
    size += len(js.encode())
    if size >= BLOCK:
        blocks.append(zlib.compress(('[' + ','.join(cur) + ']').encode(), 9))
        cur, size = [], 0
if cur:
    blocks.append(zlib.compress(('[' + ','.join(cur) + ']').encode(), 9))
idx = zlib.compress(json.dumps([c['mots'] + noms + expr, nf, first], ensure_ascii=False, separators=(',', ':')).encode(), 9)
path = f'{out}/complet-{L}.wkp'
with open(path, 'wb') as f:
    f.write(b'WKP2' + struct.pack('<I', len(idx)) + idx + struct.pack('<I', len(blocks)))
    pos = 0
    for b in blocks:
        f.write(struct.pack('<I', pos))
        pos += len(b)
    f.write(struct.pack('<I', pos))
    for b in blocks:
        f.write(b)
print('TAILLE', f'complet-{L}.wkp', os.path.getsize(path), flush=True)
R = [x for x in mots if W[x].get('d') or W[x].get('t')]
import random  # noqa: E402
random.seed(3)
for k in random.sample(R, 12):
    print('EXEMPLE', L, k, json.dumps(W[k], ensure_ascii=False)[:260], flush=True)
