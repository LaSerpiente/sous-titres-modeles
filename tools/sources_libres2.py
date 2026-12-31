"""Dictionnaires libres des langues ajoutées en 0.9.109 (même forme que sources_libres.py), et leurs formes fléchies.

  lv  Tēzaurs.lv, été 2026, AI Lab, Université de Lettonie (CC BY-SA 4.0)
  no  Bokmålsordboka, Universitetet i Bergen et Språkrådet (CC BY 4.0) ; formes : Norsk ordbank (CC BY 4.0)
  da  DanNet, Université de Copenhague et DSL (CC BY-SA 4.0) ; formes : Det Centrale Ordregister, Dansk Sprognævn (CC0)
  et  Eesti Wordnet 2.7, Université de Tartu (CC BY-SA 4.0)
  sl  Open Slovene WordNet, Institut Jožef Stefan (CC BY-SA 4.0) ; Sopomenke 2.0 et Sloleks 3.0, CJVT, Université de Ljubljana (CC BY-SA 4.0)
  hr  formes : hrLex 1.3, N. Ljubešić (CC BY-SA 4.0)
  sk et hu bg  formes : MULTEXT-East free lexicons 4.0 (CC BY-SA 4.0)
  lt  formes : ispell-lt, A. Agejevas (BSD)
  vi  fréquences des mots composés : Wikipédia en vietnamien (CC BY-SA)"""
import gzip, html, io, json, re, urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET

UA = {'User-Agent': 'Mozilla/5.0 (sous-titres-modeles CI)'}
CL = 'https://www.clarin.si/repository/xmlui/bitstream/handle/11356/'


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


sq = lambda s: re.sub(r'\s+', ' ', html.unescape(s or '')).strip()  # noqa: E731
cap = lambda s: s[:1].upper() + s[1:]  # noqa: E731
_ili = {}


def anglais():
    """Concept (ILI) -> (mots anglais, définition anglaise), d'après l'Open English WordNet."""
    if not _ili:
        import wn
        wn.config.allow_multithreading = True
        wn.download('oewn:2024', progress_handler=None)
        for s in wn.Wordnet('oewn:2024').synsets():
            i = s.ili
            i = getattr(i, 'id', i)
            if i:
                _ili[i] = ([x.replace('_', ' ') for x in s.lemmas()][:3], s.definition())
    return _ili


LVP = {'Lietvārds': 'n', 'Darbības vārds': 'v', 'Īpašības vārds': 'a', 'Apstākļa vārds': 'r', 'Vietniekvārds': 'o', 'Prievārds': 's', 'Saiklis': 'c', 'Partikula': 'r', 'Skaitļa vārds': 'u', 'Izsauksmes vārds': 'i', 'Divdabis': 'a'}


def tezaurs():
    z = zipfile.ZipFile(io.BytesIO(get('https://repository.clarin.lv/repository/xmlui/bitstream/handle/20.500.12574/160/tezaurs_2026_3_tei.xml.zip?sequence=1&isAllowed=y')))
    with z.open(z.namelist()[0]) as f:
        cur = []
        for line in io.TextIOWrapper(f, encoding='utf-8'):
            if '<entry ' in line:
                cur = []
            cur.append(line)
            if '</entry>' in line:
                yield ''.join(cur)


def lv():
    en = anglais()
    for e in tezaurs():
        kind = re.search(r'<entry [^>]*type="([^"]*)"', e)
        if kind and kind[1] == 'foreign':
            continue
        body = e.split('<sense', 1)
        if len(body) < 2:
            continue
        g = lambda t, x: [sq(y) for y in re.findall(rf'<gram type="{t}">([^<]*)', x)]  # noqa: E731
        gl, il = [], None
        for s in re.split(r'(?=<sense )', '<sense' + body[1]):
            d = re.search(r'<def>(.*?)</def>', s, re.S)
            if not d:
                continue
            lab = [x for x in dict.fromkeys(g('Lietojums', s.split('<def>')[0]) + g('Joma', s.split('<def>')[0])) if x][:2]
            t = sq(re.sub(r'<[^>]+>', '', d[1])).strip(' ;')
            if len(t) > 1:
                gl.append((f"({', '.join(lab)}) " if lab else '') + cap(t[:500]))
            m = re.search(r'subtype="omw" target="(i\d+)"', s)
            if m and il is None:
                il = m[1]
        if not gl:
            continue
        for m in re.finditer(r'<form [^>]*type="(lemma|variant|derivative|variantDerivative)">(.*?)</gramGrp>\s*</form>', body[0], re.S):
            if m[1] != 'lemma' and m[1] != 'variant':
                continue
            w = re.search(r'<orth type="lemma">([^<]+)', m[2])
            if not w:
                continue
            w = sq(w[1])
            p = next((LVP[x] for x in g('Vārdšķira', m[2]) if x in LVP), 'x' if ' ' in w or g('Vairākvārdu_leksēmas_tips', m[2]) else 'n')
            if g('Īpašvārda_veids', m[2]):
                p = 'p'
            lab = [x for x in g('Lietojums', m[2]) + g('Joma', m[2]) if x][:2]
            tr = {'en': [cap(x) for x in en[il][0]]} if il in en else {}
            yield w, p, 'lv', [(f"({', '.join(lab)}) " if lab and not x.startswith('(') else '') + x for x in gl[:10]], None, tr


