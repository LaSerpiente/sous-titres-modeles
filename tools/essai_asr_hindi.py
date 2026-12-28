"""Reconnaissance vocale en hindi : IndicConformer (AI4Bharat, MIT) et Omnilingual ASR (Meta, Apache 2.0) contre Whisper small, sur 60 extraits FLEURS."""
import csv, glob, os, re, shutil, sys, tarfile, time, traceback, unicodedata
import numpy as np, onnx, sherpa_onnx, soundfile as sf
from huggingface_hub import HfApi, hf_hub_download, snapshot_download
N = 60
tsv = hf_hub_download('google/fleurs', 'data/hi_in/test.tsv', repo_type='dataset')
tarfile.open(hf_hub_download('google/fleurs', 'data/hi_in/audio/test.tar.gz', repo_type='dataset')).extractall('son')
wav = {os.path.basename(p): p for p in glob.glob('son/**/*.wav', recursive=True)}
rows = [r for r in csv.reader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if r[1] in wav][:N]
def norm(s, sp=False):
    s = re.sub('[\u200c\u200d]', '', unicodedata.normalize('NFKC', s.lower())).replace('\u2581', ' ')
    return ''.join(c if c.isalnum() or unicodedata.category(c).startswith('M') else ' ' for c in s).split() if sp else ''.join(c for c in s if c.isalnum() or unicodedata.category(c).startswith('M'))
def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j-1] + (x != y)))
        p = q
    return p[-1]
def prepared(repo, name):
    d = f'm/{name}'; snapshot_download(repo, local_dir=d, allow_patterns=['*.txt', '*.json', '*.md', '*int8.onnx', '*.yaml', 'LICENSE*'])
    print('DOSSIER', repo, [(os.path.relpath(p, d), os.path.getsize(p)) for p in glob.glob(d + '/**/*', recursive=True) if os.path.isfile(p)])
    f = glob.glob(d + '/**/*int8.onnx', recursive=True)[0]
    m = onnx.load(f, load_external_data=False)
    print('META', name, {p.key: p.value[:80] for p in m.metadata_props}, 'ENTREES', [(i.name, [x.dim_param or x.dim_value for x in i.type.tensor_type.shape.dim]) for i in m.graph.input], 'SORTIES', [(i.name, [x.dim_param or x.dim_value for x in i.type.tensor_type.shape.dim]) for i in m.graph.output])
    t = [p for p in glob.glob(d + '/**/*', recursive=True) if re.search(r'(tokens|vocab)', os.path.basename(p))]
    for p in t: print('  ', p, repr(open(p, encoding='utf-8').read()[:200]))
    print('  README', repr(open(d + '/README.md', encoding='utf-8').read()[:1500]) if os.path.exists(d + '/README.md') else '')
    return d, f, t
M = {}
for repo, name in (('OpenVoiceOS-Model-Exports/ai4bharat-indicconformer-hi-onnx', 'indic'), ('meetsync/indic-conformer-onnx-sherpa', 'indic-multi')):
    try:
        d, f, t = prepared(repo, name)
        if name == 'indic':
            # Les renseignements que sherpa-onnx attend dans le modèle, et sa liste de morceaux de mots
            m = onnx.load(f); have = {q.key for q in m.metadata_props}
            for k, v in (('vocab_size', '257'), ('normalize_type', 'per_feature'), ('subsampling_factor', '4'), ('model_type', 'EncDecCTCModelBPE'), ('version', '1'), ('model_author', 'ai4bharat'), ('url', 'https://huggingface.co/ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large')):
                if k not in have: q = m.metadata_props.add(); q.key = k; q.value = v
            f = d + '/pret.onnx'; onnx.save(m, f)
            v = [l.rstrip('\n') for l in open(d + '/vocab.txt', encoding='utf-8')]
            if len(v[0].split(' ')) < 2: v = [f'{x} {i}' for i, x in enumerate(v)]
            v = [re.sub(r'^<blank>|^<blk>', '<blk>', x) for x in v]
            if len(v) < 257: v.append(f'<blk> {len(v)}')
            print('MORCEAUX', len(v), v[:6], v[-4:]); open(d + '/tokens.txt', 'w', encoding='utf-8').write('\n'.join(v) + '\n'); t = [d + '/tokens.txt']
        M[name] = lambda f=f, t=t: sherpa_onnx.OfflineRecognizer.from_nemo_ctc(model=f, tokens=[x for x in t if x.endswith('.txt')][0], num_threads=4)
    except Exception: traceback.print_exc()
try:
    d, f, t = prepared('csukuangfj/sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12', 'omni')
    M['omnilingual-300M'] = lambda f=f, t=t: sherpa_onnx.OfflineRecognizer.from_omnilingual_asr_ctc(model=f, tokens=[x for x in t if x.endswith('.txt')][0], num_threads=4)
except Exception: traceback.print_exc()
for name, make in M.items():
    try: r = make()
    except Exception as e: print('REFUS', name, e, flush=True); continue
    e1 = t1 = e2 = t2 = 0; dur = el = 0.0; each = []
    for k, row in enumerate(rows):
        a, sr = sf.read(wav[row[1]], dtype='float32'); t0 = time.time(); s = r.create_stream(); s.accept_waveform(sr, a); r.decode_stream(s); el += time.time() - t0; dur += len(a) / sr
        ref, hyp = norm(row[2]), norm(s.result.text); d = dist(ref, hyp); e1 += d; t1 += len(ref); each.append(d / len(ref))
        w, h = norm(row[2], True), norm(s.result.text, True); e2 += dist(w, h); t2 += len(w)
        if k < 4: print('  ', name, '| REF', row[2], '| LU', s.result.text, '|', list(s.result.tokens)[:10], [round(x, 2) for x in list(s.result.timestamps)[:10]], flush=True)
    print(f'RESULTAT {name} CER {100*e1/t1:.1f} % mots {100*e2/t2:.1f} % médian {100*sorted(each)[len(each)//2]:.1f} % ratés {sum(x > .5 for x in each)} vitesse {dur/el:.1f}x', flush=True)
