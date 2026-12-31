"""Compare des modèles de reconnaissance vocale (sherpa-onnx) sur les langues des packs que Parakeet ne connaît pas.
Extraits : FLEURS, jeu de test (Google, CC BY 4.0). Mesure : erreurs de caractères (CER), et vitesse."""
import csv, glob, os, re, sys, tarfile, time, unicodedata
import numpy as np, sherpa_onnx, soundfile as sf
from huggingface_hub import hf_hub_download, HfApi
L, N = sys.argv[1], int(sys.argv[2])
CODE = {'hi':'hi_in','ar':'ar_eg','he':'he_il','fa':'fa_ir','zh':'cmn_hans_cn','ja':'ja_jp','ko':'ko_kr','th':'th_th','tr':'tr_tr','ca':'ca_es','da':'da_dk','fi':'fi_fi','hu':'hu_hu','sk':'sk_sk','bg':'bg_bg','hr':'hr_hr','sl':'sl_si','et':'et_ee','lv':'lv_lv','lt':'lt_lt','mt':'mt_mt','no':'nb_no','vi':'vi_vn','id':'id_id','is':'is_is','gl':'gl_es','sv':'sv_se','cs':'cs_cz','ro':'ro_ro','uk':'uk_ua','el':'el_gr','pl':'pl_pl'}[L]
PARAKEET = {'da','fi','hu','sk','bg','hr','sl','et','lv','lt','mt','sv','cs','ro','uk','el','pl'}
tsv = hf_hub_download('google/fleurs', f'data/{CODE}/test.tsv', repo_type='dataset')
tar = hf_hub_download('google/fleurs', f'data/{CODE}/audio/test.tar.gz', repo_type='dataset')
os.makedirs('son', exist_ok=True); tarfile.open(tar).extractall('son')
wav = {os.path.basename(p): p for p in glob.glob('son/**/*.wav', recursive=True)}
COURT = len(sys.argv) > 3
rows = [r for r in csv.reader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if r[1] in wav and (not COURT or sf.info(wav[r[1]]).duration < 9)][:N]
def norm(s):
    s = unicodedata.normalize('NFKC', s.lower())
    s = re.sub('[\u064b-\u065f\u0670\u0591-\u05c7\u200c\u200d]', '', s)
    return ''.join(c for c in s if c.isalnum() or unicodedata.category(c).startswith('M'))
def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j-1] + (x != y)))
        p = q
    return p[-1]
def files(repo):
    return {f.rfilename: f.size for f in HfApi().model_info(repo, files_metadata=True).siblings if f.rfilename.endswith(('.onnx','.txt','.weights')) }
def get(repo, *names): return [hf_hub_download(repo, n) for n in names]
M = {}
if L in PARAKEET:
    e, d, j, t = get('csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8', 'encoder.int8.onnx', 'decoder.int8.onnx', 'joiner.int8.onnx', 'tokens.txt')
    M['parakeet'] = lambda: sherpa_onnx.OfflineRecognizer.from_transducer(encoder=e, decoder=d, joiner=j, tokens=t, model_type='nemo_transducer', num_threads=4)
for size in () if L in PARAKEET else ('small', 'turbo'):
    repo = f'csukuangfj/sherpa-onnx-whisper-{size}'
    print('FICHIERS', repo, files(repo), flush=True)
    e, d, t = get(repo, f'{size}-encoder.int8.onnx', f'{size}-decoder.int8.onnx', f'{size}-tokens.txt')
    M[f'whisper-{size}'] = lambda e=e, d=d, t=t: sherpa_onnx.OfflineRecognizer.from_whisper(encoder=e, decoder=d, tokens=t, language=L, task='transcribe', num_threads=4)
if L in ('zh', 'ja', 'ko'):
    repo = 'csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
    print('FICHIERS', repo, files(repo), flush=True)
    m, t = get(repo, 'model.int8.onnx', 'tokens.txt')
    M['sensevoice'] = lambda: sherpa_onnx.OfflineRecognizer.from_sense_voice(model=m, tokens=t, language=L, use_itn=True, num_threads=4)
if L == 'vi':
    for repo in ('csukuangfj/sherpa-onnx-zipformer-vi-int8-2025-04-20', 'csukuangfj2/sherpa-onnx-zipformer-vi-30M-int8-2026-02-09', 'csukuangfj2/sherpa-onnx-moonshine-base-vi-quantized-2026-02-27'):
        try:
            print('FICHIERS', repo, HfApi().model_info(repo, files_metadata=True).siblings, flush=True)
            fs = [f.rfilename for f in HfApi().model_info(repo).siblings]; p_ = lambda k: hf_hub_download(repo, next(f for f in fs if k in f and f.endswith('.onnx')))
            try: print('README', open(hf_hub_download(repo, 'README.md')).read()[:900], flush=True)
            except Exception: pass
            if 'zipformer' not in repo: continue
            M[repo.split('sherpa-onnx-')[1]] = lambda e=p_('encoder'), d=p_('decoder'), j=p_('joiner'), t=hf_hub_download(repo, 'tokens.txt'): sherpa_onnx.OfflineRecognizer.from_transducer(encoder=e, decoder=d, joiner=j, tokens=t, num_threads=4)
        except Exception as q: print('ECHEC', repo, repr(q)[:300], flush=True)
for name, make in M.items():
    r = make(); err = tot = 0; each = []; loops = 0; dur = el = 0.0
    for k, row in enumerate(rows):
        a, sr = sf.read(wav[row[1]], dtype='float32')
        t0 = time.time(); s = r.create_stream(); (s.set_option('max_tokens_per_second', '30') if 'whisper' in name else None); s.accept_waveform(sr, a); r.decode_stream(s); el += time.time() - t0; dur += len(a) / sr
        ref, hyp = norm(row[2]), norm(re.sub(r'(.{2,40}?)\1{5,}', r'\1', s.result.text, flags=re.S)); loops += re.search(r'(.{2,40}?)\1{5,}', s.result.text, re.S) is not None
        d = dist(ref, hyp); err += d; tot += len(ref); each.append(d / len(ref))
        if COURT and d > 0.25 * len(ref) and k < 25: print('ECART', name, '| REF', row[2], '| LU', s.result.text, flush=True)
        if k < 2 or (L == 'hi' and d > .5 * len(ref)): print('  ', name, '| REF', row[2], '| LU', s.result.text, *([list(s.result.tokens)[:8], list(s.result.timestamps)[:8]] if name == 'sensevoice' else []), flush=True)
    print(f'RESULTAT {L} {name} CER {100*err/tot:.1f} % ({len(rows)} extraits, médian {100*sorted(each)[len(each)//2]:.1f} %, {loops} en boucle, {sum(x > .5 for x in each)} ratés) vitesse {dur/el:.1f}x', flush=True)
