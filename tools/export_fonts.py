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
    'JosefinSans': ('josefinsans/JosefinSans[wght].ttf', [400, 600, 700]),
    'Limelight': ('limelight/Limelight-Regular.ttf', [400]),
}
for fam, (path, ws) in SKINS.items():
    src = get(path)
    for w in ws:
        f = static(src, fam, w)
        cut(f, LATIN + GREEK_CYR)
        save(f, f'{fam}-{w}.ttf')
    open(os.path.join(OUT, f'OFL-{fam}.txt'), 'wb').write(get(path.split('/')[0] + '/OFL.txt'))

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
