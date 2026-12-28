"""Définitions d'une langue dans sa propre langue, pour les Wiktionnaires que kaikki.org n'extrait pas (sv uk ca ro ar he fa) : lecture directe
de la sauvegarde (CC BY-SA 4.0). Même forme de sortie que tri_langues.py : <sortie>/<L>-<L>.jsonl.gz, un article par nature.
  python tools/wikt_natif.py <L> <dump.xml.bz2> <sortie>"""
import bz2, collections, gzip, html, json, os, re, sys

L, dump, out = sys.argv[1:4]
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
# Titre de section -> langue
LANGS = {
    'sv': {'svenska': 'sv', 'engelska': 'en', 'franska': 'fr', 'spanska': 'es', 'italienska': 'it', 'tyska': 'de', 'portugisiska': 'pt'},
    'uk': {k: k for k in ['uk', *BASE]}, 'ca': {k: k for k in ['ca', *BASE]},
    'ro': {'ron': 'ro', 'eng': 'en', 'fra': 'fr', 'spa': 'es', 'ita': 'it', 'deu': 'de', 'por': 'pt'},
    'ar': {'عربية': 'ar', 'العربية': 'ar', 'إنجليزية': 'en', 'إنكليزية': 'en', 'فرنسية': 'fr', 'إسبانية': 'es', 'إيطالية': 'it', 'ألمانية': 'de', 'برتغالية': 'pt'},
    'fa': {'فارسی': 'fa', 'انگلیسی': 'en', 'فرانسوی': 'fr', 'اسپانیایی': 'es', 'ایتالیایی': 'it', 'آلمانی': 'de', 'پرتغالی': 'pt'},
    'he': {}, 'hi': {},
}[L]
LANG_RE = {
    'sv': r'^==\s*([^=]+?)\s*==$', 'uk': r'^\{\{=(\w+)=(?:\||\}\})', 'ca': r'^==\s*\{\{-(\S+?)-\}\}', 'ro': r'^=+\s*\{\{limba\|(\w+)', 'fa': r'^==\s*([^=]+?)\s*==$',
    'ar': r'^=+\s*(?:\{\{اللغة\|([^}|]+)|(?:اللغة\s*)?(?:\[\[)?(?:عربية\|)?((?:ال)?عربية|إنجليزية|إنكليزية|فرنسية)(?:\]\])?\s*=)', 'he': r'(?!)', 'hi': r'(?!)',
}[L]
# Titre ou modèle de nature -> nature
POS = {
    'sv': {'substantiv': 'noun', 'verb': 'verb', 'adjektiv': 'adj', 'adverb': 'adv', 'pronomen': 'pron', 'preposition': 'prep', 'konjunktion': 'conj', 'interjektion': 'intj',
           'räkneord': 'num', 'fras': 'phrase', 'ordspråk': 'phrase', 'verbpartikel': 'adv', 'artikel': 'article', 'egennamn': 'name'},
    'ca': {'nom': 'noun', 'verb': 'verb', 'adjectiu': 'adj', 'adverbi': 'adv', 'pronom': 'pron', 'preposició': 'prep', 'conjunció': 'conj', 'interjecció': 'intj', 'numeral': 'num',
           'frase feta': 'phrase', 'proverbi': 'phrase', 'article': 'article', 'nom propi': 'name'},
    'ro': {'substantiv': 'noun', 'verb': 'verb', 'adjectiv': 'adj', 'adverb': 'adv', 'pronume': 'pron', 'prepoziție': 'prep', 'conjuncție': 'conj', 'interjecție': 'intj',
           'numeral': 'num', 'expr': 'phrase', 'loc': 'phrase', 'cuvânt compus': 'noun', 'nume propriu': 'name', 'participiu': 'adj', 'articol': 'article'},
    'uk': {'імен': 'noun', 'дієсл': 'verb', 'прикм': 'adj', 'присл': 'adv', 'adv': 'adv', 'займ': 'pron', 'мест': 'pron', 'prep': 'prep', 'прийм': 'prep', 'conj': 'conj', 'спол': 'conj',
           'interj': 'intj', 'вигук': 'intj', 'числ': 'num', 'phrase': 'phrase', 'дієприкм': 'adj', 'дієприсл': 'verb', 'part': 'adv', 'частка': 'adv'},
    'ar': {'اسم': 'noun', 'فعل': 'verb', 'صفة': 'adj', 'حال': 'adv', 'ظرف': 'adv', 'مصدر': 'noun', 'حرف جر': 'prep', 'ضمير': 'pron', 'أداة': 'conj', 'حرف عطف': 'conj', 'اسم علم': 'name'},
    'he': {'שם־עצם': 'noun', 'שם עצם': 'noun', 'שם-עצם': 'noun', 'שם־תואר': 'adj', 'שם תואר': 'adj', 'שם-תואר': 'adj', 'תואר': 'adj', 'תואר־הפועל': 'adv', 'תואר הפועל': 'adv',
           'פועל': 'verb', 'מילת־יחס': 'prep', 'מילת יחס': 'prep', 'מילת־חיבור': 'conj', 'מילת חיבור': 'conj', 'מילת־קריאה': 'intj', 'מילת קריאה': 'intj', 'כינוי': 'pron',
           'צרף': 'phrase', 'צירוף': 'phrase', 'ביטוי': 'phrase', 'שם־מספר': 'num', 'שם מספר': 'num', 'שם־פרטי': 'name', 'שם פרטי': 'name'},
    'fa': {'اسم': 'noun', 'اسم مرکب': 'noun', 'اسم مصدر': 'noun', 'فعل': 'verb', 'مصدر لازم': 'verb', 'مصدر متعدی': 'verb', 'مصدر': 'verb', 'صفت': 'adj', 'صفت مرکب': 'adj',
           'صفت فاعلی': 'adj', 'صفت مفعولی': 'adj', 'قید': 'adv', 'حرف اضافه': 'prep', 'حرف ربط': 'conj', 'ضمیر': 'pron', 'صوت': 'intj', 'عدد': 'num', 'اسم خاص': 'name', 'نام\u200cجا': 'name'},
    'hi': {'संज्ञा': 'noun', 'नामवाचक संज्ञा': 'noun', 'जातिवाचक संज्ञा': 'noun', 'भाववाचक संज्ञा': 'noun', 'व्यक्तिवाचक संज्ञा': 'name', 'क्रिया': 'verb', 'सकर्मक क्रिया': 'verb', 'अकर्मक क्रिया': 'verb',
           'विशेषण': 'adj', 'क्रिया विशेषण': 'adv', 'क्रियाविशेषण': 'adv', 'सर्वनाम': 'pron', 'अव्यय': 'adv', 'संबंधबोधक': 'prep', 'समुच्चयबोधक': 'conj', 'विस्मयादिबोधक': 'intj', 'मुहावरा': 'phrase', 'मुहावरे': 'phrase'},
}[L]
# Modèles de forme fléchie : (nom, rang du mot de base)
FORMS = {'sv': r'böjning|avledning', 'ca': r'forma-?\w*|ca-\w+-forma|\w+-forma|forma-conj|f\.s\.|plural', 'uk': r'форма.*', 'ro': r'flex.*|forma.*', 'ar': r'صيغة فعل', 'he': r'(?!)', 'fa': r'شکل.*', 'hi': r'(?!)'}[L]
# Modèles qui précisent l'usage : leur texte entre parenthèses
LABELS = {'sv': r'tagg', 'ca': r'marca(?:-nocat)?|q', 'uk': r'.*\.', 'ro': r'registru|reg|q', 'ar': r'علمي|مجاز', 'he': r'רובד|משלב|הקשר', 'fa': r'برچسب|بر', 'hi': r'लेबल|संदर्भ'}[L]
KEEP_ARG = re.compile(r'^(?:l|m|w|W|lnk|link|länk|enlace|e|a|terme|ll|cuv|t|nobr|unicode|ل|и|позначка|прийнятне|יוניקוד)$')
stat, forms = collections.Counter(), 0


