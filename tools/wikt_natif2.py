"""Wiktionnaires des langues ajoutées en 0.9.109 (fi hr bg hu da gl no sk sl et lv lt), que kaikki.org n'extrait pas : lecture directe de la
sauvegarde (CC BY-SA 4.0). Même sortie que wikt_natif.py, avec en plus les tables de traduction : <sortie>/<L>-<L>.jsonl.gz.
  python tools/wikt_natif2.py <L> <dump.xml.bz2> <sortie>"""
import bz2, collections, gzip, html, json, os, re, sys

L, dump, out = sys.argv[1:4]
BASE = ['en', 'fr', 'es', 'it', 'de', 'pt']
CODES = set('en fr es it de pt nl sv ru uk ca el pl ro cs ar he fa zh ja ko th tr hi fi hr bg hu da gl no sk sl et lv lt id vi'.split())
ALIAS = {'nb': 'no', 'sh': 'hr', 'cmn': 'zh', 'iw': 'he', 'gr': 'el', 'dk': 'da', 'ee': 'et'}
P = {'n': 'noun', 'v': 'verb', 'a': 'adj', 'r': 'adv', 'o': 'pron', 's': 'prep', 'c': 'conj', 'i': 'intj', 'u': 'num', 'x': 'phrase', 'p': 'name'}


def m_(s):
    return {w.strip().lower(): P[k] for k, l in (x.split(':') for x in s.split(';')) for w in l.split(',')}


