"""Culture générale : des faits connus de Wikidata (CC0), chacun avec son nom dans chaque langue du logiciel.
python culture.py <sortie> : culture-<L>.tsv.gz (question, sujet Q…, rang de notoriété, nom du sujet, réponses séparées par |) et culture.json.
Le rang : nombre de Wikipédias qui ont un article sur le sujet ; le logiciel en tire trois niveaux."""
import collections, gzip, json, os, random, re, sys, time, unicodedata, urllib.parse, urllib.request
L = 'en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
WD = {'no': ['nb', 'no'], 'zh': ['zh-hans', 'zh-cn', 'zh'], 'hr': ['hr', 'sh']}
UA = {'User-Agent': 'Cartouche-quiz/1.0 (https://github.com/LaSerpiente/sous-titres-modeles)', 'Accept': 'application/json'}
out = sys.argv[1]; os.makedirs(out, exist_ok=True)

def get(u, n=6):
    for k in range(n):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=100))
            # BRUT : toutes les réponses de Wikidata, telles quelles, pour l'archive
            if os.environ.get('BRUT'):
                with gzip.open(os.environ['BRUT'], 'at', encoding='utf-8') as f: f.write(json.dumps({'adresse': u, 'reponse': r}, ensure_ascii=False) + '\n')
            return r
        except Exception as e: print('  reprise', repr(e)[:100], flush=True); time.sleep(12 * (k + 1))
    return {}