def template(m):
    global forms
    a = [x.strip() for x in m[1].split('|')]
    name = a[0]
    pos_args = [x for x in a[1:] if x and not re.match(r'^[\w\s-]+=', x)]
    if re.fullmatch(FORMS, name):
        return '\x01' + (pos_args[-1] if pos_args else '') + '\x02'
    if re.fullmatch(LABELS, name):
        t = [x for x in pos_args if x not in (L, *BASE)]
        t += [x.split('=', 1)[1].strip() for x in a[1:] if re.match(r'^(?:kat|kontext|text)=', x)] if L == 'sv' else []
        if L == 'uk':
            return f'({name}) ' if len(name) < 14 else ''
        return f"({', '.join(dict.fromkeys(t[:3]))}) " if t else ''
    if KEEP_ARG.match(name) and pos_args:
        return pos_args[-1]
    stat[name] += 1
    return ''


def clean(t):
    t = re.sub(r'<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>|<(?:gallery|math).*?</(?:gallery|math)>', '', t, flags=re.S)
    t = re.sub(r"'''?'?'?", '', t)
    for _ in range(6):
        n = re.sub(r'\{\{([^{}]*)\}\}', template, t)
        if n == t: break
        t = n
    t = re.sub(r'\[\[(?:[^\]|:]*:)?(?:File|Image|Fitxer|Fil|Файл|Fișier|ملف|קובץ|תמונה|پرونده|تصویر)[^\]]*\]\]', '', t, flags=re.I)
    t = re.sub(r'\[\[:?[^\]|]*\|([^\]]*)\]\]', r'\1', t); t = re.sub(r'\[\[:?([^\]]*)\]\]', r'\1', t)
    t = re.sub(r'\[https?://\S+\s*([^\]]*)\]', r'\1', t); t = re.sub(r'<[^>]+>|\{\{.*$|^.*\}\}', '', t); t = html.unescape(t)
    t = re.sub(r'\s+', ' ', t).strip(' ;')
    t = re.sub(r'\(\s*\)', '', t); return re.sub(r'\s+([,.;:،؛])', r'\1', t).strip()