# Titre de langue -> code ; nature dite par un titre, ou par un modèle ; sections qui portent les sens (rien : partout) ; synonymes et antonymes
C = {
    'fi': dict(lang=r'^==\s*([^=]+?)\s*==$', langs={'suomi': 'fi', 'englanti': 'en', 'ranska': 'fr', 'espanja': 'es', 'italia': 'it', 'saksa': 'de', 'portugali': 'pt'},
               pos=m_('n:substantiivi;v:verbi;a:adjektiivi;r:adverbi,partikkeli;o:pronomini;s:prepositio,postpositio;c:konjunktio;i:interjektio;u:numeraali;x:fraasi,idiomi;p:erisnimi'),
               syn=r'^=+\s*synonyymit', ant=r'^=+\s*vastakohdat', form=r'.*taivm.*|taivutusmuoto|en-monikko|.*-taiv.*', label=r'yhteys'),
    'hr': dict(lang=r'^==\s*.*\(\s*\{\{\s*(\w+) jezik\s*\}\}\s*\)\s*==', langs={'hrvatski': 'hr', 'engleski': 'en', 'francuski': 'fr', 'španjolski': 'es', 'talijanski': 'it', 'njemački': 'de', 'portugalski': 'pt'},
               pos={}, tpos=m_('n:imenica;v:glagol;a:pridjev;r:prilog,čestica;o:zamjenica;s:prijedlog;c:veznik;i:uzvik;u:broj;x:izraz,sintagma'),
               line=r'^:+\s*\([\d.,\s–-]+\)\s*(.+)$', sect=r'^\{\{(definicija|prijevod)\}\}', other=r'^\{\{(?:primjeri|srodne riječi|sintagma|frazeologija|etimologija|napomene|izgovor)\}\}', syn=r'^\{\{sinonimi\}\}', ant=r'^\{\{antonimi\}\}', form=r'(?!)', label=r'preneseno|fig'),
    'bg': dict(lang=r'^\{\{-(\w+)-\}\}', langs={'bg': 'bg', **{k: k for k in BASE}},
               pos={}, tpos=m_('n:съществително нарицателно име,noun,съществително;v:глагол,verb;a:прилагателно име,adjective;r:наречие,adverb,частица;o:местоимение,pronominal;s:предлог,preposition;c:съюз;i:междуметие,interjection;u:числително;p:съществително собствено име'),
               sect=r'^\|?\s*ЗНАЧЕНИЕ\s*=', other=r'^\|\s*[А-Я0-9 ]+=', syn=r'^\|\s*СИНОНИМИ\s*=(.*)', ant=r'^\|\s*АНТОНИМИ\s*=(.*)', form=r'форма', label=r'(?!)'),
    'hu': dict(lang=r'(?!)', langs={}, pos={}, form=r'(?!)', label=r'label|sport|orv|jog', syn=r'^\{\{-syn-|^\{\{-szin-', ant=r'^\{\{-ant-'),
    'da': dict(lang=r'^\{\{=(\w+)=\}\}|^==\s*([^=]+?)\s*==$|^\{\{-(da|en|fr|es|it|de|pt)-\}\}', langs={'da': 'da', 'dansk': 'da', 'engelsk': 'en', 'fransk': 'fr', 'tysk': 'de', 'spansk': 'es', 'italiensk': 'it', 'portugisisk': 'pt', **{k: k for k in BASE}},
               pos=m_('n:substantiv,substantivisk ordforbindelse;v:verbum,verbalsubstantiv;a:adjektiv;r:adverbium;o:pronomen;s:præposition;c:konjunktion;i:interjektion;u:mængdetal;x:udtryk;p:proprium'),
               tpos=m_('n:-noun-;v:-verb-;a:-adj-;r:-adv-;o:-pronoun-,-pron-,-pers-pronom-;s:-prep-;c:-conj-;i:-interj-;u:-car-num-,-ord-num-,-num-;x:-phrase-,-expr-,-prov-;p:-prop-,-name-'),
               syn=r'^\{\{-syn-|^=+\s*synonym', ant=r'^\{\{-ant-|^=+\s*antonym', other=r'^\{\{-[a-z-]+-(?:\||\}\})', form=r'infl|.*bøjning.*|.*-form.*', label=r'tag|kontekst|label'),
    'gl': dict(lang=r'^\{\{-(\w{2,3}|glref)-\}\}', langs={'gl': 'gl', 'glref': 'gl', **{k: k for k in BASE}},
               pos={}, tpos=m_('n:-subst-,-substf-,-substm-,-substmf-,-locs-,-locsm-,-locsf-,-substn-;v:-ver-,-verbo-,-verbot-,-verboi-,-verboit-,-verbop-,-locv-;a:-adx-,-locadx-;r:-adv-,-locadv-;o:-pron-;s:-prep-;c:-conx-;i:-interx-;u:-numcard-,-numord-,-num-;x:-expr-,-frase-,-refran-;p:-topon-,-nomep-,-antrop-,-apel-'),
               syn=r'^\{\{-sin-', ant=r'^\{\{-ant-', other=r'^\{\{-[a-z]+-', form=r'ver|forma.*|flex.*', label=r'sem'),
    'no': dict(lang=r'^==\s*([^=]+?)\s*==$', langs={'norsk': 'no', 'bokmål': 'no', 'norsk bokmål': 'no', 'engelsk': 'en', 'fransk': 'fr', 'spansk': 'es', 'italiensk': 'it', 'tysk': 'de', 'portugisisk': 'pt'},
               pos=m_('n:substantiv;v:verb;a:adjektiv;r:adverb;o:pronomen,determinativ;s:preposisjon;c:konjunksjon,subjunksjon;i:interjeksjon;u:tallord;x:idiom,frase,ordtak;p:egennavn'),
               syn=r'^=+\s*synonym', ant=r'^=+\s*antonym', form=r'.*bøyningsform.*|.*verbform.*', label=r'kontekst|tema'),
    'sk': dict(lang=r'^==\s*([^=]+?)\s*==$', langs={'slovenčina': 'sk', 'angličtina': 'en', 'francúzština': 'fr', 'španielčina': 'es', 'taliančina': 'it', 'nemčina': 'de', 'portugalčina': 'pt'},
               pos=m_('n:podstatné meno;v:sloveso;a:prídavné meno;r:príslovka,častica;o:zámeno;s:predložka;c:spojka;i:citoslovce;u:číslovka;x:slovné spojenie,idióm,fráza,príslovie;p:vlastné meno'),
               sect=r'^=+\s*význam', syn=r'^=+\s*synonymá', ant=r'^=+\s*antonymá', form=r'(?!)', label=r'príznaky?2?|príznak'),
    'sl': dict(lang=r'^\{\{=(\w+)=\}\}|^==\s*([^=]+?)\s*==$', langs={'sl': 'sl', 'slovenščina': 'sl', 'angleščina': 'en', 'nemščina': 'de', **{k: k for k in BASE}},
               pos=m_('n:samostalnik;v:glagol;a:pridevnik;r:prislov,členek;o:osebni zaimek,svojilni zaimek,zaimek;s:predlog;c:veznik;i:medmet;u:števnik;p:lastno ime'),
               tpos=m_('n:samostalnik;v:glagol;a:pridevnik;r:prislov,členek;o:zaimek;s:predlog;c:veznik;i:medmet;u:števnik;x:fraza;p:lastno ime'),
               sect=r'^\{\{pomeni\}\}', syn=r'^\{\{sopomenke\}\}', ant=r'^\{\{protipomenke\}\}', other=r'^\{\{(?:izgovorjava|prevodi|besedne zveze|zunanje povezave|primeri|etimologija|izpeljanke)', form=r'(?!)', label=r'(?!)'),
    'et': dict(lang=r'^\{\{-(\w{2,3})-\}\}|^==\s*([^=]+?)\s*==$', langs={'et': 'et', 'eesti': 'et', 'inglise': 'en', 'prantsuse': 'fr', 'saksa': 'de', **{k: k for k in BASE}},
               pos=m_('n:nimisõna,nimisõnafraas;v:tegusõna,sihiline tegusõna,sihitu tegusõna,enesekohane tegusõna,tegusõnafraas;a:omadussõna,omadussõnafraas;r:määrsõna,partikkel;o:asesõna;s:eessõna,tagasõna;c:sidesõna;i:hüüdsõna;u:arvsõna;x:fraas;p:kohanimi,pärisnimi,isikunimi'),
               tpos=m_('n:-nimisõna-,-nimisõnafraas-;v:-tegusõna-,-tegusõnafraas-;a:-omadussõna-,-omadussõnafraas-;r:-määrsõna-;o:-asesõna-;s:-eessõna-;c:-sidesõna-;i:-hüüdsõna-;u:-arvsõna-;x:-fraas-;p:-kohanimi-,-pärisnimi-,-isikunimi-'),
               syn=r'^=+\s*sünonüümid', ant=r'^=+\s*antonüümid', form=r'(?!)', label=r'(?!)'),
    'lv': dict(lang=r'^\{\{-(\w{2,3})-\}\}', langs={'lv': 'lv', **{k: k for k in BASE}},
               pos=m_('n:lietvārds;v:darbības vārds;a:īpašības vārds;r:apstākļa vārds;o:vietniekvārds;u:skaitļa vārds,pamata skaitļa vārds;x:frāze;p:īpašvārds'),
               tpos=m_('n:noun,lvnoun,ennoun,frnoun,denoun,esnoun,itnoun,ptnoun;v:lvverb,enverb,frverb,deverb,esverb,itverb,ptverb;a:lvadjective,enadjective,fradjective,deadjective;r:lvadverb,enadverb;p:lvpropernoun,enpropernoun'),
               sect=r'^=+\s*(?:skaidrojum|pamata skaitļa)', syn=r'^=+\s*sinonīm', ant=r'^=+\s*antonīm', form=r'\w*(?:noun|verb|adjective)form', label=r'(?!)'),
    'lt': dict(lang=r'^==\s*\{\{(\w{2,3})v\}\}\s*==', langs={'lt': 'lt', **{k: k for k in BASE}},
               pos=m_('n:daiktavardis;v:veiksmažodis;a:būdvardis;r:prieveiksmis,dalelytė;o:įvardis;s:prielinksnis;c:jungtukas;i:jaustukas;u:skaitvardis;x:žodžių junginys;p:tikrinis daiktavardis'),
               syn=r'^=+\s*sinonimai', ant=r'^=+\s*antonimai', form=r'(?!)', label=r'versk|sangrž\.|prk\.?'),
}[L]
# Définition qui dit une forme : « množina besede X », « genitiv jednine imenice X »
FORME = {'sl': r'(?:množina|rodilnik|oblika|dvojina)\b.*\bbesede\b', 'no': r'.{0,80}\b(?:av|til) (?:verbet|substantivet|adjektivet)\b', 'da': r'(?:bestemt|ubestemt|flertal|pluralis|genitiv|præsens|præteritum|datid|nutid)\b.*\baf\b',
         'fi': r'\(?(?:yks|mon|monikko|partisiipin|pass|akt)\b.*', 'lt': r'(?:tas|ta|tai|tie|tos)?,? ?(?:dėl )?kur\w+ (?:reikia|galima|ne)?.*|susijęs su veiksmu.*|.*\b(?:dalyvis|kilmininkas|vienaskaitos|daugiskaitos)\b.*(?:žodžio|veiksmažodžio|nuo)\b', 'lv': r'(?:skatīt|viensk|daudzsk|atstāstījuma izteiksme|vajadzības izteiksme|deklinēta)\b.*|.*\b(?:forma|deklinēta|locījum\w*|daudzskaitl\w*)\b.*\b(?:vārda|lietvārda|darbības)\b',
         'gl': r'(?:terceira|primeira|segunda|participio|xerundio|plural|feminino)\b.*\b(?:de|do verbo)\b', 'et': r'.*\b(?:mitmus|omastav|osastav|vorm)\b.*\bsõnast\b', 'hu': r'.*\b(?:többes szám|ragozott|igekötős alak|szám harmadik)\b.*', 'sk': r'.*\b(?:genitív|plurál|tvar)\b.*\bslova\b', 'hr': r'.*\b(?:genitiv|množina|oblik)\b.*\b(?:imenice|glagola|riječi)\b', 'bg': r'.*\bформа\b.*\b(?:на|от)\b'}[L]
