"""Word Quest : les mots d'un domaine et leur définition, langue par langue. Les idées sont des sens du Wiktionnaire anglais (quetes_idees.py), avec leurs
traductions ; dans une autre langue, la définition est celle que son dictionnaire complet donne du même sens (choisie en comparant les phrases).

python quetes.py idees idees.jsonl.gz <sortie>            : themes.json et l'anglais
python quetes.py langue <L> <themes.json> <complets> <sortie>
python quetes.py assemble <entrée> <sortie>               : quete-<domaine>-<L>.tsv.gz (idée, mots séparés par |, définition), quetes.json
Tout vient de textes CC BY-SA 4.0."""
import collections, glob, gzip, json, os, random, re, struct, sys, unicodedata, zlib
import numpy as np

# domaine : (domaines du sens, catégories, mots de la définition quand seule la page est classée)
TH = {
 'auto': ('automotive vehicles', 'Automotive|Automotive parts|Vehicles|Engines|Trucks|Motorcycles|Automobiles', r'\b(engines?|motor|cars?|vehicles?|trucks?|tyres?|tires?|brakes?|axles?|automobiles?|fuel|gearbox|exhaust|windscreen|windshield)\b'),
 'atelier': ('mechanical-engineering mechanics mechanical metallurgy metalworking tools glassblowing', 'Tools|Metalworking|Mechanics|Fasteners|Machines|Metallurgy|Measuring instruments|Hand tools|Power tools|Welding|Mechanisms|Alloys|Metals|Gears', r'\b(tools?|metals?|machines?|screws?|bolts?|nuts?|drill\w*|hammer\w*|steel|iron|gears?|shafts?|instrument|device|fasten\w*)\b'),
 'nautique': ('nautical shipbuilding rowing sailing', 'Nautical|Ship parts|Watercraft|Sailing|Rowing|Ships|Boats|Navigation', r'\b(ships?|boats?|vessels?|sails?|sailing|hulls?|masts?|decks?|anchor|sea|nautical|harbou?r)\b'),
 'informatique': ('computing programming software networking databases graphical-user-interface computer-hardware computer-graphics computer cryptography computing-theory', 'Computing|Programming|Internet|Software|Computer security|Networking|Databases|Computer hardware|Graphical user interface|Computer languages|Data management|Computer science', r'\b(comput\w+|software|data|files?|program\w*|network|internet|web|keyboard|screen)\b'),
 'electricite': ('electricity electronics electrical-engineering electrical telecommunications telephony radio', 'Electricity|Electronics|Telecommunications|Electrical engineering|Telephony|Radio|Electromagnetism|Light sources', r'\b(electr\w+|current|voltage|circuits?|signals?|telephone|radio|light)\b'),
 'batiment': ('construction masonry carpentry woodworking architecture furniture', 'Construction|Architecture|Carpentry|Woodworking|Masonry|Building materials|Buildings|Rooms|Architectural elements|Furniture|Roofing|Woods|Building and construction|Walls and fences', r'\b(buildings?|walls?|roofs?|houses?|floors?|bricks?|wood\w*|windows?|doors?|rooms?|concrete|structure|furniture|beams?)\b'),
 'horlogerie': ('horology jewelry', 'Clocks|Watches|Timekeeping|Horology|Jewelry|Gems|Timepieces', r'\b(clocks?|watch(?:es)?|jewel\w*|gems?|ring|necklace|ornament|precious)\b'),
 'cuisine': ('cooking food beverages wine oenology baking brewing', 'Cooking|Foods|Cakes and pastries|Meats|Vegetables|Fruits|Spices and herbs|Beverages|Alcoholic beverages|Kitchenware|Desserts|Breads|Cheeses|Cookware and bakeware|Food and drink|Eating utensils|Dairy products|Sauces|Soups|Pasta|Nuts|Restaurants|Cereals|Wine|Beer', r'\b(food|dish|eaten|edible|cook\w*|fruit|vegetable|meat|bread|cake|drink|beverage|kitchen|sauce|soup|flavou?r\w*|milk|cheese|dough|spice|sweet)\b'),
 'medecine': ('medicine pathology surgery pharmacology dentistry oncology cardiology immunology veterinary dermatology psychiatry virology ophthalmology epidemiology neurology hematology', 'Medicine|Diseases|Surgery|Pathology|Pharmaceutical drugs|Dentistry|Healthcare occupations|Medical equipment|Medical signs and symptoms|Injuries|Vaccines|Hygiene', r'\b(disease|medic\w+|patient|surg\w+|treat\w*|pain|wound|drug|infection|health|teeth|tooth|doctor|illness|hospital)\b'),
 'anatomie': ('anatomy physiology neuroanatomy zootomy', 'Anatomy|Body parts|Organs|Skeleton|Muscles|Bones|Organ systems|Bodily fluids|Animal body parts|Face|Skin|Hair', r'\b(body|bones?|muscles?|organs?|blood|skin|limb|head|hand|arm|leg|foot|brain|heart|finger|tissue)\b'),
 'biologie': ('biology botany zoology genetics microbiology cytology ecology biochemistry entomology ornithology mycology ichthyology', 'Biology|Botany|Zoology|Genetics|Ecology|Plant anatomy|Cytology|Mammals|Birds|Insects|Fish|Flowers|Trees|Reptiles|Amphibians|Fungi|Rodents|Mollusks|Crustaceans|Shrubs|Primates|Baby animals|Male animals|Female animals|Birds of prey|Arachnids', r'\b(plants?|animals?|birds?|trees?|species|genus|family|insects?|flowers?|cells?|fish|mammals?|organisms?|young|leaves|leaf)\b'),
 'chimie': ('chemistry organic-chemistry inorganic-chemistry', 'Chemistry|Organic compounds|Inorganic compounds|Chemical elements|Laboratory equipment|Acids', r'\b(chemical\w*|element|compound|acid|gas|metal|molecules?|atom\w*|substance|liquid|solution)\b'),
 'physique': ('physics optics thermodynamics astronomy astrophysics', 'Physics|Astronomy|Optics|Physical quantities|Planets|Celestial bodies|SI units|Units of measure', r'\b(energy|force|light|planets?|stars?|sun|moon|unit|speed|mass|temperature|particles?|motion|electr\w+)\b'),
 'maths': ('mathematics geometry algebra arithmetic statistics logic trigonometry calculus', 'Mathematics|Geometry|Algebra|Arithmetic|Statistics|Shapes|Curves|Polygons', r'\b(numbers?|angles?|lines?|sides?|figure|function|equation|curve|polygon|sets?|shape)\b'),
 'terre': ('geology mineralogy geography meteorology climatology volcanology hydrology oceanography mining', 'Geology|Minerals|Geography|Meteorology|Landforms|Rocks|Weather|Wind|Water|Climate|Bodies of water|Mining|Snow|Atmosphere', r'\b(rocks?|minerals?|land|water|river|sea|mountain|wind|rain|snow|weather|earth|soil|lake|storm|valley|island|coast)\b'),
 'agriculture': ('agriculture horticulture forestry', 'Agriculture|Horticulture|Farming|Forestry|Gardening|Livestock|Agricultural tools', r'\b(crops?|farm\w*|soil|land|plants?|animals?|field|harvest\w*|cattle|garden\w*|grain|livestock)\b'),
 'transport': ('aviation aeronautics aerospace railways rail-transport road', 'Aviation|Aeronautics|Rail transportation|Roads|Transport|Aircraft|Bicycle parts|Travel|Bicycles|Spacecraft', r'\b(aircraft|air\w*|planes?|trains?|rail\w*|roads?|passengers?|traffic|flight|fly\w*|bicycle|travel\w*|vehicles?|transport\w*|street)\b'),
 'textile': ('textiles sewing weaving fashion clothing knitting', 'Textiles|Sewing|Clothing|Fabrics|Footwear|Headwear|Fashion|Knitting|Weaving|Underwear|Undergarments|Outerwear', r'\b(cloth\w*|fabric|garment|worn|wear\w*|shoes?|hat|sew\w*|thread|wool|cotton|textile|dress|leather)\b'),
 'droit': ('law law-enforcement criminology property intellectual-property', 'Law|Criminal law|Law enforcement|Property law|Crime|Legal occupations|Prison', r'\b(law|legal\w*|court|crime|criminal|judge|police|trial|rights?|contract|property|prison)\b'),
 'economie': ('finance accounting banking economics marketing commerce insurance management advertising trading', 'Finance|Economics|Accounting|Banking|Marketing|Business|Money|Trading|Insurance|Taxation|Management|Retail|Stock market', r'\b(money|business|compan\w+|pay\w*|bank|goods|price|market|tax\w*|sell\w*|sale|employ\w*|financial|customers?|work\w*)\b'),
 'sports': ('sports', 'Sports|Football (soccer)|Tennis|Athletics|Swimming|Gymnastics|Sports equipment|Winter sports|Cycling|Exercise|Racquet sports', r'\b(sports?|play\w*|ball|game|race|athlete|team|swim\w*|exercise|match|competition)\b'),
 'musique': ('music', 'Music|Musical instruments|Musicians|Musical genres|Percussion instruments|String instruments|Singing|Wind instruments', r'\b(music\w*|instrument|sing\w*|songs?|notes?|play\w*|sound|tone)\b'),
 'arts': ('art arts theater dance dancing photography film cinematography performing-arts ceramics painting sculpture television broadcasting', 'Art|Theater|Dances|Dance|Photography|Film|Painting|Sculpture|Artistic works|Ceramics|Television|Artists|Colors', r'\b(art\w*|paint\w*|pictures?|films?|theat\w+|danc\w*|stage|images?|photograph\w*|sculpt\w*|actor|camera|movie)\b'),
 'lettres': ('literature poetry grammar linguistics rhetoric narratology journalism publishing printing typography phonetics', 'Literature|Poetry|Grammar|Linguistics|Rhetoric|Books|Writing|Journalism|Newspapers|Punctuation|Printing|Typography|Writing instruments|Parts of speech', r'\b(words?|book|writ\w+|language|text|story|poem|sentence|newspaper|letters?|speech|verb|noun|print\w*)\b'),
 'histoire': ('history archaeology mythology monarchy nobility heraldry numismatics', 'History|Archaeology|Mythology|Monarchy|Ancient Rome|Ancient Greece|Nobility|Armor|Heads of state|Mythological creatures|Titles', r'\b(ancient|king\w*|queen|medieval|empire|roman|greek|god\w*|ruler|castle|myth\w*|knight|century|prehistoric)\b'),
 'humaines': ('psychology philosophy sociology education anthropology ethics political-science social-science social-sciences politics', 'Psychology|Philosophy|Sociology|Education|Politics|Schools|Government|Emotions|Democracy|Personality', r'\b(school|student|teach\w*|people|society|mind|feel\w*|political|government|vote\w*|theory|behavio\w+|learn\w*|belief)\b'),
}
TH = {k: (set(a.split()), {'en:' + x for x in b.split('|')}, re.compile(c, re.I)) for k, (a, b, c) in TH.items()}
NON = {'sexuality', 'sex', 'BDSM', 'drugs', 'LGBT', 'pornography', 'cannabis'}
NONC = {'en:Sex', 'en:Genitalia', 'en:Prostitution', 'en:Sexuality', 'en:Recreational drugs', 'en:Vulgarities', 'en:Swear words', 'en:Pornography', 'en:Fetishism', 'en:BDSM', 'en:Suicide', 'en:Violence', 'en:Torture', 'en:Contraception'}
CAT_NON = re.compile(r'slang|colloquialisms|vulgar|derogatory|offensive|obsolete|archaic|dated|historical|rare senses|ethnic slurs|nonce', re.I)
SANS_ESPACE = {'zh', 'ja', 'th'}
VOY = None

