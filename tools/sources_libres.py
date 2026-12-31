"""Dictionnaires libres hors Wiktionnaire, une fonction par langue. Chacune donne des articles : (mot, nature, langue des définitions, [définitions],
prononciation, {langue: [traductions]}).

  fa  Steingass, A Comprehensive Persian-English Dictionary, 1892 (domaine public ; texte du projet Alpheios)
  ar  Salmoné, An Advanced Learner's Arabic-English Dictionary, 1889 (domaine public ; texte du projet Perseus)
      Lane, An Arabic-English Lexicon, 1863-1893 (domaine public ; texte du projet Perseus)
  pt  Cândido de Figueiredo, Novo Dicionário da Língua Portuguesa, 1913 (domaine public ; texte de Dicionário Aberto)
  th  VOLUBILIS Mundo, Belisan (CC BY-SA 4.0)
  ko  우리말샘, 국립국어원 (CC BY-SA 2.0 KR)
  ja  JMdict, Electronic Dictionary Research and Development Group (CC BY-SA 4.0)
  zh  CC-CEDICT (CC BY-SA 4.0), HanDeDict (CC BY-SA 2.0 DE)
  sv  Folkets lexikon (CC BY-SA 2.5), SALDO (CC BY 4.0)
  ru  OpenRussian (CC BY-SA 4.0)
  toutes  lexèmes de Wikidata (CC0)"""
import gzip, html, io, os, re, subprocess, urllib.request, zipfile
import xml.etree.ElementTree as ET

UA = {'User-Agent': 'Wget/1.21'}


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


def gh(repo):
    return zipfile.ZipFile(io.BytesIO(get(f'https://codeload.github.com/{repo}/zip/refs/heads/master')))


sq = lambda s: re.sub(r'\s+', ' ', html.unescape(s or '')).strip()  # noqa: E731
cap = lambda s: s[:1].upper() + s[1:]  # noqa: E731


def fa():
    z = gh('alpheios-project/stg')
    x = z.read(next(n for n in z.namelist() if n.endswith('ustg.xml'))).decode()
    for m in re.finditer(r'<entry key="([^"]+)".*?</entry>', x, re.S):
        s = sq(re.sub(r'<[^>]+>', ' ', (re.search(r'<sense>(.*?)</sense>', m[0], re.S) or ['', ''])[1]))
        p = re.search(r'<pron[^>]*>([^<]+)', m[0])
        s = re.sub(r'^\(v\.n\.[^)]*\),? ?', '', s)
        if s:
            pos = 'v' if m[1].endswith(('دن', 'تن')) and len(m[1]) > 3 else 'n'
            yield m[1], pos, 'en', [cap(s[:700])], p and p[1].strip(), {}


def ar():
    z = gh('alpheios-project/sal')
    x = z.read(next(n for n in z.namelist() if n.endswith('usalmone.xml'))).decode()
    for m in re.finditer(r'<entryFree id="[^"]*" key="([^"]+)".*?</entryFree>', x, re.S):
        out = []
        for s in re.findall(r'<sense[^>]*>(.*?)</sense>', m[0], re.S):
            if '<xr>' in s:
                continue
            t = re.sub(r'<gramGrp>.*?</gramGrp>', ' ', s, flags=re.S)
            t = sq(re.sub(r'<[^>]+>', ' ', t))
            t = re.sub(r'\[\s*\]\s*,?', '', t)
            t = re.sub(r'\[\s*(\w+\.?)\s*\]\s*,?', r'(\1)', t)
            t = re.sub(r'\s+([.,;:)])', r'\1', t.replace('( ', '(')).strip(' ,;')
            if len(t) > 2:
                out.append(cap(t))
        if out:
            verb = re.search(r'<itype type="(?:vowel|conj)">', m[0].split('<sense')[0])
            yield m[1], 'v' if verb else 'n', 'en', out[:10], None, {}