STRIP = re.compile('[\u064b-\u065f\u0670\u0591-\u05bd\u05bf\u05c1-\u05c7]')


def nyms(t):
    """Mots d'une ligne de synonymes : les liens, à défaut les mots entre virgules."""
    t = re.sub(r'\([^()]*\)|<[^>]+>|\'\'+', '', t)
    l = re.findall(r'\[\[:?(?:[^\]|]*\|)?([^\]|]+)\]\]', t) or re.split(r'[,;،]', re.sub(r'[{}\[\]*#:]', '', t))
    return [x.strip() for x in l if 1 < len(x.strip()) < 40 and ':' not in x and '|' not in x][:10]


SYN_HEAD = {'ca': ('{{-sin-}}', '{{-ant-}}'), 'ro': ('{{-sin-}}', '{{-ant-}}'), 'he': ('===מילים נרדפות===', '===ניגודים===')}.get(L)


def head(line):
    h = re.sub(r'^=+|=+$', '', line.strip()).strip()
    h = re.sub(r'\[\[(?:file|تصویر|پرونده)[^\]]*\]\]|(?:تصویر|file):\S+\|\w+\]\]', '', h, flags=re.I)
    return re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', h).strip().lower()


def pos_of(line):
    s = line.strip()
    if L in ('sv', 'ca', 'fa', 'ar') and s.startswith('='):
        h = head(s)
        return POS.get(h) if h in POS else ('?' if L == 'ar' and h in ('المعاني', 'المعنى', 'معاني') else None)
    if L == 'ro':
        m = re.match(r'^\{\{-([^|}]+?)-', s)
        return (POS.get(m[1].strip()) if m else None)
    if L == 'uk':
        m = re.match(r'^\{\{\s*([^\s|}]+)', s)
        return POS.get(m[1].lower()) if m else None
    if L == 'he':
        m = re.match(r'^\|\s*חלק[ _]דיבר\s*=\s*([^|\n}]+)', s)
        if m: return POS.get(re.sub(r'\[\[|\]\]', '', m[1]).strip(), 'noun')
        if 'ניתוח דקדוקי לפועל' in s: return 'verb'
    return None


HI_TPL = {'noun': 'noun', 'संज्ञा': 'noun', 'adj': 'adj', 'विशेषण': 'adj', 'verb': 'verb', 'क्रिया': 'verb', 'adv': 'adv', 'pronoun': 'pron', 'proper noun': 'name'}