NOMS = {'fi': dict(englanti='en', ranska='fr', espanja='es', italia='it', saksa='de', portugali='pt', hollanti='nl', ruotsi='sv', venäjä='ru', ukraina='uk', katalaani='ca', kreikka='el', puola='pl', romania='ro', tšekki='cs', arabia='ar', heprea='he', persia='fa', japani='ja', korea='ko', thai='th', turkki='tr', hindi='hi', kroatia='hr', bulgaria='bg', unkari='hu', tanska='da', galicia='gl', norja='no', slovakki='sk', sloveeni='sl', viro='et', latvia='lv', liettua='lt', indonesia='id', vietnam='vi'),
        'et': dict(hispaania='es', itaalia='it', hollandi='nl', horvaadi='hr', leedu='lt', bulgaaria='bg', inglise='en', prantsuse='fr', saksa='de', soome='fi', vene='ru', rootsi='sv', läti='lv', poola='pl')}.get(L, {})
HU3 = {'hun': 'hu', 'eng': 'en', 'fra': 'fr', 'spa': 'es', 'esp': 'es', 'ita': 'it', 'deu': 'de', 'ger': 'de', 'por': 'pt'}
HUP = [(r'fn|f$|m$|n$|fff|ffr', 'noun'), (r'mell', 'adj'), (r'hat', 'adv'), (r'ige|ni|nti|nt|t$|ti', 'verb'), (r'nm|nev', 'pron'), (r'ksz|köt', 'conj'), (r'isz|ind', 'intj'), (r'geo|prop|csal|ker', 'name'), (r'szn|szám', 'num'), (r'kif|szol|közm', 'phrase'), (r'nu', 'prep')]
TR = re.compile(r'\{\{\s*(?:t\+?|tø|pr|trad|overs|o|O|P|п|käännös|xlatio|prijevod|T0)\s*\|\s*([a-z-]{2,3})\s*\|\s*([^|{}]+?)\s*(?=[|}])')
TRN = re.compile(r'^[#:* ]*\s*(?:\{\{(\w{2,3})\}\}|([\w ]+?))\s*:\s*(.+)$')
KEEP = re.compile(r'^(?:l|m|w|W|lnk|link|wl|e|a|term|Gl|gl|glpt|Význam|význam|la|t|nobr|unicode|lang|i|wikipedija|w:\w+|gloss|ng|ngd|non-gloss definition)$')
VIDE = re.compile(r'Значението на думата все още|^\.{2,}$|^…$|nedostaje|puuttuu|definisjon mangler|hiányzik|^\?+$', re.I)
stat, forms = collections.Counter(), 0