def norm(t): return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if not unicodedata.combining(c))

def propre(d, mots, L='en'):
    """La définition sans le mot à trouver ni ses proches parents ; '' : elle n'aide pas, ou elle le donne."""
    d = re.sub(r'\s*\((?:see|See|voir|Voir|cf\.?)[^)]*\)', '', re.sub(r'^(?:\([^)]{1,70}\)[ ,:]*)+', '', d.replace('\t', ' ').replace('\n', ' '))).strip()
    d = re.sub(r'\s+', ' ', re.sub(r'\[[^\]]{0,60}\]', '', d))
    if len(d) > 230:
        c = re.match(r'.{60,230}?[.;。](?=\s|$)', d); d = c[0].rstrip(' ;') if c else ''
    if not d or re.match(r'(?:synonym|alternative|plural|abbreviation|initialism|ellipsis|short for|clipping|misspelling|see |a surname|relating to|of or |of, |pertaining|used (?:other than|to form)|synonyme|variante|pluriel|abréviation|relatif|qui (?:a|est) relati|sinónimo|sinonimo|abreviatura|abbreviazione|plurale|relativo|Synonym|Abkürzung|Kurzform|sinônimo)', d, re.I): return ''
    if L in SANS_ESPACE:
        n = 0
        for m in mots:
            if m in d: n += d.count(m); d = d.replace(m, '…')
        return d if len(d) >= 9 and n <= 2 else ''
    racines = [norm(w)[:max(4, min(6, len(w) - 1))] if len(w) >= 5 else norm(w) for m in mots for w in re.findall(r"[^\W\d_]+", m) if len(w) >= 3]
    n = 0; out = []
    for x in re.split(r"([^\W\d_]+)", d):
        k = norm(x)
        if len(k) >= 3 and any((k.startswith(r) if len(r) >= 4 else k == r) for r in racines):
            n += 1; x = '…'
        out.append(x)
    d = ''.join(out); reste = len(re.findall(r"[^\W\d_]{2,}", d))
    return d if n <= 2 and reste >= (9 if n == 2 else 7 if n else 5) else ''

