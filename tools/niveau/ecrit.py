"""Modèle de niveau pour l'expression écrite : traits simples (calculés aussi dans le logiciel, en Dart), ancrés sur les mêmes textes de
référence dans chaque langue (Belebele/FLORES, parallèles), appris sur des copies d'apprenants notées par des examinateurs :
MERLIN (de, it, cs ; CC BY-SA 4.0), ELLE (et ; CC BY 4.0), ZAEBUC (ar ; CC BY-SA 4.0), ICLE500 (en ; CC0)."""
import json, regex as re, gzip, math, sys, subprocess, collections
import numpy as np
from huggingface_hub import hf_hub_download, HfApi
api = HfApi(); NUM = {'A1':0,'A2':1,'B1':2,'B2':3,'C1':4,'C2':5,'A2+':1.5,'B1+':2.5,'B2+':3.5}
SETS = {'de':'merlin_de','it':'merlin_it','cs':'merlin_cs','et':'elle_et'}  # ICLE500 et ZAEBUC écartés : copies étiquetées « pas d'usage commercial »
FL = dict(en='eng_Latn',fr='fra_Latn',es='spa_Latn',it='ita_Latn',de='deu_Latn',pt='por_Latn',cs='ces_Latn',et='est_Latn',ar='arb_Arab',nl='nld_Latn',sv='swe_Latn',ca='cat_Latn',el='ell_Grek',ro='ron_Latn',ru='rus_Cyrl',uk='ukr_Cyrl',pl='pol_Latn',he='heb_Hebr',fa='pes_Arab',hi='hin_Deva',tr='tur_Latn',ko='kor_Hang',fi='fin_Latn',hr='hrv_Latn',bg='bul_Cyrl',hu='hun_Latn',da='dan_Latn',id='ind_Latn',gl='glg_Latn',no='nob_Latn',vi='vie_Latn',sk='slk_Latn',sl='slv_Latn',lv='lvs_Latn',lt='lit_Latn',ja='jpn_Jpan',zh='zho_Hans',th='tha_Thai')
W = re.compile(r"[\p{L}\p{M}]+(?:['-][\p{L}\p{M}]+)*"); SUITE = re.compile(r'[\p{M}\u0E30\u0E32\u0E33\u0E45]'); JOINTS = re.compile('[\u0E00-\u0E7F\u3005-\u30FF\u3400-\u9FFF]')
def decoupe(txt, F):
    """Mandarin, japonais, thaï : le plus long mot connu d'abord, l'inconnu se regroupe (splitWords, dans le logiciel)."""
    out = []
    for w in W.findall(txt.replace('’', "'")):
        w = w.lower()
        if not JOINTS.search(w): out.append(w); continue
        at, perdu = 0, ''
        while at < len(w):
            n = next((n for n in range(min(12, len(w) - at), 0, -1) if w[at:at + n] in F and not SUITE.match(w, at + n)), 0)
            if not n: perdu += w[at]; at += 1; continue
            if perdu: out.append(perdu); perdu = ''
            out.append(w[at:at + n]); at += n
        if perdu: out.append(perdu)
    return out
def freq(l):
    for t, n in (('freq-v1',f'freq-{l}.txt.gz'),('langues-v1',f'freq-{l}.txt.gz'),('langues-v2',f'freq-{l}.txt.gz'),('langues-v3',f'freq-{l}.txt.gz')):
        if subprocess.run(['gh','release','download',t,'-p',n,'-D','f','--clobber'],capture_output=True).returncode==0: break
    return {w.strip(): i for i, w in enumerate(gzip.open(f'f/{n}','rt',encoding='utf-8')) if w.strip()}
def traits(txt, F):
    txt = txt.replace('’',"'"); w = decoupe(txt, F); n = len(w)
    if n < 5: return None
    s = max(1, len([x for x in re.split(r'[.!?…؟।。！？\n]+', txt) if W.search(x)]))
    def rank(x):
        r = F.get(x)
        if r is None and re.search(r"['-]", x):
            p = [F.get(y) for y in re.split(r"['-]", x) if y]; r = max(p) if p and all(y is not None for y in p) else None
        return r
    r = [rank(x) for x in w]; k = len(set(w)); m = lambda a, b: sum(1 for x in r if x is not None and a <= x < b) / n
    return [math.log(n), math.log(n / s), k / math.sqrt(2 * n), m(0, 200), m(200, 1000), m(1000, 5000), m(5000, 10**9), r.count(None) / n, sum(map(len, w)) / n]