def lane():
    z = gh('alpheios-project/lan')
    for n in z.namelist():
        if not re.search(r'lexica/ara/lan/u[^/]*\.xml$', n):
            continue
        for m in re.finditer(r'<entryFree id="[^"]*" key="([^"]+)" type="main">(.*?)</entryFree>', z.read(n).decode(), re.S):
            t = re.split(r'<milestone unit="sense"', m[2])[0]
            form = re.search(r'<form>.*?</form>', t, re.S)
            verb = bool(re.search(r'<itype>\s*(?:\d|Q)', form[0])) if form else False
            t = sq(re.sub(r'<[^>]+>', ' ', t.replace(form[0], ' ') if form else t))
            # Les sigles de ses sources (« (S, K, TA) »), les renvois et les tirets
            t = re.sub(r"\((?:[A-Z][A-Za-z'’&]{0,8}[.*]? ?[,;:]? ?(?:and )?)+\*? ?\)", '', t)
            t = re.sub(r'\s+([.,;:)\]])', r'\1', re.sub(r'[―↓]|-[a-z]\d-', '', t))
            t = re.sub(r'([.,;:])(?:\s*[.,;:])+', r'\1', t)
            t = re.sub(r'\s+', ' ', t).strip(' ,;:-')
            if len(re.findall(r'[A-Za-z]{2,}', t)) < 2 or re.match(r'(?:See|see) ', t):
                continue
            if len(t) > 320:
                t = t[:320].rsplit(' ', 1)[0] + '…'
            yield m[1], 'v' if verb else 'n', 'en', [cap(t) + ' [Lane, 1863]'], None, {}


def ar_tous():
    yield from ar()
    yield from lane()


PTPOS = [(r'^(?:v\.)', 'v'), (r'^(?:adj|Adj)', 'a'), (r'^(?:adv|loc\. adv)', 'r'), (r'^(?:prep)', 's'), (r'^(?:conj)', 'c'), (r'^(?:interj)', 'i'), (r'^(?:pron)', 'o')]


def pt():
    z = gh('ambs/Dicionario-Aberto')
    z = zipfile.ZipFile(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith('xmls.zip')))))
    for n in z.namelist():
        if not n.endswith('.xml') or 'Geo' in n:
            continue
        for m in re.finditer(r'<entry id=.*?</entry>', z.read(n).decode(), re.S):
            w = sq((re.search(r'<orth>(.*?)</orth>', m[0], re.S) or ['', ''])[1]).strip(' ,-')
            by = {}
            pos = 'n'
            for s in re.findall(r'<sense[^>]*>(.*?)</sense>', m[0], re.S):
                g = sq((re.search(r'<gramGrp>(.*?)</gramGrp>', s, re.S) or ['', ''])[1])
                if g:
                    pos = next((c for r, c in PTPOS if re.match(r, g)), 'n')
                u = sq((re.search(r'<usg[^>]*>(.*?)</usg>', s, re.S) or ['', ''])[1])
                for t in re.sub(r'<[^>]+>', ' ', (re.search(r'<def>(.*?)</def>', s, re.S) or ['', ''])[1]).split('\n'):
                    t = sq(t).replace('_', '')
                    if t:
                        by.setdefault(pos, []).append(f'({u}) {t}' if u else t)
            if w and not re.search(r'[<>=]', w):
                w = w[0].lower() + w[1:]
                for p, l in by.items():
                    yield w, p, 'pt', [f'{x[:500]} [Figueiredo, 1913]' for x in l[:8]], None, {}


def th():
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(get('https://master.dl.sourceforge.net/project/belisan/VOLUBILIS%20Mundo.xlsx?viasf=1')), read_only=True).worksheets[0]
    col = {}
    P = {'n': 'n', 'v': 'v', 'adj': 'a', 'adv': 'r', 'prep': 's', 'conj': 'c', 'pron': 'o', 'num': 'u', 'interj': 'i', 'classif': 'n', 'org': 'p', 'pr': 'p'}
    for i, r in enumerate(ws.iter_rows(values_only=True)):
        if i == 1:
            col = {str(x).split('\n')[0].split(' ')[0].strip(): k for k, x in enumerate(r) if x}
            print('VOLUBILIS colonnes', col, flush=True)
        if i < 2 or not r[col['THA']]:
            continue
        c = lambda k: sq(str(r[col[k]])) if k in col and r[col[k]] else ''  # noqa: E731
        w = c('THA').split(';')[0].strip()
        t = c('TYPE').lower()
        p = 'p' if 'n. prop' in t or 'pr.' in t else P.get(re.split(r'[. ]', t)[0], 'x')
        tr = {l: [cap(x.strip()) for x in c(k).split(';') if x.strip()][:6] for l, k in (('en', 'ENG'), ('fr', 'FRA'), ('es', 'SPA'), ('it', 'ITA'), ('pt', 'POR'), ('de', 'DEU'), ('de', 'GER')) if c(k)}
        if w and tr:
            yield w, p, None, [], c('THAIROM') or None, tr