def rogne(L, w):
    w = re.sub(r'\s*[(（][^)）]*[)）]', '', w.replace('\t', ' ').replace('|', '/')).strip(' .,;:«»“”„"')
    if L in ('ar', 'he', 'fa'): w = ''.join(c for c in unicodedata.normalize('NFC', w) if unicodedata.category(c) != 'Mn').replace('ـ', '')
    if L in ('ru', 'uk', 'bg'): w = w.replace('\u0301', '').replace('\u0300', '')
    if L == 'zh': w = T2S(w.split('/')[0].strip())
    if not w or len(w) > 45 or len(w.split()) > 4 or re.search(r'[\d\\()\[\]<>=%~*]', w) or not w[0].isalpha(): return ''
    rng = {'ru': '\u0400-\u04ff', 'uk': '\u0400-\u04ff', 'bg': '\u0400-\u04ff', 'el': '\u0370-\u03ff\u1f00-\u1fff', 'ar': '\u0600-\u06ff', 'fa': '\u0600-\u06ff', 'he': '\u0590-\u05ff', 'zh': '\u3400-\u9fff', 'ja': '\u3040-\u30ff\u3400-\u9fff', 'ko': '\uac00-\ud7a3', 'th': '\u0e00-\u0e7f', 'hi': '\u0900-\u097f'}.get(L, 'A-Za-z\u00c0-\u024f\u1e00-\u1eff')
    return w if re.fullmatch(rf"[{rng}\s'’·・ー\-/\u200c\u0e00-\u0e7f\u0900-\u097f]+", w) else ''