NOMS = ['log mots','log mots/phrase','guiraud','top200','200-1000','1000-5000','5000+','inconnus','longueur']
def ref(l, F):
    if l == 'gl':
        from galicien import passage
        t = [' '.join(x) for x in (passage(json.loads(y)['flores_passage']) for y in open(hf_hub_download('facebook/belebele', 'data/eng_Latn.jsonl', repo_type='dataset'))) if x]; t = list(dict.fromkeys(t)); print('galicien', len(t))
        return np.mean([traits(t[i] + ' ' + t[i+1], F) for i in range(0, len(t) - 1, 2)], 0)
    p = [x for x in api.list_repo_files('facebook/belebele', repo_type='dataset') if FL[l] in x][0]
    t = list(dict.fromkeys(json.loads(x)['flores_passage'] for x in open(hf_hub_download('facebook/belebele', p, repo_type='dataset'))))
    # par paquets de deux passages : longueur d'une copie
    return np.mean([traits(t[i] + ' ' + t[i+1], F) for i in range(0, len(t) - 1, 2)], 0)
X, Y, L, R = [], [], [], {}
for l, d in SETS.items():
    F = freq(l); R[l] = ref(l, F); f = [x for x in api.list_repo_files('UniversalCEFR/' + d, repo_type='dataset') if x.endswith('.json')][0]
    for r in json.load(open(hf_hub_download('UniversalCEFR/' + d, f, repo_type='dataset'))):
        if r['cefr_level'] not in NUM: continue
        t = traits(r['text'], F)
        if t: X.append(np.array(t) - R[l]); Y.append(NUM[r['cefr_level']]); L.append(l)
X, Y, L = np.array(X), np.array(Y), np.array(L); print('copies', len(Y), collections.Counter(L))
for l in SETS: print(l, 'ref', np.round(R[l], 2)); [print('  ', n, [(k, round(float(X[(L==l)&(np.floor(Y)==k)][:, i].mean()), 2)) for k in range(6) if ((L==l)&(np.floor(Y)==k)).sum() > 15]) for i, n in enumerate(NOMS)]
def qwk(a, b):
    a, b = np.clip(np.round(a), 0, 5).astype(int), np.clip(np.round(b), 0, 5).astype(int); O = np.zeros((6, 6)); np.add.at(O, (a, b), 1); w = (np.arange(6)[:, None] - np.arange(6))**2; E = np.outer(O.sum(1), O.sum(0)) / O.sum(); return 1 - (w * O).sum() / (w * E).sum()
def fit(X, Y, L, cols, lam=3):
    # chaque (langue, niveau) pèse pareil
    c = collections.Counter(zip(L, np.floor(Y))); w = np.array([1 / max(c[(a, b)], 20) for a, b in zip(L, np.floor(Y))]); w /= w.mean()
    A = np.c_[X[:, cols], np.ones(len(X))]; m = (A * w[:, None]).sum(0) / w.sum(); s = np.sqrt((w[:, None] * (A - m)**2).sum(0) / w.sum()); s[-1] = 1; m[-1] = 0
    B = (A - m) / s; G = np.eye(B.shape[1]) * lam; G[-1, -1] = 0; z = np.linalg.solve(B.T @ (B * w[:, None]) + G, B.T @ (w * Y)); k = z / s; k[-1] = z[-1] - (z[:-1] * m[:-1] / s[:-1]).sum(); return k
ap = lambda k, X, cols: np.c_[X[:, cols], np.ones(len(X))] @ k
for nom, cols in (('tous', list(range(9))), ('sans longueur du texte', list(range(1, 9))), ('longueur seule', [0])):
    print('##', nom)
    for l in SETS:
        te = L == l; p = ap(fit(X[~te], Y[~te], L[~te], cols), X[te], cols); y = Y[te]; i = np.random.RandomState(0).permutation(te.sum()); Xl, yl = X[te], y; q = np.zeros(len(y))
        for f in range(5):
            h = np.zeros(len(y), bool); h[i[f::5]] = True; q[h] = ap(fit(np.r_[X[~te], Xl[~h]], np.r_[Y[~te], yl[~h]], np.r_[L[~te], np.full((~h).sum(), l)], cols), Xl[h], cols)
        e = lambda p: f'QWK {qwk(y, p):.2f} corr {np.corrcoef(y, p)[0,1]:.2f} écart {np.abs(y-p).mean():.2f} biais {(p-y).mean():+.2f} exact {np.mean(np.abs(np.round(p)-np.floor(y+.01))<1):.2f} à un près {np.mean(np.abs(np.round(p)-np.floor(y+.01))<=1):.2f}'
        print(l, 'langue jamais vue :', e(p), '| vue :', e(q))
    print('MODELE', nom, [round(float(x), 5) for x in fit(X, Y, L, cols)])