KOPOS = {'명사': 'n', '동사': 'v', '형용사': 'a', '부사': 'r', '대명사': 'o', '수사': 'u', '관형사': 'd', '감탄사': 'i', '의존 명사': 'n', '조사': 's'}
KOK = ('어휘|구성 단위|고유어 여부|원어·어종|원어|발음|품사|뜻풀이|문형|문법|전문 분야|대역어|범주|용례|관련 어휘|활용|방언 지역|어원|규범 정보|검색용 이형태|생물 분류군 정보|역사 정보|속담|관용구|수어 정보|다중 매체 정보')


def ko():
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, hf_hub_download
    d = 'hac541309/woori_spring_dict'
    for f in HfApi().list_repo_files(d, repo_type='dataset'):
        if not f.endswith('.parquet'):
            continue
        for b in pq.ParquetFile(hf_hub_download(d, f, repo_type='dataset')).iter_batches(20000, columns=['text']):
            for x in b.to_pylist():
                e = {}
                parts = re.split(rf'(?:^|, |\n)({KOK}): ', x['text'])
                for k, v in zip(parts[1::2], parts[2::2]):
                    e.setdefault(k, v.strip())
                w = re.sub(r'\(\d+\)', '', e.get('어휘', '')).replace('^', ' ').strip()
                g = sq(e.get('뜻풀이', ''))
                # Vieux coréen et signes à usage privé : illisibles sans polices spéciales
                if not w or not g or re.search(r'[\ue000-\uf8ff\u1100-\u11ff\ua960-\ua97f\ud7b0-\ud7ff\u119e]', w) or w[0] == '-' or w[-1] == '-':
                    continue
                w = w.replace('-', '')
                lab = '·'.join(x for x in (sq(e.get('전문 분야', '')).strip('『』'), sq(e.get('범주', '')), sq(e.get('방언 지역', ''))[:20]) if x)
                p = KOPOS.get(e.get('품사', '').strip('「」'), 'n' if e.get('구성 단위') in ('단어', '구') else 'x')
                en = re.search(r'「영어」 ?([^,「/;]+)', e.get('대역어', ''))
                yield w, p, 'ko', [(f'({lab}) ' if lab else '') + g[:500]], None, {'en': [cap(en[1].strip())]} if en else {}


def ja():
    x = gzip.decompress(get('http://ftp.edrdg.org/pub/Nihongo/JMdict.gz')).decode()
    x = re.sub(r'<!DOCTYPE.*?\]>', '', x, flags=re.S)
    for m in re.finditer(r'<entry>.*?</entry>', x, re.S):
        k = re.findall(r'<keb>(.*?)</keb>', m[0])
        r = re.findall(r'<reb>(.*?)</reb>', m[0])
        pos, defs = 'n', {}
        for s in re.findall(r'<sense>(.*?)</sense>', m[0], re.S):
            ps = re.findall(r'<pos>&([^;]+);', s)
            if ps:
                a = ps[0]
                pos = 'v' if a[0] == 'v' and a != 'vs' else 'a' if a.startswith('adj') else 'r' if a.startswith('adv') else 'x' if a == 'exp' else {'conj': 'c', 'int': 'i', 'pn': 'o', 'prt': 's', 'num': 'u'}.get(a, 'n')
            g = [sq(y) for y in re.findall(r'<gloss(?: g_type="[^"]*")?>(.*?)</gloss>', s)]
            if g:
                defs.setdefault(pos, []).append(cap('; '.join(g[:6])))
        for w in (k or r)[:4]:
            for p, l in defs.items():
                yield w, p, 'en', l[:8], (r[0] if k and r else None), {}


TONS = {'a': 'āáǎà', 'e': 'ēéěè', 'i': 'īíǐì', 'o': 'ōóǒò', 'u': 'ūúǔù', 'ü': 'ǖǘǚǜ'}