NOP = {'NOUN': 'n', 'VERB': 'v', 'ADJ': 'a', 'ADV': 'r', 'PRON': 'o', 'DET': 'd', 'DET_Q': 'u', 'ADP': 's', 'CCONJ': 'c', 'SCONJ': 'c', 'INTJ': 'i', 'PROPN': 'p', 'EXPR': 'x', 'ABBR': 'b', 'INFM': 's', 'COMPPFX': None, 'PFX': None, 'SFX': None, 'SYM': None}


def no():
    B = 'https://ord.uib.no/bm/'
    c = {k: v['expansion'] for k, v in json.loads(get(B + 'concepts.json'))['concepts'].items()}
    cl = {}
    for w, a, k, _ in json.loads(get(B + 'fil/lemma.json')):
        cl.setdefault(a, k)
    raw = gzip.decompress(get(B + 'fil/article.json.gz'))
    try:
        arts = json.loads(raw)
    except ValueError:
        arts = [json.loads(x.strip().rstrip(b',')) for x in raw.split(b'\n') if len(x) > 5]
    if isinstance(arts, dict):
        arts = list(arts.values())
    print('BOKMÅLSORDBOKA', len(arts), str(arts[0])[:300], flush=True)

    def txt(x):
        it = iter(x.get('items') or [])

        def one(_):
            i = next(it, None)
            if not i:
                return ''
            t = i.get('type_')
            if t == 'entity':
                return c.get(i.get('id'), i.get('id') or '')
            if t == 'article_ref':
                l = i.get('lemmas') or [{}]
                return i.get('word_form') or (l[0].get('lemma') if isinstance(l[0], dict) else l[0]) or ''
            return txt(i) if '$' in (i.get('content') or '') else i.get('text') or i.get('content') or (f"{i.get('num')}/{i.get('denom')}" if i.get('num') else '')
        return sq(re.sub(r'\$', one, x.get('content') or ''))

    def walk(els, out, subs):
        for x in els or []:
            t = x.get('type_')
            if t == 'definition':
                walk(x.get('elements'), out, subs)
            elif t == 'explanation':
                y = txt(x).strip(' ;:')
                if len(y) > 1:
                    out.append(cap(y))
            elif t == 'sub_article' and (x.get('article') or {}).get('body'):
                subs.append(x['article'])

    def art(a, k):
        l = [y.get('lemma') if isinstance(y, dict) else y for y in a.get('lemmas') or []]
        out, subs = [], []
        walk((a.get('body') or {}).get('definitions'), out, subs)
        if k and out:
            for w in dict.fromkeys(l):
                if w and not w.startswith('-') and not w.endswith('-'):
                    yield w, k, 'no', out[:12], None, {}
        for s in subs:
            yield from art(s, 'x')
    for a in arts:
        yield from art(a, NOP.get(a.get('word_class') or cl.get(a.get('article_id')), 'n'))