def template(m):
    a = [x.strip() for x in m[1].split('|')]
    name, args = a[0], [x for x in a[1:] if x and not re.match(r'^[\w\s-]+=', x)]
    if re.fullmatch(C['form'], name):
        return '\x01' + (args[-1] if args else '') + '\x02'
    if re.fullmatch(C['label'], name, re.I):
        t = [x for x in args if x not in CODES and x not in ('_', 'nn', 'nb')]
        if L == 'gl':
            return t[0].lower() if t else ''  # (les parenthèses sont déjà dans le texte)
        return f"({', '.join(dict.fromkeys(t[:3]))}) " if t else ''
    if KEEP.match(name) and args:
        x = args[-1] if name not in ('l', 'link', 'm', 'term') or len(args) < 3 else args[1]
        return x.lower() if name == 'Gl' and False else (x[:1].upper() + x[1:] if name == 'Gl' else x)
    stat[name] += 1
    return ''


def clean(t):
    t = re.sub(r'<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>|<(?:gallery|math|hiero).*?</(?:gallery|math|hiero)>', '', t, flags=re.S)
    t = re.sub(r'<ref[^>]*>.*$', '', t)
    t = re.sub(r"'''?'?'?", '', t)
    for _ in range(6):
        n = re.sub(r'\{\{([^{}]*)\}\}', template, t)
        if n == t:
            break
        t = n
    t = re.sub(r'\[\[(?:[^\]|:]*:)?(?:File|Image|Kuva|Tiedosto|Datoteka|Slika|Файл|Картинка|Fájl|Kép|Fil|Billede|Ficheiro|Imaxe|Súbor|Obrázok|Pilt|Attēls|Vaizdas)[^\]]*\]\]', '', t, flags=re.I)
    t = re.sub(r'\[\[(?:kategóri|kategori|category|categoría|категори|luokka|kategoorija|kategooria)[^\]]*\]\]', '', t, flags=re.I)
    t = re.sub(r'\[\[:?[^\]|]*\|([^\]]*)\]\]', r'\1', t)
    t = re.sub(r'\[\[:?([^\]]*)\]\]', r'\1', t)
    t = re.sub(r'\[https?://\S+\s*([^\]]*)\]', r'\1', t)
    t = html.unescape(re.sub(r'<[^>]+>|\{\{.*$|^.*\}\}|\}\}', '', t))
    t = re.sub(r'\(\s*\)', '', re.sub(r'\s+', ' ', t)).strip(' ;')
    return re.sub(r'\s+([,.;:])', r'\1', t).strip()


