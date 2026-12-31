"""Extensions › Traduction, paire par paire : le meilleur modèle libre de chaque langue vers l'anglais et de l'anglais vers elle, puis, pour chaque
paire, le modèle direct ou le passage par l'anglais (chrF sur FLORES-200, CC BY-SA). Comparés à M2M-100, SMaLL-100 (MIT) et MADLAD-400.
  python tools/paires.py anglais <langue>      -> meilleurs modèles <-> anglais, dans out/
  python tools/paires.py vers <langue cible>   -> toutes les paires vers elle (hyp/ : phrases passées en anglais ; en/ : modèle anglais -> cible)"""
import sys, os, re, json, time, glob, shutil, tarfile, urllib.request
sys.path.insert(0, 'tools/mt_runtime')
A = {'en':'en eng','fr':'fr fra','es':'es spa','it':'it ita','de':'de deu','pt':'pt por','nl':'nl nld','ru':'ru rus','sv':'sv swe','uk':'uk ukr','ca':'ca cat','el':'el ell','pl':'pl pol','ro':'ro ron','cs':'cs ces','ar':'ar ara','he':'he heb','fa':'fa fas pes','zh':'zh zho cmn','ja':'ja jpn jap','ko':'ko kor','th':'th tha','tr':'tr tur','hi':'hi hin','fi':'fi fin','hr':'hr hrv hbs sh','bg':'bg bul','hu':'hu hun','da':'da dan','id':'id ind','gl':'gl glg','no':'no nob nor nb','vi':'vi vie','sk':'sk slk','sl':'sl slv','et':'et est','lv':'lv lav','lt':'lt lit'}
F = dict(en='eng_Latn',fr='fra_Latn',es='spa_Latn',it='ita_Latn',de='deu_Latn',pt='por_Latn',nl='nld_Latn',ru='rus_Cyrl',sv='swe_Latn',uk='ukr_Cyrl',ca='cat_Latn',el='ell_Grek',pl='pol_Latn',ro='ron_Latn',cs='ces_Latn',ar='arb_Arab',he='heb_Hebr',fa='pes_Arab',zh='zho_Hans',ja='jpn_Jpan',ko='kor_Hang',th='tha_Thai',tr='tur_Latn',hi='hin_Deva',fi='fin_Latn',hr='hrv_Latn',bg='bul_Cyrl',hu='hun_Latn',da='dan_Latn',id='ind_Latn',gl='glg_Latn',no='nob_Latn',vi='vie_Latn',sk='slk_Latn',sl='slv_Latn',et='est_Latn',lv='lvs_Latn',lt='lit_Latn')
T = {'ro':['ron'],'ar':['ara','arb'],'fa':['pes','fas','fa','pes_Arab'],'zh':['cmn_Hans','zho_Hans','cmn','zho'],'ca':['cat'],'pt':['por','pob','pt_BR'],'uk':['ukr'],'ru':['rus'],'pl':['pol'],'cs':['ces'],'sv':['swe'],'nl':['nld'],'tr':['tur'],'th':['tha'],'ja':['jpn'],'ko':['kor'],'he':['heb'],'el':['ell'],'hi':['hin','hin_Deva'],'fi':['fin'],'hr':['hrv','srp_Latn','hbs_Latn'],'bg':['bul'],'hu':['hun'],'da':['dan'],'id':['ind'],'gl':['glg'],'no':['nob','nor'],'vi':['vie'],'sk':['slk'],'sl':['slv'],'et':['est'],'lv':['lav'],'lt':['lit']}
G = {'ru':'zle sla','uk':'zle sla','pl':'zlw sla','cs':'zlw sla','sv':'gmq gem','nl':'gmw gem','de':'gmw gem','ro':'itc roa ROMANCE','ca':'itc roa ROMANCE','pt':'itc roa ROMANCE','fr':'itc roa','es':'itc roa','it':'itc roa','ar':'sem','he':'sem','fa':'iir ira','tr':'trk','ja':'jpx','th':'tai','ko':'kor','zh':'sit zho','el':'grk','hi':'inc iir','fi':'fiu urj','hr':'zls sla sh','bg':'zls sla','hu':'fiu urj','da':'gmq gem','id':'map pqe poz','gl':'itc roa ROMANCE','no':'gmq gem','vi':'aav','sk':'zlw sla ces_slk','sl':'zls sla','et':'fiu urj','lv':'bat','lt':'bat'}
N = 100
def flores(l):
    if not os.path.exists('flores200_dataset'):
        urllib.request.urlretrieve('https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz', 'f.tgz'); tarfile.open('f.tgz').extractall('.')
    x = open(glob.glob(f'flores200_dataset/devtest/{F[l]}*')[0], encoding='utf-8').read().split('\n'); return x[3:3 + 9 * N:9]