def lmf(x, lang, champ=None):
    """WordNet au format WN-LMF : (mot, nature, définition, concept, autres mots, concept père)."""
    root = ET.fromstring(x)
    S, mem, gen = {}, {}, {}
    for s in root.iter('Synset'):
        d = [y for y in s.findall('Definition') if champ is None or y.get('language') in champ]
        S[s.get('id')] = (sq(d[0].text) if d and d[0].text else '', s.get('ili'))
        gen[s.get('id')] = next((r.get('target') for r in s.findall('SynsetRelation') if r.get('relType') == 'hypernym'), None)
    L = []
    for e in root.iter('LexicalEntry'):
        w = sq(e.find('Lemma').get('writtenForm')).replace('_', ' ')
        p = {'n': 'n', 'v': 'v', 'a': 'a', 's': 'a', 'r': 'r'}.get(e.find('Lemma').get('partOfSpeech'), 'x')
        for s in e.findall('Sense'):
            L.append((w, p, s.get('synset')))
            mem.setdefault(s.get('synset'), []).append(w)
    for w, p, s in L:
        d, i = S.get(s, ('', None))
        yield w, p, d, i, [y for y in mem[s] if y != w][:8], (mem.get(gen.get(s)) or [None])[0]


def lire(L):
    if L == 'da':
        return lmf(gzip.decompress(get('https://wordnet.dk/export/wn-lmf/dn')), L)
    if L == 'sl':
        z = zipfile.ZipFile(io.BytesIO(get(CL + '1888/open_slovene_wordnet_1.0.zip')))
        # (ses définitions slovènes sont des traductions automatiques non relues : les définitions anglaises, elles, sont d'origine)
        return lmf(z.read(next(n for n in z.namelist() if n.endswith('.xml'))), L, ('sl?',))
    A = 'https://gitlab.keeleressursid.ee/api/v4/projects/avalik%2Fdata/repository/'
    f = [x['path'] for x in json.loads(get(A + 'tree?path=estwn/estwn-et-2.7&per_page=100&recursive=true')) if x['path'].endswith(('.xml', '.xml.gz', '.zip'))]
    print('ESTWN', f, flush=True)
    f = next((x for x in f if 'ext' not in x), f[0])
    x = get(A + 'files/' + urllib.parse.quote(f, safe='') + '/raw?ref=master')
    if f.endswith('.gz'):
        x = gzip.decompress(x)
    if f.endswith('.zip'):
        z = zipfile.ZipFile(io.BytesIO(x))
        x = z.read(next(n for n in z.namelist() if n.endswith('.xml')))
    return lmf(x, L)


def filet(L):
    def f():
        en = anglais()
        for w, p, d, i, syn, gen in lire(L):
            tr = {'en': [cap(x) for x in en[i][0]]} if i in en else {}
            if d.endswith(('…', '...')):
                d = re.sub(r'\s*\S*(?:…|\.\.\.)$', '…', d)
            if d and len(d) > 2:
                yield w, p, L, [cap(d[:400])], None, tr
            elif tr:
                yield w, p, None, [], None, tr
                if en[i][1]:
                    yield w, p, 'en?', [cap(en[i][1])], None, {}
            elif gen and gen != w and L == 'da':
                yield w, p, 'da?', ['Slags ' + gen], None, {}
    return f


def syn_filet(L):
    def f():
        for w, p, d, i, syn, gen in lire(L):
            if syn:
                yield w, p, syn
    return f


def syn_sl():
    z = zipfile.ZipFile(io.BytesIO(get(CL + '1916/CJVT-Thesaurus-of-Modern-Slovene-v2.zip')))
    P = {'N': 'n', 'V': 'v', 'A': 'a', 'R': 'r', 'P': 'o', 'S': 's', 'C': 'c', 'M': 'u'}
    with z.open(next(n for n in z.namelist() if n.endswith('.xml'))) as f:
        for _, e in ET.iterparse(f):
            if e.tag != 'entry':
                continue
            w = sq(e.findtext('.//lemma'))
            m = next((P.get((x.get('msd') or ' ')[0]) for x in e.iter('lexeme')), None) if ' ' not in w else 'x'
            s = [(float(x.get('synonymScore') or 1), sq(x.text)) for x in e.iter('relatedSense') if x.get('synonymType') == 'core' and x.text]
            if w and s:
                yield w, m or 'x', [x for _, x in sorted(s, reverse=True)][:8]
            e.clear()