def hindi(title, text):
    """Wiktionnaire hindi : seulement ce que ses contributeurs ont écrit (« परिभाषा », « # … », la phrase sous le titre). Les articles recopiés du
    Hindi Shabdasagara (édition revue de 1965-1975, droits incertains) sont laissés de côté."""
    if not re.search('[\u0900-\u097f]', title): return []
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    if re.search(r'^=+\s*(?:\{\{)?(?:मराठी|संस्कृत|नेपाली|भोजपुरी|मैथिली|कोंकणी|डोगरी|बोडो)', text, re.M) and not re.search(r'हिन्दी|हिंदी|-hi-', text): return []
    groups, pos, on, sect, first = [], None, True, '', False

    def new(g):
        g = clean(g).strip(' :।-–—*').strip()
        if len(g) < 6 or len(g) > 400 or not re.search('[\u0900-\u097f]', g) or re.search('[।॰]\\s*(?:उ॰|दे॰)|॰', g) or g == title: return
        if not groups or groups[-1][1] != pos: groups.append(('hi', pos or 'noun', [], ([], [])))
        if all(x['glosses'][0] != g for x in groups[-1][2]): groups[-1][2].append({'glosses': [g]})
    for s in text.split('\n'):
        s = s.strip()
        if re.search('शब्दसागर|प्रकाशितकोश', s): on = False; continue
        m = re.match(r'^(=+)\s*(.*?)\s*=+$', s) or re.match(r'^(\{\{)-(.*?)-\}\}$', s)
        if m:
            h = re.sub(r"[{}\[\]']|-hi-", '', m[2]).strip()
            if h in POS or h.lower() in HI_TPL: pos, sect, on, first = POS.get(h) or HI_TPL[h.lower()], 'def', True, True
            elif h in ('अर्थ', 'परिभाषा'): sect, on, first = 'def', True, True
            elif h.startswith('पर्याय') or h.startswith('समानार्थ'): sect, on = 'syn', True
            elif h.startswith('विलोम') or h.startswith('विपरीत'): sect, on = 'ant', True
            elif re.search('हिन्दी|हिंदी', h): sect, on = '', True
            elif re.search('भाषा$|उर्दू|मराठी|नेपाली|संस्कृत|गुजराती|बंगाली|पंजाबी', h): sect, on = 'autre', False
            else: sect = 'autre'
            continue
        if not on: continue
        y = re.match(r"^[#*:]*\s*'''\s*(परिभाषा|उदाहरण|अर्थ|पर्यायवाची|विलोम)\s*:?\s*'''\s*[:-]?\s*(.+)$", s)
        if y:
            if y[1] in ('परिभाषा', 'अर्थ'): new(y[2])
            elif y[1] == 'उदाहरण' and groups and groups[-1][2]:
                x = clean(y[2])
                if 5 < len(x) < 300: groups[-1][2][-1].setdefault('examples', []).append({'text': x})
            elif groups: groups[-1][3][int(y[1] == 'विलोम')].extend(nyms(y[2]))
            first = False; continue
        if sect in ('syn', 'ant') and groups and s: groups[-1][3][int(sect == 'ant')].extend(w for w in nyms(s) if w != title); continue
        if sect == 'def' and re.match(r'^#(?![#:*])', s): new(re.sub(r'^#+', '', s)); first = False
        elif sect == 'def' and first and re.match('[\u0900-\u097f]', s) and len(s.split()) > 2: new(s); first = False
    return [g for g in groups if g[2]]