def pinyin(s):
    out = []
    for y in s.split():
        y = y.replace('u:', 'ü').replace('U:', 'Ü')
        m = re.fullmatch(r'([A-Za-züÜ]+)([1-5])', y)
        if not m:
            out.append(y)
            continue
        b, t = m[1], int(m[2])
        if t < 5:
            l = b.lower()
            k = next((l.index(v) for v in ('a', 'e', 'ou') if v in l), None)
            if k is None:
                k = max((l.rfind(v) for v in 'iouü'), default=-1)
            if k >= 0:
                b = b[:k] + TONS[l[k]][t - 1] + b[k + 1:]
        out.append(b)
    return ' '.join(out)


def zh():
    for t, src in (('en', gzip.decompress(get('https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz')).decode()),
                   ('de', get('https://raw.githubusercontent.com/gugray/HanDeDict/master/handedict.u8').decode('utf-8-sig'))):
        for line in src.split('\n'):
            m = re.match(r'^(\S+) (\S+) \[([^\]]*)\] /(.*)/\s*$', line)
            if not m or not re.search(r'[\u3400-\u9fff]', m[1]):
                continue
            gs = [sq(re.sub(r'\[[a-z0-9: ]+\]', '', g)) for g in m[4].split('/')]
            gs = [cap(g) for g in gs if g and not re.match(r'(?:CL:|variant of|old variant|surname )', g)]
            if not gs:
                continue
            p = 'v' if gs[0].lower().startswith('to ') or '(V)' in gs[0] else 'p' if m[3][:1].isupper() else 'a' if '(Adj)' in gs[0] else 'n'
            if t == 'de':
                gs = [re.sub(r'\s*\((?:[A-Z][A-Za-z]{0,3}|[A-Z][a-z]+(?:, ?[A-Z]\w*)*)\)', '', g).strip() or g for g in gs]
            for w in {m[2], m[1]}:
                yield w, p, t, gs[:8], pinyin(m[3]), {}


SVPOS = {'nn': 'n', 'vb': 'v', 'jj': 'a', 'av': 'a', 'ab': 'r', 'pm': 'p', 'pp': 's', 'kn': 'c', 'in': 'i', 'pn': 'o', 'rg': 'u', 'nl': 'u'}


def sv():
    root = ET.fromstring(get('https://folkets-lexikon.csc.kth.se/folkets/folkets_sv_en_public.xml'))
    for w in root.iter('word'):
        if w.get('lang') != 'sv':
            continue
        p = SVPOS.get(w.get('class'), 'x')
        tr = [cap(html.unescape(x.get('value'))) for x in w.findall('translation')]
        de = [cap(html.unescape(x.get('value'))) for x in w.findall('definition')]
        word = html.unescape(w.get('value') or '').replace('|', '')
        if word and (tr or de):
            yield word, p, 'sv', de, None, {'en': tr} if tr else {}
        for c in w.findall('compound') + w.findall('derivation'):
            v = html.unescape(c.get('value') or '').replace('|', '')
            t = [cap(html.unescape(x.get('value'))) for x in c.findall('translation')]
            if v and t:
                yield v, p if c.tag == 'compound' else 'x', None, [], None, {'en': t}
    x = get('https://svn.spraakdata.gu.se/sb-arkiv/pub/lmf/saldo/saldo.xml').decode()
    for m in re.finditer(r'<LexicalEntry>.*?</LexicalEntry>', x, re.S):
        w, p = re.search(r'"writtenForm" val="([^"]+)"', m[0]), re.search(r'"partOfSpeech" val="([^"]+)"', m[0])
        r = [html.unescape(y).split('..')[0].replace('_', ' ') for y in re.findall(r'<SenseRelation targets="([^"]+)"', m[0])]
        r = [y for y in dict.fromkeys(r) if y and y != 'PRIM']
        if w and r:
            # SALDO ne définit pas : il relie chaque mot à ceux dont il dépend (gardé seulement pour un mot que personne ne définit)
            yield html.unescape(w[1]), SVPOS.get((p or ['', ''])[1][:2], 'x'), 'sv?', ['Jfr ' + ', '.join(r[:3])], None, {}