def nyms(t):
    t = re.sub(r'\([^()]*\)|<[^>]+>|\'\'+', '', t)
    l = re.findall(r'\[\[:?(?:[^\]|]*\|)?([^\]|]+)\]\]', t) or re.findall(r'\{\{(?:l|gl|Gl|link|t\+)\|(?:\w\w\|)?([^|{}]+)', t) or re.split(r'[,;]', re.sub(r'[{}\[\]*#:~]|^\s*[\d.]+', '', t))
    return [x.strip() for x in l if 1 < len(x.strip()) < 40 and not re.search(r'[:|=<>]', x)][:10]


def article(title, text):
    global forms
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    lang, pos, on, want, cur = None, None, 'sect' not in C, None, None
    groups = []  # [langue, nature, [sens], (syn, ant), {(code, mot)}]
    own = lambda: next((g for g in reversed(groups) if g[0] == lang), None) if groups else None  # noqa: E731
    # Hongrois : les définitions à deux niveaux y sont souvent recopiées du dictionnaire de l'Académie (1959-1962, protégé) : laissées de côté
    if L == 'hu' and re.search(r'^##', text, re.M):
        text = re.sub(r'^#.*$', '', text, flags=re.M)
    for s in text.split('\n'):
        s = s.strip()
        if not s:
            continue
        low = s.lower()
        if s[0] in '={|':
            m = re.match(C['lang'], low)
            if m:
                k = next((x for x in m.groups() if x), '').strip()
                k = re.sub(r'\[\[(?:[^\]|]*\|)?|\]\]', '', k)
                if L != 'da' or not s.startswith('{{-') or k in C['langs']:
                    lang, pos, cur, want, on = C['langs'].get(k), None, None, None, 'sect' not in C
                    if s.startswith('==') or s.startswith('{{=') or re.fullmatch(r'\{\{-?\w+-?\}\}', s):
                        continue
            if L == 'hu' and (m := re.match(r'^\{\{(hun|eng|fra|spa|esp|ita|deu|ger|por)([a-zé]+)', low)):
                p = next((v for r, v in HUP if re.match(r, m[2])), None)
                if p and m[2] not in ('l', 'ige_', 'ige'):
                    lang, pos, cur, want = HU3[m[1]], p, None, None
                continue
            if L == 'hu' and re.match(r'^\{\{[a-z]{3}(?:fn|ige|mell|hat|prop|geo)', low):
                lang = pos = cur = want = None
                continue
            if re.match(C['syn'], s if L == 'bg' else low):
                want, cur = 0, None
                if L == 'bg' and (g := own()):
                    g[3][0].extend(nyms(s.split('=', 1)[1]))
                continue
            if re.match(C['ant'], s if L == 'bg' else low):
                want, cur = 1, None
                if L == 'bg' and (g := own()):
                    g[3][1].extend(nyms(s.split('=', 1)[1]))
                continue
            if 'sect' in C and re.match(C['sect'], s if L == 'bg' else low):
                on, want = True, None
                continue
            t = re.match(r'^\{\{\s*([^|{}\n]+?)\s*(?:[|}]|$)', low)
            if t and t[1] in C.get('tpos', {}):
                pos, cur, want = C['tpos'][t[1]], None, None
                on = on or 'sect' not in C or L == 'hr'
                continue
            if s.startswith('='):
                h = re.sub(r"^=+\s*|\s*=+$|''+|\[\[(?:[^\]|]*\|)?|\]\]", '', low).strip()
                h = re.sub(r'\s*\(?(?:nr\.?)?\s*\d\)?$', '', h).strip()
                want = None
                if h in C['pos']:
                    pos, cur = C['pos'][h], None
                    on = 'sect' not in C or L == 'lv'
                elif 'sect' in C:
                    on = False
                elif L != 'hu':
                    cur = pos = None
                    on = False
                else:
                    lang = pos = cur = None  # (les longs articles ajoutés à des pages hongroises ne sont pas des définitions)
                continue
            if 'other' in C and re.match(C['other'], s if L == 'bg' else low):
                want, on = None, False
                if L != 'bg':
                    pos = cur = None
                continue
            if L == 'hu' and re.match(r'^\{\{-', s):
                want, pos = None, None
        if not lang:
            continue
        # Traductions
        if lang == L and (g := own()):
            got = [(ALIAS.get(c, c), w) for c, w in TR.findall(s)]
            if not got and (NOMS or L in ('hu', 'et', 'da')) and (m := TRN.match(s)):
                c = m[1] or NOMS.get(m[2].strip().lower())
                if c:
                    got = [(ALIAS.get(c, c), w) for w in re.findall(r'\[\[(?:[^\]|]*\|)?([^\]|]+)\]\]', m[3])][:4]
            if got:
                g[4].update(((c, w.strip()), None) for c, w in got if c in CODES and c != L and len(w) < 60 and not re.search(r'[\[\]{}<>=]', w))
                continue
        if want is not None:
            if L == 'lt' and not s.startswith('*'):
                continue
            if g := own():
                l = g[3][want]
                l.extend(w for w in nyms(s) if w not in l and w != title)
            continue
        if L == 'et' and (y := re.match(r"^#:\*?\s*'*(sünonüümid|antonüümid)", low)):
            stat['et ' + y[1]] += 1
            et = int(y[1][0] == 'a')
            article.et = et
            continue
        if L == 'et' and re.match(r"^#:\s*'", s):
            article.et = None
        if L == 'et' and getattr(article, 'et', None) is not None and re.match(r'^#:\*', s) and (g := own()):
            g[3][article.et].extend(w for w in nyms(s) if w != title)
            continue
        if not on:
            continue
        x = re.match(C.get('line', r'^#+\s*(?![:*#])(.*)$'), s)
        if not x:
            if L == 'gl' and cur and (g := own()):
                for k, y in enumerate(('sin', 'ant')):
                    for z in re.findall(r'\{\{%s\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}' % y, s):
                        g[3][k].extend(w for w in nyms(z) if w != title)
                if re.search(r'\{\{(?:sin|ant)\|', s):
                    continue
            if cur and re.match(r'^#+[:*]+', s):
                e = clean(re.sub(r'^#+[:*]+\s*', '', re.sub(r'\{\{(?:Príklad|príklad|ux|uxi|eksempel|exemplo|exemple)\|(?:\w\w\|)?([^|{}]+)[^{}]*\}\}', r'\1', s)))
                if 3 < len(e) < 300 and len(cur[-1].setdefault('examples', [])) < 3 and not re.match(r'(?:Synon|Tõlk|Sünon|\w+:$)', e):
                    cur[-1]['examples'].append({'text': e})
            continue
        if L == 'bg' and 'ibl.bas.bg' in s:
            continue  # (repris du grand dictionnaire de l'Académie bulgare)
        if L == 'gl' and (g := own()) and cur:
            for k, y in enumerate(('sin', 'ant')):
                for z in re.findall(r'\{\{%s\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}' % y, s):
                    g[3][k].extend(w for w in nyms(z) if w != title)
        if L == 'no' and re.search(r'nb=nei', s):
            continue
        g = clean(x[1]).lstrip(':,;–-. ')
        if '\x01' in g:
            b = clean(re.search('\x01(.*?)\x02', g)[1])
            forms += 1
            if b and lang == L and b != title:
                groups.append([lang, pos or 'noun', [{'glosses': [b], 'form_of': [{'word': b}]}], ([], []), {}])
            continue
        if re.match(FORME, g, re.I) and len(g) < 120:
            forms += 1
            b = re.findall(r'\[\[(?:[^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]', x[1])
            w = (re.findall(r'\[\[([^\]|#]+)', x[1]) or [''])[-1].strip()
            if L == 'lt' or L == 'lv' and (not w or w == title):
                continue
            if w and lang == L and w != title and w[:1].lower() == title[:1].lower():
                groups.append([lang, pos or 'noun', [{'glosses': [w], 'form_of': [{'word': w}]}], ([], []), {}])
                continue
        if VIDE.search(g) or len(g) < 2 or len(g) > 700 or not re.search(r'[^\W\d_]', g) or g.lower() == title.lower() or re.fullmatch(r'\([^()]*\)\.?', g):
            continue
        if cur is None:
            cur = []
            groups.append([lang, pos or 'noun', cur, ([], []), {}])
        cur.append({'glosses': [g]})
    return groups