def formes(L):
    """(forme, mot) des lexiques de formes libres."""
    if L == 'hr':
        for x in gzip.open(io.BytesIO(get(CL + '1232/hrLex_v1.3.gz')), 'rt', encoding='utf-8'):
            t = x.rstrip('\n').split('\t')
            if len(t) > 2 and t[2][:1] not in 'ZX':
                yield t[0], t[1]
    elif L == 'da':
        for x in get('https://ordregister.dk/files/cor1.5.1.0.tsv').decode('utf-8').split('\n'):
            t = x.split('\t')
            if len(t) > 4:
                yield t[4], t[1]
    elif L == 'no':
        for x in get('https://ord.uib.no/bm/fil/boys.csv').decode('utf-8').split('\n'):
            t = [y.strip() for y in x.strip().split('|') if y.strip()]
            for y in t[1:]:
                yield y, t[0]
    elif L == 'sl':
        z = zipfile.ZipFile(io.BytesIO(get(CL + '1745/Sloleks.3.0.zip')))
        for n in z.namelist():
            if n.endswith('.xml'):
                with z.open(n) as f:
                    lem = None
                    for line in io.TextIOWrapper(f, encoding='utf-8'):
                        if '<lemma' in line and (m := re.search(r'<lemma[^>]*>([^<]+)', line)):
                            lem = m[1]
                        elif '<form>' in line and (m := re.search(r'<form>([^<]+)', line)) and lem:
                            yield m[1], lem
    elif L in ('sk', 'et', 'hu', 'bg'):
        # MULTEXT-East, lexiques libres 4.0 (CC BY-SA 4.0)
        for x in gzip.open(io.BytesIO(get(CL + f'1041/wfl-{L}.txt.gz')), 'rt', encoding='utf-8'):
            t = x.rstrip('\n').split('\t')
            if len(t) > 1:
                yield t[0], t[0] if t[1] == '=' else t[1]
    elif L == 'lt':
        yield from hunspell_lt()
    elif L == 'lv':
        z = zipfile.ZipFile(io.BytesIO(get('https://repository.clarin.lv/repository/xmlui/bitstream/handle/20.500.12574/160/tezaurs_2026_3_wordforms_tei.xml.zip?sequence=5&isAllowed=y')))
        with z.open(z.namelist()[0]) as f:
            lem = None
            for line in io.TextIOWrapper(f, encoding='utf-8'):
                if m := re.search(r'<orth[^>]*type="lemma"[^>]*>([^<]+)', line):
                    lem = m[1]
                elif lem and (m := re.search(r'<orth[^>]*>([^<]+)', line)):
                    yield m[1], lem


def hunspell_lt():
    """Toutes les formes du correcteur lituanien ispell-lt (A. Agejevas et ses contributeurs, licence BSD)."""
    A = 'https://raw.githubusercontent.com/LibreOffice/dictionaries/master/lt_LT/'
    aff, dic = get(A + 'lt.aff'), get(A + 'lt.dic')
    enc = (re.search(rb'^SET (\S+)', aff, re.M) or [b'', b'iso8859-13'])[1].decode().replace('ISO8859', 'iso8859')
    aff, dic = aff.decode(enc, 'replace'), dic.decode(enc, 'replace')
    long_ = 'FLAG long' in aff
    R = {}
    for m in re.finditer(r'^(SFX|PFX)[ \t]+(\S+)[ \t]+(\S+)[ \t]+([^\s/]+)(?:/\S+)?(?:[ \t]+(\S+))?', aff, re.M):
        if m[3] in 'YN' and m[4].isdigit():
            continue
        R.setdefault(m[2], []).append((m[1], '' if m[3] == '0' else m[3], '' if m[4] == '0' else m[4], m[5] or '.'))
    C = {}
    for x in dic.split('\n')[1:]:
        w, _, f = x.strip().split('\t')[0].split(' ')[0].partition('/')
        if not w:
            continue
        yield w, w
        for k in (re.findall('..', f) if long_ else f):
            for t, cut, add, cond in R.get(k, []):
                c = C.get((t, cond)) or C.setdefault((t, cond), re.compile((cond + '$') if t == 'SFX' else ('^' + cond)))
                if t == 'SFX' and w.endswith(cut) and c.search(w):
                    yield w[:len(w) - len(cut)] + add, w
                elif t == 'PFX' and add in ('ne', 'nebe', 'te', 'tebe', 'be') and w.startswith(cut) and c.search(w):
                    yield add + w[len(cut):], w


LANGUES2 = {'lv': lv, 'no': no, 'da': filet('da'), 'et': filet('et'), 'sl': filet('sl')}
SYNONYMES2 = {'da': syn_filet('da'), 'et': syn_filet('et'), 'sl': syn_sl}
FORMES2 = ('hr', 'da', 'no', 'sl', 'lv', 'sk', 'et', 'hu', 'bg', 'lt')
