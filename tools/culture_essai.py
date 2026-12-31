"""Culture générale : combien de faits de Wikidata (CC0) donneraient une question, par thème, et dans combien de langues ils ont un nom."""
import json, time, urllib.parse, urllib.request, collections, random
L = 'en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da id gl no vi sk sl et lv lt'.split()
UA = {'User-Agent': 'Cartouche-quiz/0.1 (https://github.com/LaSerpiente/sous-titres-modeles)', 'Accept': 'application/sparql-results+json'}
def q(s):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request('https://query.wikidata.org/sparql?query=' + urllib.parse.quote(s), headers=UA), timeout=90))['results']['bindings']
        except Exception as e: print('  reprise', repr(e)[:120], flush=True); time.sleep(15 * (k + 1))
    return []
# thème : (motif ?s -> ?a, nombre de Wikipédias qui ont un article sur le sujet)
T = {
 'Géographie, capitale d’un pays': ('?s wdt:P31 wd:Q3624078; wdt:P36 ?a.', 100), 'Géographie, monnaie d’un pays': ('?s wdt:P31 wd:Q3624078; wdt:P38 ?a.', 100),
 'Géographie, pays d’un monument': ('?s wdt:P31/wdt:P279* wd:Q4989906; wdt:P17 ?a.', 45), 'Sciences, symbole d’un élément': ('?s wdt:P31 wd:Q11344; wdt:P246 ?a.', 60),
 'Sciences, inventeur ou découvreur': ('?s wdt:P61 ?a.', 60), 'Arts, peintre d’un tableau': ('?s wdt:P31 wd:Q3305213; wdt:P170 ?a.', 25),
 'Arts, architecte d’un bâtiment': ('?s wdt:P84 ?a.', 50), 'Lettres, auteur d’un livre': ('?s wdt:P31 wd:Q7725634; wdt:P50 ?a.', 45), 'Lettres, auteur d’une pièce': ('?s wdt:P31 wd:Q25379; wdt:P50 ?a.', 25),
 'Musique, compositeur d’un opéra': ('?s wdt:P31 wd:Q1344; wdt:P86 ?a.', 20), 'Histoire, année d’une bataille': ('?s wdt:P31 wd:Q178561; wdt:P585 ?a.', 45),
 'Histoire, pays d’un chef d’État': ('?s wdt:P39/wdt:P279* wd:Q48352; wdt:P27 ?a.', 110), 'Sport, sport d’un athlète': ('?s wdt:P106/wdt:P279* wd:Q2066131; wdt:P641 ?a.', 90),
 'Sport, inventé dans quel pays': ('?s wdt:P31/wdt:P279* wd:Q31629; wdt:P495 ?a.', 40), 'Cinéma, réalisateur d’un film': ('?s wdt:P31 wd:Q11424; wdt:P57 ?a.', 60),
 'Automobile, constructeur d’un modèle': ('?s wdt:P31 wd:Q3231690; wdt:P176 ?a.', 20), 'Automobile, pays d’une marque': ('?s wdt:P31 wd:Q786820; wdt:P17 ?a.', 30), 'Horlogerie, pays d’une marque': ('?s wdt:P452/wdt:P279* wd:Q1069958; wdt:P17 ?a.', 5),
}
for t, (m, n) in T.items():
    r = q(f'SELECT DISTINCT ?s ?a ?n WHERE {{ {m} ?s wikibase:sitelinks ?n. FILTER(?n >= {n}) }} LIMIT 3000')
    ids = [x['s']['value'].rsplit('/', 1)[1] for x in r]; random.seed(1); un = list(dict.fromkeys(ids)); ech = random.sample(un, min(60, len(un))); lab = collections.defaultdict(dict)
    vals = {x['a']['value'].rsplit('/', 1)[1] for x in r if x['s']['value'].rsplit('/', 1)[1] in ech and '/entity/Q' in x['a']['value']}
    for x in q('SELECT ?s ?l WHERE { VALUES ?s { ' + ' '.join('wd:' + i for i in {*ech, *vals}) + ' } ?s rdfs:label ?l. }') if ech else []:
        g = x['l'].get('xml:lang'); g = {'nb': 'no'}.get(g, g); lab[x['s']['value'].rsplit('/', 1)[1]].setdefault(g, x['l']['value'])
    cov = {l: round(100 * sum(l in lab[i] for i in ech) / max(1, len(ech))) for l in L}; low = [f'{l} {c}' for l, c in cov.items() if c < 80]
    print(f'CULTURE {t} : {len(un)} sujets ; langues sous 80 % : {" ".join(low) or "aucune"}', flush=True)
    for x in random.sample(r, min(3, len(r))):
        s, a = x['s']['value'].rsplit('/', 1)[1], x['a']['value'].rsplit('/', 1)[-1]; print('   ', lab[s].get('fr', s), '->', lab[a].get('fr', a))
    time.sleep(3)