def chrf(h, l):
    from sacrebleu.metrics import CHRF
    return round(CHRF().corpus_score(h, [flores(l)[:len(h)]]).score, 1)
def size(d): return sum(os.path.getsize(f) for f in glob.glob(d + '/*'))
def convert(name, out):
    import torch
    if not hasattr(torch, '_vieux'):
        torch._vieux = torch.load; torch.load = lambda *a, **k: torch._vieux(*a, **{**k, 'weights_only': False})
    from huggingface_hub import snapshot_download, model_info
    from ctranslate2.converters import TransformersConverter
    src = snapshot_download(name, ignore_patterns=['*.h5', '*.ot', '*.msgpack']); TransformersConverter(src).convert(out, quantization='int8', force=True)
    try: lic = model_info(name).card_data.get('license') or '?'
    except Exception: lic = '?'
    for f in ('source.spm', 'target.spm'): shutil.copy(f'{src}/{f}', f'{out}/{f}')
    v = json.load(open(f'{src}/vocab.json', encoding='utf-8')); pre = {}
    for l, c in A.items():
        for t in T.get(l, []) + c.split():
            if f'>>{t}<<' in v: pre[l] = f'>>{t}<<'; break
    json.dump({'kind':'marian','source_spm':'source.spm','target_spm':'target.spm','prefix':pre,'model':name,'licence':lic}, open(f'{out}/mt.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
    return pre
class Tr:
    def __init__(s, d):
        import ctranslate2, sentencepiece as sp
        s.c = json.load(open(d + '/mt.json')); s.m = ctranslate2.Translator(d, 'cpu', compute_type='int8', intra_threads=4); s.a, s.b = sp.SentencePieceProcessor(d + '/' + s.c['source_spm']), sp.SentencePieceProcessor(d + '/' + s.c['target_spm'])
    def __call__(s, xs, a, b):
        k = s.c['kind']; dec = lambda t: s.b.decode([w for w in t if not re.match(r'^(<(?!unk).*>|__\w+__)$', w)])
        if k == 'madlad': src, pre = [['▁', f'<2{b}>'] + s.a.encode(x, out_type=str) + ['</s>'] for x in xs], None
        elif k == 'm2m': src, pre = [[f'__{a}__'] + s.a.encode(x, out_type=str) + ['</s>'] for x in xs], [[f'__{b}__']] * len(xs)
        elif k == 'small': src, pre = [[f'__{b}__'] + s.a.encode(x, out_type=str) + ['</s>'] for x in xs], None
        else: src, pre = [([s.c['prefix'][b]] if b in s.c['prefix'] else []) + s.a.encode(x, out_type=str) + ['</s>'] for x in xs], None
        r = s.m.translate_batch(src, target_prefix=pre, beam_size=2 if k == 'madlad' else 4, max_batch_size=16, max_decoding_length=256, no_repeat_ngram_size=0 if k == 'madlad' else 6)
        return [dec(x.hypotheses[0]) for x in r]
def cands(a, b):
    from huggingface_hub import HfApi
    x = b if a == 'en' else a; big = 'tc-(?:base|big)-|tc-bible-big-'; codes = '|'.join(A[x].split() + G.get(x, '').split()); out = []
    for m in HfApi().list_models(author='Helsinki-NLP', limit=5000):
        n = m.id.split('/')[1]; y = re.match(rf'opus-mt-(?:{big})?(.+)-([^-]+)$', n)
        if not y: continue
        s, t = y[1], y[2]; en = lambda g: g in ('en', 'eng') or 'eng' in g.split('_'); me = lambda g: re.fullmatch(codes, g, re.I) or x == 'th' and g == 'mul' or any(c in g.split('_') for c in A[x].split()[1:])
        if (en(s) and me(t) if a == 'en' else me(s) and en(t)): out.append(m.id)
    if x == 'ja': out += ['Mitsua/elan-mt-bt-en-ja', 'staka/fugumt-en-ja'] if a == 'en' else ['Mitsua/elan-mt-bt-ja-en', 'staka/fugumt-ja-en']
    return sorted(set(out), key=lambda n: ('bible' in n, len(n)))[:9]
def best(names, a, b, dst):
    xs, res = flores(a), []
    for n in names:
        try:
            shutil.rmtree('tmp', True); pre = convert(n, 'tmp')
            if len(pre) > 1 and b not in pre: print('SANS JETON', n, b, pre); continue
            t = time.time(); h = Tr('tmp')(xs, a, b); s = chrf(h, b); mb = size('tmp') / 1e6
            print(f'ESSAI {a}>{b} {n} chrF {s} {mb:.0f} Mo {time.time()-t:.0f} s | {h[0][:110]}', flush=True); res.append((s, mb, n, h))
        except Exception as e: print('ECHEC', n, repr(e)[:160], flush=True); continue
        # Trois fois plus gros pour moins d'un point : le petit
        v = lambda r: r[0] - (1.0 if r[1] > 150 else 0)
        if v(res[-1]) >= max(map(v, res)): shutil.rmtree(dst, True); shutil.copytree('tmp', dst); top = res[-1]
        os.system('rm -rf ~/.cache/huggingface/hub/models--*')
    return top if res else None
if __name__ == '__main__':
    os.makedirs('out', exist_ok=True); x = sys.argv[2]
    if sys.argv[1] == 'anglais':
        r = {}
        for a, b in ((x, 'en'), ('en', x)):
            t = best(cands(a, b), a, b, f'out/opus-{a}-{b}')
            if t:
                print(f'CHOIX {a}>{b} {t[2]} {t[0]} {t[1]:.0f} Mo', flush=True); r[f'{a}-{b}'] = {'model': t[2], 'chrf': t[0], 'mo': t[1]}
                if b == 'en': json.dump(t[3], open(f'out/hyp-{x}.json', 'w'))
        json.dump(r, open(f'out/anglais-{x}.json', 'w'))
    else:
        from huggingface_hub import HfApi
        en = Tr(f'en/opus-en-{x}') if x != 'en' else None; ids = [m.id for m in HfApi().list_models(author='Helsinki-NLP', limit=5000)]; R = {}
        multi = {k: Tr(k) for k in ('m2m', 'small', 'madlad') if os.path.exists(k)}
        for a in A:
            if a == x: continue
            e = R.setdefault(f'{a}-{x}', {})
            if en and a != 'en' and os.path.exists(f'hyp/hyp-{a}.json'): e['pivot'] = chrf(en(json.load(open(f'hyp/hyp-{a}.json')), 'en', x), x)
            if a != 'en' and en:
                ns = [i for i in ids if (y := re.fullmatch(r'Helsinki-NLP/opus-mt-(?:tc-(?:base|big)-)?(\w+)-(\w+)', i)) and y[1].lower() in A[a].split() and y[2].lower() in A[x].split()]
                t = best(ns, a, x, f'direct/opus-{a}-{x}') if ns else None
                if t:
                    e['direct'], e['model'], e['mo'] = t[0], t[2], t[1]
                    if t[0] >= e.get('pivot', 0) - 1.5: shutil.copytree(f'direct/opus-{a}-{x}', f'out/opus-{a}-{x}'); e['garde'] = True
                    shutil.rmtree(f'direct/opus-{a}-{x}', True)
            for k, m in multi.items():
                try:
                    n = N; t0 = time.time(); e[k] = chrf(m(flores(a)[:n], a, x), x); e[k + '_s'] = round((time.time() - t0) / n, 2)
                except Exception as q: print('ECHEC', k, a, x, repr(q)[:200])
            print('PAIRE', a, x, json.dumps(e), flush=True)
        json.dump(R, open(f'out/vers-{x}.json', 'w'))
