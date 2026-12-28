"""Polices des skins (graisses fixes, latin/grec/cyrillique) et des fiches PDF (alphabets non latins), tirées de Google Fonts (OFL)."""
import io, os, sys, urllib.request, urllib.parse
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

BASE = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

def get(path):
    with urllib.request.urlopen(BASE + urllib.parse.quote(path)) as r:
        return r.read()

def cut(font, unicodes, keep_layout=True):
    o = subset.Options()
    o.layout_features = ['*'] if keep_layout else []
    o.hinting = False
    o.notdef_outline = True
    o.name_IDs = ['*']
    s = subset.Subsetter(o)
    s.populate(unicodes=unicodes)
    s.subset(font)

def save(font, name):
    p = os.path.join(OUT, name)
    font.save(p)
    f = TTFont(p)
    assert 'glyf' in f and 'fvar' not in f, name
    print(name, os.path.getsize(p), len(f.getGlyphOrder()), 'wght', f['OS/2'].usWeightClass)

LATIN = [*range(0x20, 0x250), *range(0x2B0, 0x370), *range(0x1E00, 0x1F00), *range(0x2000, 0x2070), *range(0x20A0, 0x20C0),
         *range(0x2100, 0x2150), *range(0x2190, 0x2200), 0x2212, 0x25CF, 0x2713]
GREEK_CYR = [*range(0x370, 0x530), *range(0x1F00, 0x2000)]

def static(src, name, weight):
    f = TTFont(io.BytesIO(src))
    if 'fvar' in f:
        axes = {a.axisTag: a.defaultValue for a in f['fvar'].axes}
        axes['wght'] = weight
        f = instancer.instantiateVariableFont(f, axes, updateFontNames=False)
        f['OS/2'].usWeightClass = weight
    return f

SKINS = {
    'Sora': ('sora/Sora[wght].ttf', [400, 600, 800]),
    'Nunito': ('nunito/Nunito[wght].ttf', [600, 800, 900]),
    'HankenGrotesk': ('hankengrotesk/HankenGrotesk[wght].ttf', [400, 600, 800]),
    'PatrickHand': ('patrickhand/PatrickHand-Regular.ttf', [400]),
    'PlaywriteFRModerne': ('playwritefrmoderne/PlaywriteFRModerne[wght].ttf', [400]),
    'AtkinsonHyperlegibleNext': ('atkinsonhyperlegiblenext/AtkinsonHyperlegibleNext[wght].ttf', [400, 600, 800]),
    'Exo2': ('exo2/Exo2[wght].ttf', [400, 600, 800]),
    'BarlowSemiCondensed': ({400: 'barlowsemicondensed/BarlowSemiCondensed-Regular.ttf', 600: 'barlowsemicondensed/BarlowSemiCondensed-SemiBold.ttf', 700: 'barlowsemicondensed/BarlowSemiCondensed-Bold.ttf'}, [400, 600, 700]),
}
for fam, (path, ws) in SKINS.items():
    src = None if isinstance(path, dict) else get(path)
    for w in ws:
        f = static(src or get(path[w]), fam, w)
        cut(f, LATIN + GREEK_CYR)
        save(f, f'{fam}-{w}.ttf')
    open(os.path.join(OUT, f'OFL-{fam}.txt'), 'wb').write(get((path if isinstance(path, str) else path[400]).split('/')[0] + '/OFL.txt'))

# Polices au nom réservé (« Reserved Font Name » de l'OFL) : une version modifiée, même réduite, ne pourrait pas garder ce nom. Fichiers d'origine.
JOSEFIN = 'https://raw.githubusercontent.com/ThomasJockin/JosefinSansFont-master/master/fonts/ttf/JosefinSans-%s.ttf'
for name, path, lic in (
    ('JosefinSans-400', JOSEFIN % 'Regular', 'josefinsans'), ('JosefinSans-600', JOSEFIN % 'SemiBold', 'josefinsans'), ('JosefinSans-700', JOSEFIN % 'Bold', 'josefinsans'),
    ('Limelight-400', 'limelight/Limelight-Regular.ttf', 'limelight'), ('Audiowide-400', 'audiowide/Audiowide-Regular.ttf', 'audiowide'),
    ('Andika-400', 'andika/Andika-Regular.ttf', 'andika'), ('Andika-700', 'andika/Andika-Bold.ttf', 'andika'),
):
    data = urllib.request.urlopen(path).read() if path.startswith('http') else get(path)
    assert 'glyf' in TTFont(io.BytesIO(data)), name
    open(os.path.join(OUT, name + '.ttf'), 'wb').write(data)
    open(os.path.join(OUT, f"OFL-{name.split('-')[0]}.txt"), 'wb').write(get(lic + '/OFL.txt'))
    print(name, len(data), 'originale')