def modele():
    try:
        from sentence_transformers import SentenceTransformer
        M = SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
        return lambda l: M.encode(list(l), normalize_embeddings=True, batch_size=128, show_progress_bar=False) if len(l) else np.zeros((0, 384), 'float32')
    except ImportError:  # essai sans modèle : morceaux de mots communs
        def e(l):
            v = np.zeros((len(l), 512), 'float32')
            for i, t in enumerate(l):
                for w in re.findall(r'[^\W\d_]{3,}', norm(t)):
                    if w not in ('the', 'and', 'for', 'with', 'that', 'which', 'used'): v[i, zlib.crc32(w[:5].encode()) % 512] += 1
            return v / np.maximum(1e-6, np.linalg.norm(v, axis=1, keepdims=True))
        return e

def wkp(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[4:8])[0]; p = 8 + n; k = struct.unpack('<I', b[p:p + 4])[0]
    pos = struct.unpack(f'<{k + 1}I', b[p + 4:p + 4 + 4 * (k + 1)]); s = p + 4 + 4 * (k + 1)
    for i in range(k): yield from json.loads(zlib.decompress(b[s + pos[i]:s + pos[i + 1]]))

def key(t): return re.sub(r'\s+', ' ', t.strip().lower().replace('’', "'").replace('‘', "'"))