def ru():
    import csv
    z = gh('Badestrand/russian-dictionary')
    for f, p in (('nouns', 'n'), ('verbs', 'v'), ('adjectives', 'a'), ('others', 'x')):
        for r in csv.DictReader(io.StringIO(z.read(next(n for n in z.namelist() if n.endswith(f'/{f}.csv'))).decode()), delimiter='\t', quoting=csv.QUOTE_NONE):
            tr = {l: [cap(x.strip()) for x in re.split(r'[;,/]', r.get(k) or '') if x.strip()][:6] for l, k in (('en', 'translations_en'), ('de', 'translations_de'))}
            tr = {k: v for k, v in tr.items() if v}
            if r.get('bare') and tr:
                yield r['bare'], p, None, [], None, tr


PAR_SYN = {}
PAR_LANGUE = {'fa': fa, 'ar': ar_tous, 'pt': pt, 'th': th, 'ko': ko, 'ja': ja, 'zh': zh, 'sv': sv, 'ru': ru}
Q = dict(Q1860='en', Q150='fr', Q1321='es', Q652='it', Q188='de', Q5146='pt', Q7411='nl', Q9027='sv', Q7737='ru', Q8798='uk', Q7026='ca', Q9129='el', Q809='pl', Q7913='ro',
         Q9056='cs', Q13955='ar', Q9288='he', Q9168='fa', Q7850='zh', Q5287='ja', Q9176='ko', Q9217='th', Q256='tr', Q1568='hi', Q1412='fi', Q6654='hr', Q7918='bg', Q9067='hu', Q9035='da', Q9240='id', Q9307='gl', Q9043='no', Q25167='no', Q9199='vi', Q9058='sk', Q9063='sl',
         Q9072='et', Q9078='lv', Q9083='lt')
WDPOS = {'Q1084': 'n', 'Q24905': 'v', 'Q34698': 'a', 'Q380057': 'r', 'Q147276': 'p', 'Q36224': 'o', 'Q4833830': 's', 'Q36484': 'c', 'Q83034': 'i', 'Q63116': 'u'}


# « Patronyme », « prénom féminin » : des dizaines de milliers de noms de personnes, sans intérêt dans un dictionnaire
NOM_WD = re.compile(r'Επώνυμο|όνομα|\b(?:family|given|sur)[ -]?name\b|nom de famille|prénom|Familienname|Vorname|apellido|cognome|sobrenome', re.I)


def wikidata(out):
    """Les lexèmes de Wikidata, triés par langue : <out>/wd-L.jsonl.gz ([mot, nature, {langue: [définitions]}])."""
    import orjson
    os.makedirs(out, exist_ok=True)
    f = {l: gzip.open(f'{out}/wd-{l}.jsonl.gz', 'wb', 5) for l in set(Q.values())}
    p = subprocess.Popen('curl -sSfL --retry 5 https://dumps.wikimedia.org/wikidatawiki/entities/latest-lexemes.json.gz | gzip -dc', shell=True, stdout=subprocess.PIPE)
    n = dict.fromkeys(f, 0)
    ff = {l: gzip.open(f'{out}/wf-{l}.tsv.gz', 'wt', 5, encoding='utf-8') for l in 'fi hr bg hu da id gl no vi sk sl et lv lt'.split()}
    for x in p.stdout:
        x = x.strip().rstrip(b',')
        if len(x) < 5:
            continue
        e = orjson.loads(x)
        l = Q.get(e.get('language'))
        if not l:
            continue
        if l in ff:
            w = next(iter(e['lemmas'].values()))['value']
            for x in e.get('forms') or []:
                for r in x['representations'].values():
                    if r['value'] != w and '\t' not in r['value']:
                        ff[l].write(r['value'] + '\t' + w + '\n')
        g = {}
        for s in e.get('senses') or []:
            for k, v in (s.get('glosses') or {}).items():
                if k in f and v.get('value') and not NOM_WD.search(v['value']):
                    g.setdefault(k, []).append(cap(sq(v['value'])))
        if g:
            for w in {v['value'] for v in e['lemmas'].values()}:
                f[l].write(orjson.dumps([w, WDPOS.get(e.get('lexicalCategory'), 'x'), g]) + b'\n')
                n[l] += 1
    for x in [*f.values(), *ff.values()]:
        x.close()
    print('WIKIDATA', n, flush=True)
    assert sum(n.values()) > 100000, 'dump incomplet'


from sources_libres2 import LANGUES2, SYNONYMES2  # noqa: E402
PAR_LANGUE.update(LANGUES2)
PAR_SYN.update(SYNONYMES2)

if __name__ == '__main__':
    import sys
    wikidata(sys.argv[1])