def charset(enc, rows, cols):
    out = set()
    for a in rows:
        for b in cols:
            try:
                s = bytes([a, b]).decode(enc)
            except UnicodeDecodeError:
                continue
            if len(s) == 1:
                out.add(ord(s))
    return out

COMMON = [*range(0x20, 0x7F), *range(0xA0, 0x100), *range(0x2010, 0x2030), *range(0x3000, 0x3040), *range(0xFF00, 0xFFF0)]
KANA = [*range(0x3040, 0x3100), *range(0x31F0, 0x3200)]
gb = charset('gb2312', range(0xA1, 0xF8), range(0xA1, 0xFF))
big5 = charset('big5', range(0xA4, 0xC7), [*range(0x40, 0x7F), *range(0xA1, 0xFF)])
jis = charset('euc_jp', range(0xA1, 0xF5), range(0xA1, 0xFF))
hangul = [*range(0xAC00, 0xD7A4), *range(0x1100, 0x1200), *range(0x3130, 0x3190)]

noto = get('notosans/NotoSans[wdth,wght].ttf')
for w, n in ((400, 'Regular'), (700, 'Bold')):
    f = static(noto, 'NotoSans', w)
    cut(f, LATIN + GREEK_CYR, False)
    save(f, f'NotoSans-{n}.ttf')
for name, path, chars in (
    ('NotoSansJP', 'notosansjp/NotoSansJP[wght].ttf', [*COMMON, *KANA, *jis]),
    ('NotoSansSC', 'notosanssc/NotoSansSC[wght].ttf', [*COMMON, *gb, *big5]),
    ('NotoSansKR', 'notosanskr/NotoSansKR[wght].ttf', [*COMMON, *hangul]),
):
    f = static(get(path), name, 400)
    cut(f, chars, False)
    save(f, f'{name}-Regular.ttf')
    open(os.path.join(OUT, f'OFL-{name}.txt'), 'wb').write(get(path.split('/')[0] + '/OFL.txt'))
# Arabe et hébreu : les formes de présentation (lettres liées) comprises, dont se sert l'écriture des PDF
AR = [*range(0x600, 0x700), *range(0x750, 0x780), *range(0xFB50, 0xFE00), *range(0xFE70, 0xFF00)]
TH = [*range(0xE01, 0xE5C)]
HE = [*range(0x590, 0x600), *range(0xFB1D, 0xFB50)]
for name, path, chars in (
    ('NotoSansArabic', 'notosansarabic/NotoSansArabic[wdth,wght].ttf', AR),
    ('NotoSansHebrew', 'notosanshebrew/NotoSansHebrew[wdth,wght].ttf', HE),
    ('NotoSansThai', 'notosansthai/NotoSansThai[wdth,wght].ttf', TH),
):
    f = static(get(path), name, 400)
    have = set(f.getBestCmap())
    print(name, len(have & set(chars)), 'formes B :', len(have & set(range(0xFE70, 0xFEFD))))
    cut(f, [0x20, 0x200C, 0x200D, 0x200E, 0x200F, *chars], False)
    save(f, f'{name}-Regular.ttf')
    open(os.path.join(OUT, f'OFL-{name}.txt'), 'wb').write(get(path.split('/')[0] + '/OFL.txt'))
open(os.path.join(OUT, 'OFL-NotoSans.txt'), 'wb').write(get('notosans/OFL.txt'))