if __name__ == '__main__':
    if sys.argv[1] == 'idees':
        src, out = sys.argv[2:4]; os.makedirs(out, exist_ok=True); emb = modele()
        E = [json.loads(l) for l in gzip.open(src, 'rt', encoding='utf-8')]
        TT, CC = set().union(*(a for a, _, _ in TH.values())), set().union(*(b for _, b, _ in TH.values()))
        E = [e for e in E if e['w'][:1].islower() and len(e['w']) > 2 and (CC & set(e['c']) or any(TT & set(s['t']) or CC & set(s['c']) for s in e['s']))]
        P = [(e, h) for e in E for h in e['tr'] if h]; print('MOTS', len(E), 'SENS', len(P), flush=True)
        hv = emb([h for _, h in P]); gl = {}
        for e in E:
            for s in e['s']: gl.setdefault((s['p'] + ' ' + s['g']).strip(), len(gl))
        gv = emb(list(gl)); A = collections.defaultdict(list)
        for (e, h), v in zip(P, hv):
            S = e['s']; sc = [float(gv[gl[(s['p'] + ' ' + s['g']).strip()]] @ v) for s in S]; j = int(np.argmax(sc)); s = S[j]
            if sc[j] < (.3 if len(S) == 1 else .45) or s['x'] or NON & set(s['t']) or NONC & set(s['c']) or any(CAT_NON.search(c) for c in s['c']): continue
            if re.match(r'\(?(?:slang|obsolete|archaic|figurat)', h, re.I) or NONC & set(e['c']): continue
            d = propre(s['g'], [e['w']])
            if not d: continue
            d = d[0].upper() + d[1:]; top, cat, mot = set(s['t']), set(s['c']), set(e['c']); txt = s['g'] + ' ' + h
            for t, (tt, cc, rx) in TH.items():
                if tt & top or cc & cat or (cc & mot and rx.search(txt)):
                    A[t].append({'w': [e['w']], 'pos': e['pos'], 'h': h, 'g': s['g'], 'd': d, 'tr': e['tr'][h]})
        for t, l in A.items():
            # Deux noms d'une même chose (« hood », « bonnet ») : une seule idée
            by, out2 = {}, []
            for x in sorted(l, key=lambda x: -len(x['tr'])):
                f = [norm(x['tr'].get(k, [''])[0]) for k in ('fr', 'de', 'es', 'it', 'ru')]
                y = next((y for y in by.get((x['pos'], f[0]), []) if sum(a == b != '' for a, b in zip(f, y['f'])) >= 3), None) if f[0] else None
                if y: y['w'] += [w for w in x['w'] if w not in y['w']]; continue
                x['f'] = f; by.setdefault((x['pos'], f[0]), []).append(x); out2.append(x)
            for i, x in enumerate(out2): x['id'] = f"{x['w'][0]}#{i}"; del x['f']; x['d'] = propre(x['d'], x['w']) or x['d']
            A[t] = out2
        json.dump(A, open(f'{out}/themes.json', 'w'), ensure_ascii=False); random.seed(2)
        for t, l in sorted(A.items()):
            print('THEME', t, len(l)); [print('   ', '|'.join(x['w']), '=', x['d'], '=>', '|'.join(x['tr'].get('fr', ['-']))) for x in random.sample(l, min(8, len(l)))]
    elif sys.argv[1] == 'langue':
        L, th, comp, out = sys.argv[2:6]; os.makedirs(out, exist_ok=True); A = json.load(open(th)); T2S = lambda x: x
        if L == 'zh':
            import opencc; T2S = opencc.OpenCC('t2s').convert
        if L == 'en':
            for t, l in A.items():
                with open(f'{out}/quete0-{t}-en.tsv', 'w') as f: [f.write(f"{x['id']}\t{'|'.join(x['w'][:4])}\t{x['d']}\n") for x in l]
            sys.exit()
        need = {}
        for l in A.values():
            for x in l:
                x['m'] = list(dict.fromkeys(w for w in (rogne(L, w) for w in x['tr'].get(L, [])) if w))[:4]
                for w in x['m']: need[key(w)] = []
        for w, r in wkp(f'{comp}/complet-{L}.wkp'):
            if key(w) in need: need[key(w)] += [(z[0], z[1]) for z in r.get('d', {}).get(L, []) if len(z) > 1 and z[0] in ('n', 'v')]
        emb = modele(); random.seed(3)
        for t, l in sorted(A.items()):
            l = [x for x in l if x['m']]; c = []
            for x in l:
                p = 'n' if x['pos'] == 'noun' else 'v'
                for w in x['m'][:3]:
                    for q, d in need[key(w)][:14]:
                        e = propre(d, x['m'], L)
                        if q == p and e: c.append((x['id'], len([1 for a, _ in need[key(w)] if a == p]), e, d))
            G = {x['id']: v for x, v in zip(l, emb([x['h'] + ' : ' + x['g'][:300] for x in l]))}; D = emb([d for *_, d in c]); B = {}
            for (i, n, e, _), v in zip(c, D):
                s = float(G[i] @ v)
                if s >= (.42 if n == 1 else .5) and s > B.get(i, (0, ''))[0]: B[i] = (s, e)
            with open(f'{out}/quete0-{t}-{L}.tsv', 'w', encoding='utf-8') as f:
                for x in l: d = B.get(x['id'], (0, ''))[1]; f.write(f"{x['id']}\t{'|'.join(x['m'])}\t{d[:1].upper() + d[1:]}\n")
            print('QUETE', L, t, len(l), len(B), flush=True)
            for i in random.sample(sorted(B), min(2, len(B))): print('  EX', i, next(x['m'] for x in l if x['id'] == i), f'{B[i][0]:.2f}', B[i][1][:170])
    else:
        src, out = sys.argv[2:4]; os.makedirs(out, exist_ok=True); INFO = {}
        for f in sorted(glob.glob(f'{src}/**/quete0-*.tsv', recursive=True)):
            t, L = re.match(r'quete0-(.+)-(\w\w)\.tsv', os.path.basename(f)).groups(); r = open(f, 'rb').read(); g = f'{out}/quete-{t}-{L}.tsv.gz'
            open(g, 'wb').write(gzip.compress(r, 9, mtime=0)); l = r.decode().splitlines()
            INFO.setdefault(t, {})[L] = [len(l), sum(not x.endswith('\t') for x in l), os.path.getsize(g)]
        s = json.dumps(INFO, separators=(',', ':')); open(f'{out}/quetes.json', 'w').write(s)
        for t in INFO: print('INFO ' + json.dumps({t: INFO[t]}, separators=(',', ':')))