os.makedirs(out, exist_ok=True)
n = collections.Counter(); samples = []; words = set()
with gzip.open(f'{out}/{L}-{L}.jsonl.gz', 'wt', encoding='utf-8', compresslevel=5) as fh:
    page, title, ns, on = [], '', '0', False
    for line in bz2.open(dump, 'rt', encoding='utf-8'):
        if '<title>' in line:
            title = html.unescape(re.search('<title>(.*?)</title>', line)[1])
        elif '<ns>' in line:
            ns = re.search('<ns>(.*?)</ns>', line)[1]
        if '<text' in line:
            page, on = [], True
        if on:
            page.append(line)
        if '</text>' in line:
            on = False
            if ns != '0':
                continue
            x = html.unescape(re.sub(r'\s*<text[^>]*>|</text>', '', ''.join(page)))
            if re.match(r'\s*#\s*\w+[: ]*\[\[', x) or len(x) > 400000:
                continue
            article.et = None
            for l, p, s, y, t in article(title, x):
                if p == 'noun' and l != 'de' and title[:1].isupper() and not title.isupper():
                    p = 'name'
                fh.write(json.dumps({'word': title, 'lang_code': l, 'pos': p, 'senses': s, **{k: [{'word': z} for z in dict.fromkeys(v)] for k, v in zip(('synonyms', 'antonyms'), y) if v},
                                     **({'translations': [{'lang_code': c, 'word': w} for c, w in t]} if t else {})}, ensure_ascii=False) + '\n')
                real = [y for y in s if not y.get('form_of')]
                n[l, 'articles'] += 1; n[l, 'sens'] += len(real); n[l, 'syn'] += bool(y[0]); n[l, 'trad'] += len(t)
                if l == L and real:
                    words.add(title)
                    if sum(map(ord, title)) % 97 == 0 and len(samples) < 40:
                        samples.append((title, p, [y['glosses'][0][:120] for y in real[:3]], y[0][:3], list(t)[:3]))
print('NATIF', L, 'mots définis', len(words), 'formes', forms, dict(n), flush=True)
print('MODELES ignorés', stat.most_common(30))
for x in samples:
    print('EX', x)