json.dump({l: [round(float(x), 4) for x in ref(l, freq(l))] for l in FL}, open('ref.json', 'w')); print('REF', open('ref.json').read())
# Textes témoins (écrits pour Cartouche) : le logiciel doit trouver les mêmes notes
k = fit(X, Y, L, list(range(9))); RR = json.load(open('ref.json'))
T = [('en', "Hello Tom. I am at home on Saturday. Come to my house at four. I live in Park Street. We can play football and eat pizza. Bye, Anna."),
     ('en', "Last summer I wanted to visit my cousin in Leeds, but nothing went as planned. First, I missed the train because my alarm didn't ring. Then it started to rain, and I had forgotten my umbrella. I felt really angry and tired. Finally, my cousin came to the station by car and we laughed about it all evening."),
     ('en', "While the arguments in favour of closing city centres to private cars are compelling, particularly with regard to air quality and public health, one should not underestimate the consequences for residents whose livelihood depends on accessibility. Admittedly, several municipalities have demonstrated that retail turnover may even increase; nevertheless, such outcomes presuppose reliable public transport, which many smaller towns conspicuously lack."),
     ('fr', "Bonjour Paul. Viens chez moi samedi à trois heures. J'habite rue du Parc. On va jouer au foot et manger une pizza. À samedi !"),
     ('fr', "Certes, interdire la voiture dans les centres-villes améliorerait la qualité de l'air ; encore faudrait-il que les transports publics soient suffisamment développés pour que les habitants des quartiers périphériques ne se sentent pas exclus. À défaut, une telle mesure risquerait d'accentuer des inégalités territoriales déjà préoccupantes.")]
T += [(l, t) for l, t in (('ja', '土曜日にうちに来てください。三時に始まります。駅の近くに住んでいます。いっしょに映画を見て、ピザを食べましょう。'), ('zh', '虽然有人认为市中心应该禁止汽车进入，但是我觉得这样做会给老人带来很多不便。首先，公共交通还不够发达；其次，商店的生意也会受到影响。'), ('th', 'วันเสาร์มาบ้านฉันนะ มาตอนบ่ายสามโมง บ้านฉันอยู่ใกล้สถานีรถไฟ เราจะดูหนังและกินพิซซ่าด้วยกัน'), ('hi', 'शनिवार को मेरे घर आओ। तीन बजे आना। मैं स्टेशन के पास रहता हूँ। हम साथ में फ़िल्म देखेंगे और पिज़्ज़ा खाएँगे।'), ('ar', 'تعال إلى بيتي يوم السبت في الساعة الثالثة. أسكن قرب المحطة. سنشاهد فيلمًا ونأكل البيتزا معًا.'), ('ru', 'Приходи ко мне в субботу в три часа. Я живу рядом с вокзалом. Мы посмотрим фильм и съедим пиццу.'))]
for l, t in T: print('TEMOIN', l, len(decoupe(t, freq(l))), '/'.join(decoupe(t, freq(l)))[:200], round(float(np.r_[np.array(traits(t, freq(l))) - np.array(RR[l]), 1] @ k), 3), np.round(traits(t, freq(l)), 4).tolist())
p = ap(k, X, list(range(9)))
print('PRED', {l: [(q, int(((L==l)&(np.floor(Y)==q)).sum()), round(float(p[(L==l)&(np.floor(Y)==q)].mean()), 2), round(float(p[(L==l)&(np.floor(Y)==q)].std()), 2)) for q in range(6) if ((L==l)&(np.floor(Y)==q)).sum() > 10] for l in SETS})

B = {(x['link'], x['question_number']): x for x in map(json.loads, open(hf_hub_download('facebook/belebele', 'data/eng_Latn.jsonl', repo_type='dataset')))}
from galicien import passage
for l in open('tools/niveau/belebele.tsv'):
    c, u = l.rstrip('\n').split('\t'); u, k = u.rsplit('#', 1); x = B[(u, int(k))]; g = passage(x['flores_passage'])
    print('GALICIEN', c, '|', x['question'], '|', ' | '.join([x['mc_answer' + x['correct_answer_num']]] + [x[f'mc_answer{j}'] for j in range(1, 5) if str(j) != x['correct_answer_num']]), '||', ' '.join(g) if g else 'MANQUE ' + x['flores_passage'])
