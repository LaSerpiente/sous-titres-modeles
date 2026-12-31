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
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=100))
        except Exception as e: print('  reprise', repr(e)[:100], flush=True); time.sleep(12 * (k + 1))
    return {}
def sparql(s): return get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(s)).get('results', {}).get('bindings', [])

PAYS = '?s wdt:P31 wd:Q3624078. MINUS { ?s wdt:P576 ?fin }'
# question : (motif, nombre de Wikipédias au moins, réponses au plus)
Q = {
 'capital': (PAYS + ' ?s wdt:P36 ?a.', 100, 1), 'currency': (PAYS + ' ?s wdt:P38 ?a.', 100, 1), 'language': (PAYS + ' ?s wdt:P37 ?a.', 100, 1),
 'landmark': ('{ ?s wdt:P31/wdt:P279* wd:Q4989906 } UNION { ?s wdt:P31 wd:Q570116 } UNION { ?s wdt:P31 wd:Q23413 } UNION { ?s wdt:P31 wd:Q2977 } ?s wdt:P17 ?a.', 42, 1),
 'river': ('?s wdt:P31 wd:Q4022; wdt:P30 ?a.', 90, 1), 'mountain': ('?s wdt:P31 wd:Q8502; wdt:P17 ?a.', 55, 1),
 'symbol': ('?s wdt:P31 wd:Q11344; wdt:P246 ?a.', 60, 1), 'inventor': ('?s wdt:P61 ?a. ?a wdt:P31 wd:Q5. MINUS { ?s wdt:P31/wdt:P279* wd:Q6999 }', 55, 1),
 'moon': ('?s wdt:P31/wdt:P279* wd:Q2537; wdt:P397 ?a.', 45, 1),
 'painter': ('?s wdt:P31 wd:Q3305213; wdt:P170 ?a. ?a wdt:P31 wd:Q5.', 22, 1), 'architect': ('?s wdt:P84 ?a. ?a wdt:P31 wd:Q5.', 50, 1),
 'author': ('{ ?s wdt:P31 wd:Q7725634 } UNION { ?s wdt:P31 wd:Q47461344 } UNION { ?s wdt:P31 wd:Q8261 } UNION { ?s wdt:P7937 wd:Q8261 } UNION { ?s wdt:P7937 wd:Q25379 } ?s wdt:P50 ?a. ?a wdt:P31 wd:Q5.', 40, 1),
 'composer': ('{ ?s wdt:P31 wd:Q1344 } UNION { ?s wdt:P31 wd:Q58483083 } UNION { ?s wdt:P7937 wd:Q1344 } UNION { ?s wdt:P7937 wd:Q9734 } UNION { ?s wdt:P7937 wd:Q9730 } UNION { ?s wdt:P31 wd:Q105543609 } UNION { ?s wdt:P31 wd:Q207628 } ?s wdt:P86 ?a. ?a wdt:P31 wd:Q5.', 22, 1),
 'battle': ('{ ?s wdt:P31 wd:Q178561 } UNION { ?s wdt:P31 wd:Q131569 } ?s wdt:P585 ?a.', 40, 1),
 'leader': ('?s p:P39/ps:P39 ?o. ?o wdt:P279* wd:Q48352; wdt:P1001|wdt:P17 ?a. ?a wdt:P31 wd:Q3624078.', 95, 1),
 'sport': ('?s wdt:P31 wd:Q5; wdt:P641 ?a; wdt:P106/wdt:P279* wd:Q2066131.', 75, 1),
 'director': ('?s wdt:P31 wd:Q11424; wdt:P57 ?a.', 60, 1),
 'carbrand': ('{ ?s wdt:P31 wd:Q786820 } UNION { ?s wdt:P31 wd:Q17412622 } UNION { ?s wdt:P31 wd:Q936518 } ?s wdt:P17 ?a.', 28, 1),
 'carmodel': ('{ ?s wdt:P31 wd:Q3231690 } UNION { ?s wdt:P31 wd:Q59773381 } ?s wdt:P1716|wdt:P176 ?a.', 22, 2),
}
# Statuts disputés, ou sujets qui ne se jouent pas : ils ne deviennent pas des questions
SANS = {'Q801', 'Q219060', 'Q865', 'Q1246', 'Q1218', 'Q23681', 'Q15966495', 'Q7835', 'Q34754', 'Q352', 'Q855', 'Q5816', 'Q44071'}
F, need = [], set()
for t, (m, n, k) in Q.items():
    r = sparql(f'SELECT DISTINCT ?s ?a ?n WHERE {{ {m} ?s wikibase:sitelinks ?n. FILTER(?n >= {n}) }} LIMIT 6000'); by = collections.defaultdict(list); rang = {}
    for x in r:
        s = x['s']['value'].rsplit('/', 1)[1]; a = x['a']['value']; a = a.rsplit('/', 1)[1] if '/entity/Q' in a else a
        if t == 'battle': a = re.sub(r'^(\d{4}).*', r'\1', a).lstrip('0') if re.match(r'\d{4}', a) else ''
        if a and a not in by[s]: by[s].append(a)
        rang[s] = int(x['n']['value'])
    g = [(t, s, rang[s], a) for s, a in by.items() if len(a) <= k and not SANS & {s, *a}]
    F += g; need |= {s for _, s, _, _ in g} | {a for *_, l in g for a in l if re.fullmatch(r'Q\d+', a)}
    print('FAITS', t, len(by), '->', len(g), flush=True); time.sleep(3)
need = sorted(need); E = {}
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
        if t != 'capital' and x and any(len(norm(z)) > 3 and norm(z) in norm(x) for z in rep): x = ''
        rows.append(f'{t}\t{s}\t{n}\t{x}\t' + '|'.join(rep)); c[t] += bool(x)
    b = gzip.compress(('\n'.join(rows) + '\n').encode(), 9, mtime=0); open(f'{out}/culture-{l}.tsv.gz', 'wb').write(b); INFO[l] = [sum(c.values()), len(b)]
    print('LANGUE', l, sum(c.values()), dict(c), flush=True)
json.dump(INFO, open(f'{out}/culture.json', 'w')); print('INFO ' + json.dumps(INFO, separators=(',', ':')))
random.seed(5)
for t in Q:
    g = [f for f in F if f[0] == t and nom(f[1], 'fr') and (nom(f[3][0], 'fr') or not f[3][0].startswith('Q'))]
    print('EX', t, ' ; '.join(f"{nom(s, 'fr')} = {' / '.join(nom(y, 'fr') or y for y in a)}" for _, s, _, a in random.sample(g, min(14, len(g)))))
print('LIEUX', ' ; '.join(nom(f[1], 'fr') + '=' + nom(f[3][0], 'fr') for f in F if f[0] in ('landmark', 'leader')))