def sparql(s): return get(n=4, u='https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(s)).get('results', {}).get('bindings', [])

PAYS = '?s wdt:P31 wd:Q3624078. MINUS { ?s wdt:P576 ?fin }'
# question : (motif, nombre de Wikipédias au moins, réponses au plus)
Q = {
 'capital': (PAYS + ' ?s wdt:P36 ?a.', 100, 1), 'currency': (PAYS + ' ?s wdt:P38 ?a.', 100, 1), 'language': (PAYS + ' ?s wdt:P37 ?a.', 100, 1),
 'landmark': ('{ ?s wdt:P31/wdt:P279* wd:Q4989906 } UNION { ?s wdt:P31 wd:Q570116 } UNION { ?s wdt:P31 wd:Q23413 } UNION { ?s wdt:P31 wd:Q2977 } ?s wdt:P17 ?a.', 42, 1),
 'mountain': ('?s wdt:P31 wd:Q8502; wdt:P17 ?a.', 50, 1),
 'symbol': ('?s wdt:P31 wd:Q11344; wdt:P246 ?a.', 60, 1), 'inventor': ('{ ?s wdt:P31 wd:Q11344 } UNION { ?s wdt:P31/wdt:P279* wd:Q2537 } UNION { ?s wdt:P31 wd:Q128207 } UNION { ?s wdt:P31 wd:Q121973 } ?s wdt:P61 ?a. ?a wdt:P31 wd:Q5.', 45, 1),
 'moon': ('?s wdt:P31/wdt:P279* wd:Q2537; wdt:P397 ?a.', 45, 1),
 'painter': ('?s wdt:P31 wd:Q3305213; wdt:P170 ?a. ?a wdt:P31 wd:Q5.', 22, 1), 'architect': ('?s wdt:P84 ?a; wdt:P17 ?pays. ?a wdt:P31 wd:Q5.', 55, 1),
 'author': ('{ ?s wdt:P31 wd:Q7725634 } UNION { ?s wdt:P31 wd:Q47461344 } UNION { ?s wdt:P31 wd:Q8261 } UNION { ?s wdt:P7937 wd:Q8261 } UNION { ?s wdt:P7937 wd:Q25379 } ?s wdt:P50 ?a. ?a wdt:P31 wd:Q5.', 40, 1),
 'composer': ('{ ?s wdt:P31 wd:Q1344 } UNION { ?s wdt:P31 wd:Q58483083 } UNION { ?s wdt:P7937 wd:Q1344 } UNION { ?s wdt:P7937 wd:Q9734 } UNION { ?s wdt:P7937 wd:Q9730 } UNION { ?s wdt:P31 wd:Q105543609 } UNION { ?s wdt:P31 wd:Q207628 } ?s wdt:P86 ?a. ?a wdt:P31 wd:Q5; wdt:P569 ?ne. FILTER(YEAR(?ne) < 1900)', 22, 1),
 'battle': ('{ ?s wdt:P31 wd:Q178561 } UNION { ?s wdt:P31 wd:Q131569 } ?s wdt:P585 ?a.', 40, 1),
 'leader': ('?a wdt:P31 wd:Q3624078; (p:P35/ps:P35)|(p:P6/ps:P6) ?s. ?s wdt:P31 wd:Q5.', 75, 1),
 'sport': ('?s wdt:P31 wd:Q5; wdt:P641 ?a; wdt:P106/wdt:P279* wd:Q2066131. MINUS { ?s wdt:P106 wd:Q82955 } MINUS { ?s wdt:P106 wd:Q33999 } MINUS { ?s wdt:P39 ?poste }', 75, 1),
 'director': ('?s wdt:P31 wd:Q11424; wdt:P57 ?a.', 60, 1),
 'carbrand': ('{ ?s wdt:P31 wd:Q786820 } UNION { ?s wdt:P31 wd:Q10429667 } ?s wdt:P17 ?a.', 28, 1),
 'carmodel': ('{ ?s wdt:P31 wd:Q3231690 } UNION { ?s wdt:P31 wd:Q59773381 } ?s wdt:P1716 ?a.', 18, 1),
}
# Statuts disputés, ou sujets qui ne se jouent pas : ils ne deviennent pas des questions
SANS = {'Q801', 'Q219060', 'Q865', 'Q1246', 'Q1218', 'Q23681', 'Q15966495', 'Q7835', 'Q34754', 'Q352', 'Q855', 'Q5816', 'Q44071'}
SANS_NOM = re.compile(r'Yad Vashem|Camelot|pierre de Rosette|Rosetta|Chersonèse|Patriarches|Saint-Jacques-de-Compostelle|Juifs assassinés|Auschwitz|Birkenau|Dachau|Khatyn|mont Hermon|Saur|Yasukuni|^S/')
PLANETES = {'Q2', 'Q111', 'Q319', 'Q193', 'Q324', 'Q332'}
F, need = [], set()
for t, (m, n, k) in Q.items():
    r = sparql(f'SELECT DISTINCT ?s ?a ?n WHERE {{ {m} ?s wikibase:sitelinks ?n. FILTER(?n >= {n}) }} LIMIT 6000'); by = collections.defaultdict(list); rang = {}
    for x in r:
        s = x['s']['value'].rsplit('/', 1)[1]; a = x['a']['value']; a = a.rsplit('/', 1)[1] if '/entity/Q' in a else a
        if t == 'battle': a = re.sub(r'^(\d{4}).*', r'\1', a).lstrip('0') if re.match(r'\d{4}', a) else ''
        if a and a not in by[s]: by[s].append(a)
        rang[s] = int(x['n']['value'])
    g = [(t, s, rang[s], a) for s, a in by.items() if len(a) <= k and not SANS & {s, *a}]
    if t == 'capital': ETATS = set(by)
    if t in ('landmark', 'mountain', 'leader', 'carbrand'): g = [x for x in g if x[3][0] in ETATS]
    if t == 'moon': g = [x for x in g if x[3][0] in PLANETES]
    if t == 'sport':  # le football ne prend pas toute la place
        vu = collections.Counter(); g2 = []
        for x in sorted(g, key=lambda x: -x[2]):
            vu[x[3][0]] += 1
            if vu[x[3][0]] <= 45: g2.append(x)
        g = g2
    F += g; need |= {s for _, s, _, _ in g} | {a for *_, l in g for a in l if re.fullmatch(r'Q\d+', a)}
    print('FAITS', t, len(by), '->', len(g), flush=True); time.sleep(3)
need = sorted(need); E = {}
# « mul » : le nom écrit une seule fois pour toutes les langues à alphabet latin
AUTRE = {'ru', 'uk', 'bg', 'el', 'ar', 'he', 'fa', 'zh', 'ja', 'ko', 'th', 'hi'}
for l in L:
    if l not in AUTRE: WD[l] = [*WD.get(l, [l]), 'mul']
langs = '|'.join(dict.fromkeys(x for l in L for x in WD.get(l, [l])))
for i in range(0, len(need), 50):
    for q, e in get('https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=labels|aliases&languages=' + urllib.parse.quote(langs) + '&ids=' + '|'.join(need[i:i + 50])).get('entities', {}).items(): E[q] = e
    time.sleep(.3)
print('NOMS', len(E), 'sur', len(need))
def nom(q, l):
    for x in WD.get(l, [l]):
        if x in E.get(q, {}).get('labels', {}): return re.sub(r'\s*[(（][^()（）]*[)）]$', '', E[q]['labels'][x]['value']).replace('|', '/').replace('\t', ' ').strip()
    return ''
def autres(q, l):
    a = [y['value'] for x in WD.get(l, [l]) for y in E.get(q, {}).get('aliases', {}).get(x, [])]
    return [y for y in a if 2 < len(y) <= 40 and '|' not in y and '\t' not in y and not y.isupper()][:5]
ANNEE = {}
for i in range(0, len([f for f in F if f[0] == 'director']), 150):
    v = ' '.join('wd:' + f[1] for f in [f for f in F if f[0] == 'director'][i:i + 150])
    for x in sparql(f'SELECT ?s (MIN(YEAR(?d)) AS ?y) WHERE {{ VALUES ?s {{ {v} }} ?s wdt:P577 ?d. }} GROUP BY ?s'): ANNEE[x['s']['value'].rsplit('/', 1)[1]] = x['y']['value']
F = [f for f in F if not SANS_NOM.search(nom(f[1], 'fr') or nom(f[1], 'en'))]
mots = lambda t: {norm(w) for w in re.findall(r'[^\W_]+', t) if len(w) > 2}
norm = lambda t: ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if c.isalnum())
INFO = {}
for l in L:
    rows, c = [], collections.Counter()
    for t, s, n, a in F:
        x = nom(s, l); ent = [y for y in a if re.fullmatch(r'Q\d+', y)]
        rep = [z for y in a for z in ([nom(y, l), *autres(y, l)] if y in ent else [y])] if not ent or nom(a[0], l) else []
        rep = list(dict.fromkeys(z for z in rep if z))
        if not rep: continue
        # Le nom du sujet dit déjà la réponse (« Peugeot 206 », « Mont-Blanc du Tacul ») : la question ne vaut rien
        if t == 'carmodel':  # « Peugeot 206 » : « 206 »
            m = mots(' '.join([rep[0], *rep[1:4]])) | mots(nom(a[0], 'en')); x = ' '.join(w for w in x.split() if norm(w) not in m)
            if len(norm(x)) < 2: x = ''
        elif t not in ('capital', 'currency', 'language') and x and (any(len(norm(z)) > 3 and norm(z) in norm(x) for z in rep) or mots(x) & mots(rep[0])): x = ''
        if t == 'director': x = f'{x} ({ANNEE[s]})' if x and s in ANNEE else ''
        rows.append([t, s, str(n), x, '|'.join(rep)])
    # Deux sujets du même nom (deux films, deux rois) : la question aurait deux réponses
    meme = collections.Counter((r[0], norm(r[3])) for r in rows if r[3])
    for r in rows:
        if r[3] and meme[r[0], norm(r[3])] > 1: r[3] = ''
        c[r[0]] += bool(r[3])
    rows = ['\t'.join(r) for r in rows]
    b = gzip.compress(('\n'.join(rows) + '\n').encode(), 9, mtime=0); open(f'{out}/culture-{l}.tsv.gz', 'wb').write(b); INFO[l] = [sum(c.values()), len(b)]
    print('LANGUE', l, sum(c.values()), dict(c), flush=True)
json.dump(INFO, open(f'{out}/culture.json', 'w')); print('INFO ' + json.dumps(INFO, separators=(',', ':')))
random.seed(5)
for t in Q:
    g = [f for f in F if f[0] == t and nom(f[1], 'fr') and (nom(f[3][0], 'fr') or not f[3][0].startswith('Q'))]
    print('EX', t, ' ; '.join(f"{nom(s, 'fr')} = {' / '.join(nom(y, 'fr') or y for y in a)}" for _, s, _, a in random.sample(g, min(14, len(g)))))
print('LIEUX', ' ; '.join(nom(f[1], 'fr') + '=' + nom(f[3][0], 'fr') for f in F if f[0] in ('landmark', 'leader')))