def article(title, text):
    global forms
    if L == 'hi': return hindi(title, text)
    lang, pos, word = ('he' if L == 'he' and re.search('[א-ת]', title) else None), None, title
    groups, cur, want, list_ = [], None, None, -1  # list_ : sous-section ukrainienne (-1 : les définitions)

    def add(kind, words):
        g = next((x for x in reversed(groups) if x[0] == lang and not x[2][0].get('form_of')), None) if groups else None
        if g:
            l = g[3][kind]
            l.extend(w for w in words if w not in l and w != title)
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    if L == 'ar' and not re.search(LANG_RE, text, re.M) and re.search('[\u0621-\u064a]', title): lang = 'ar'
    for line in text.split('\n'):
        s = line.rstrip()
        m = re.match(LANG_RE, s.strip())
        if m:
            k = next(x for x in m.groups() if x).strip().lower() if m.groups() else ''
            lang, pos, cur, list_ = LANGS.get(k), None, None, -1
            if L == 'ar' or not s.strip().startswith('==='): continue
        if L == 'he' and re.match(r'^==[^=].*==$', s): pos, cur = None, None; continue
        if SYN_HEAD:
            x = s.strip().replace(' ', '') if L != 'he' else s.strip()
            if x in SYN_HEAD: want = SYN_HEAD.index(x); continue
            if s.startswith('=') or s.startswith('{{-'): want = None
            if want is not None:
                add(want, nyms(s)); continue
        if L == 'sv' and (y := re.match(r'^[#:*]*\{\{(synonymer|antonymer)\|(.*)\}\}', s)):
            add(int(y[1] == 'antonymer'), nyms(y[2])); continue
        p = pos_of(s)
        if p:
            pos, cur = p, None; continue
        if s.startswith('=') or (L in ('ca', 'ro') and re.match(r'^\{\{-', s)):
            # Une autre section : synonymes, traductions, étymologie…
            if L not in ('uk', 'he'): pos = None
            cur = None; sect = head(s)
            if L == 'uk' and s.startswith('===='): list_ = 0 if 'синонім' in sect else 1 if 'антонім' in sect else -1 if 'значення' in sect else 2
            continue
        if not lang or not s.startswith('#'): 
            if L == 'ar' and pos == '?':
                w = STRIP.sub('', clean(s)); pos = next((v for k, v in POS.items() if re.search(rf'(?:^|\s){k}(?:\s|،|\.|:|$)', w)), '?')
            continue
        if L == 'uk' and list_ >= 0:
            if list_ < 2: add(list_, nyms(s))
            continue
        m = re.match(r'^(#+)([:*]*)\s*(.*)$', s)
        if m[2]:
            if cur and len(cur['s']) and L != 'he':
                x = clean(m[3])
                if 3 < len(x) < 300 and len(cur['s'][-1].setdefault('examples', [])) < 3: cur['s'][-1]['examples'].append({'text': x})
            continue
        g = clean(m[3]).lstrip(':،؛-–. ')
        # Arabe : la ligne de conjugaison mise devant les sens
        if L == 'ar' and re.search(r'فهو\s+م|والمفعول', STRIP.sub('', g)): continue
        if '\x01' in g:
            b = re.search('\x01(.*?)\x02', g); forms += 1
            base = clean(b[1]) if b else ''
            if base and cur is None and lang == L and base != title: groups.append((lang, pos or 'noun', [{'glosses': [base], 'form_of': [{'word': base}]}], ([], [])))
            continue
        if L == 'ro' and (y := re.match(r'^form[aeă] .{4,90}? (?:pentru|a (?:verbului|lui)|al) ([^\s.]+)\.?$', g)):
            forms += 1
            if cur is None and lang == L: groups.append((lang, pos or 'noun', [{'glosses': [y[1]], 'form_of': [{'word': y[1]}]}], ([], [])))
            continue
        if g.startswith('REDIRECT') or re.fullmatch(r'\([^()]*\)\.?', g): continue
        if len(g) < 3 or len(g) > 700 or not re.search(r'\w', g) or g.lower() == title.lower(): continue
        if cur is None or cur['p'] != (lang, pos):
            cur = {'p': (lang, pos), 's': []}; groups.append((lang, pos or 'noun', cur['s'], ([], [])))
        cur['s'].append({'glosses': [g]})
        if L == 'uk':
            for k, name in enumerate(('синоніми', 'антоніми')):
                y = re.search(rf'семантика[^{{}}]*?{name}=([^|{{}}]*(?:\[\[[^\]]*\]\][^|{{}}]*)*)', m[3])
                if y and y[1].strip(' —-'): add(k, nyms(y[1]))
    return [(l, 'noun' if p == '?' else p, s, y) for l, p, s, y in groups if s]


os.makedirs(out, exist_ok=True)
n = collections.Counter(); samples = []; words = set()
with gzip.open(f'{out}/{L}-{L}.jsonl.gz', 'wt', encoding='utf-8', compresslevel=5) as fh:
    page, title, ns, on = [], '', '0', False
    for line in bz2.open(dump, 'rt', encoding='utf-8'):
        if '<title>' in line: title = html.unescape(re.search('<title>(.*?)</title>', line)[1])
        elif '<ns>' in line: ns = re.search('<ns>(.*?)</ns>', line)[1]
        if '<text' in line: page, on = [], True
        if on: page.append(line)
        if '</text>' in line:
            on = False
            if ns != '0': continue
            x = html.unescape(re.sub(r'\s*<text[^>]*>|</text>', '', ''.join(page)))
            if re.match(r'\s*#\s*(?:REDIRECT|पुनर्प्रेषित|अनुप्रेषित|הפניה|تحويل|تغییر|REDIRECȚIONEAZA|OMDIRIGERING|ПЕРЕНАПРАВЛЕННЯ)', x, re.I): continue
            for l, p, s, y in article(title, x):
                w = STRIP.sub('', title) if L in ('ar', 'he', 'fa') else title
                fh.write(json.dumps({'word': w, 'lang_code': l, 'pos': p, 'senses': s, **{k: [{'word': z} for z in v] for k, v in zip(('synonyms', 'antonyms'), y) if v}}, ensure_ascii=False) + '\n')
                real = [y for y in s if not y.get('form_of')]
                n[l, 'syn'] += bool(y[0]); n[l, 'articles'] += 1; n[l, 'sens'] += len(real)
                if l == L and real: words.add(w)
                if l == L and real and hash(w) % 97 == 0 and len(samples) < 45: samples.append((w, p, [y['glosses'][0][:140] for y in real[:3]]))
print('NATIF', L, 'mots définis', len(words), 'formes', forms, dict(n), flush=True)
print('MODELES ignorés', stat.most_common(45))
for x in samples: print('EX', x)