# Hindi : les fiches PDF dessinent un caractère après l'autre, sans assembler les lettres. Chaque groupe (consonnes liées et leur voyelle, tel
# que HarfBuzz le met en forme) devient ici un seul dessin, rangé dans la zone d'usage privé (U+E000…) ; devanagari.txt donne ces groupes dans
# l'ordre. Noto Sans Devanagari (SIL OFL 1.1, sans nom réservé) ; mots de wordfreq.
import collections, re
import uharfbuzz as hb
import wordfreq
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

f = static(get('notosansdevanagari/NotoSansDevanagari[wdth,wght].ttf'), 'NotoSansDevanagari', 400)
tmp = io.BytesIO(); f.save(tmp)
face = hb.Face(tmp.getvalue()); hf = hb.Font(face)
GROUP = re.compile('(?:[\u0915-\u0939]\u093C?\u094D[\u200C\u200D]?)*(?:[\u0915-\u0939]\u093C?|[\u0904-\u0914])[\u0900-\u0903\u093E-\u094D\u0962\u0963]*')
seen = collections.Counter()
words = wordfreq.top_n_list('hi', 200000)
for i, w in enumerate(words):
    for c in GROUP.findall(w):
        seen[c] += 1 + 1000 // (i + 1)
CONS = [chr(c) for c in range(0x915, 0x93A) if c not in (0x929, 0x931, 0x934)] + [chr(c) + '\u093C' for c in (0x915, 0x916, 0x917, 0x91C, 0x921, 0x922, 0x92B)]
SIGNS = ['', *(chr(c) for c in (0x93E, 0x93F, 0x940, 0x941, 0x942, 0x943, 0x945, 0x947, 0x948, 0x949, 0x94B, 0x94C, 0x94D))]
must = [c + m + n for c in CONS for m in SIGNS for n in (('',) if m == '\u094D' else ('', '\u0902', '\u0901'))]
must += [chr(c) + n for c in range(0x905, 0x915) for n in ('', '\u0902', '\u0901', '\u0903')]
groups = list(dict.fromkeys(must + [c for c, _ in seen.most_common()]))[:6300]
print('HINDI mots', len(words), 'groupes vus', len(seen), 'gardés', len(groups), 'couverture', round(100 * sum(n for c, n in seen.items() if c in set(groups)) / sum(seen.values()), 3))
gs, order = f.getGlyphSet(), list(f.getGlyphOrder())
made, bad = {}, []
for i, c in enumerate(groups):
    b = hb.Buffer(); b.add_str(c); b.guess_segment_properties(); hb.shape(hf, b)
    pen, x = TTGlyphPen(None), 0
    if any(g.codepoint == 0 or order[g.codepoint] == 'dottedcircle' for g in b.glyph_infos): bad.append(c)
    for g, p in zip(b.glyph_infos, b.glyph_positions):
        r = DecomposingRecordingPen(gs); gs[order[g.codepoint]].draw(r)
        r.replay(TransformPen(pen, (1, 0, 0, 1, x + p.x_offset, p.y_offset)))
        x += p.x_advance
    made[f'deva{i:04d}'] = (pen.glyph(), x)
print('HINDI groupes mal formés', len(bad), bad[:20])
for n, (g, x) in made.items():
    f['glyf'][n] = g
    f['hmtx'][n] = (x, g.xMin if hasattr(g, 'xMin') else 0)
f.setGlyphOrder([*order, *made]); f['glyf'].glyphOrder = [*order, *made]
for t in f['cmap'].tables:
    if t.isUnicode():
        for i, n in enumerate(made): t.cmap[0xE000 + i] = n
for t in ('GSUB', 'GPOS', 'GDEF'):
    if t in f: del f[t]
for g in made: f['glyf'][g].recalcBounds(f['glyf'])
f['maxp'].numGlyphs = len(f.getGlyphOrder())
cut(f, [0x20, *range(0x900, 0x980), 0x200C, 0x200D, *(0xE000 + i for i in range(len(groups)))], False)
save(f, 'NotoSansDevanagari-Regular.ttf')
open(os.path.join(OUT, 'NotoSansDevanagari-groupes.txt'), 'w', encoding='utf-8').write('\n'.join(groups))
open(os.path.join(OUT, 'OFL-NotoSansDevanagari.txt'), 'wb').write(get('notosansdevanagari/OFL.txt'))
