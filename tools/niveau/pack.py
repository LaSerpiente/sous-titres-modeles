"""Paquet du test de niveau d'une langue : niveau-<l>.zip (test.json et un .ogg par question d'écoute).
Questions A1, A2, B1 et C2 : écrites pour Cartouche (tools/niveau/items). B2 et C1 : Belebele (Meta, CC BY-SA 4.0), lues par les voix de FLEURS et 2M-Belebele."""
import io, json, os, re, subprocess, sys, wave, zipfile
import numpy as np, soundfile as sf
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
L = sys.argv[1]; FL = dict(en='eng_Latn', fr='fra_Latn', es='spa_Latn', it='ita_Latn', de='deu_Latn', pt='por_Latn')[L]
K = {'en': ('a', 'af_heart', 'am_michael'), 'fr': ('f', 'ff_siwis', None), 'es': ('e', 'ef_dora', 'em_alex'), 'it': ('i', 'if_sara', 'im_nicola')}
P = {'fr': (None, 'fr/fr_FR/tom/medium/fr_FR-tom-medium'), 'de': ('de/de_DE/kerstin/low/de_DE-kerstin-low', 'de/de_DE/thorsten/high/de_DE-thorsten-high'), 'pt': ('pt/pt_BR/', 'pt/pt_PT/tugão/medium/pt_PT-tugão-medium')}
NIV = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']; LENT = {0: .86, 1: .92, 2: 1.0, 5: 1.0}
os.makedirs('w', exist_ok=True); SR = 24000
def rs(x, sr):
    return x if sr == SR else np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x).astype('float32')
_k = {}; _p = {}
def dire(t, g, v):
    k = K.get(L); voix = k and k[1 if g == 'F' else 2]
    if voix:
        from kokoro import KPipeline
        kp = _k.get(0) or _k.setdefault(0, KPipeline(lang_code=k[0], repo_id='hexgrad/Kokoro-82M'))
        return np.concatenate([a.numpy() for _, _, a in kp(t, voice=voix, speed=v)])
    from piper import PiperVoice, SynthesisConfig
    n = P[L][0 if g == 'F' else 1]
    if n not in _p:
        m = hf_hub_download('rhasspy/piper-voices', n + '.onnx'); c = hf_hub_download('rhasspy/piper-voices', n + '.onnx.json'); _p[n] = PiperVoice.load(m, c)
        print('CARTE', n, open(hf_hub_download('rhasspy/piper-voices', n.rsplit('/', 1)[0] + '/MODEL_CARD')).read().replace('\n', ' ')[:500])
    b = io.BytesIO(); w = wave.open(b, 'wb'); _p[n].synthesize_wav(t, w, syn_config=SynthesisConfig(length_scale=1 / v)); w.close(); b.seek(0)
    x, sr = sf.read(b, dtype='float32'); return rs(x, sr)
def ecrit(i, morceaux, pause):
    s = []
    for m in morceaux: s += [m, np.zeros(int(SR * pause), 'float32')]
    sf.write(f'w/{i}.wav', np.concatenate([np.zeros(int(SR * .25), 'float32')] + s[:-1]), SR)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'w/{i}.wav', '-af', 'highpass=f=70,loudnorm=I=-18:TP=-2:LRA=7', '-ac', '1', '-ar', '48000', '-c:a', 'libopus', '-b:a', '28k', f'w/{i}.ogg'], check=True)
Q, W, n = [], [], {}
def num(c): n[c] = n.get(c, 0) + 1; return f'{c}-{n[c]}'
for l in open(f'tools/niveau/items/{L}.txt', encoding='utf-8'):
    p = l.rstrip('\n').split('|'); c = p[0]
    if c[0] == 'W': W.append({'id': num(c), 'palier': int(c[1]), 'sujet': p[1]}); continue
    i, niv = num(c), NIV.index(c[1:]); q = {'id': i, 'ecoute': c[0] == 'E', 'niveau': niv, 'texte': p[1], 'question': p[2], 'reponses': p[3:]}
    if c[0] == 'E':
        r = re.findall(r'([FM]): (.*?)(?= [FM]: |$)', p[1]); ecrit(i, [dire(t, g, LENT[niv]) for g, t in r], .45); q['son'] = i + '.ogg'
        q['texte'] = ('\n'.join('– ' + t for _, t in r)) if len(r) > 1 else r[0][1]
    Q.append(q)
B = {(x['link'], x['question_number']): x for x in map(json.loads, open(hf_hub_download('facebook/belebele', f'data/{FL}.jsonl', repo_type='dataset')))}
V = []
for l in open('tools/niveau/belebele.tsv'):
    c, u = l.rstrip('\n').split('\t'); u, k = u.rsplit('#', 1); x = B[(u, int(k))]; i = num(c); o = int(x['correct_answer_num'])
    sq = lambda s: re.sub(r'\s+', ' ', s).strip()
    q = {'id': i, 'ecoute': c[0] == 'E', 'niveau': NIV.index(c[1:]), 'texte': sq(x['flores_passage']), 'question': sq(x['question']), 'reponses': [sq(x[f'mc_answer{j}']) for j in [o] + [j for j in range(1, 5) if j != o]], 'source': u}
    if c[0] == 'E': V.append((i, u, int(k))); q['son'] = i + '.ogg'
    Q.append(q)
t = pq.ParquetFile(hf_hub_download('facebook/2M-Belebele', f'data/lang={FL}/{FL}.parquet', repo_type='dataset')); want = {(u, k): i for i, u, k in V}
for b in t.iter_batches(batch_size=4, columns=['link', 'question_number', 'audio_segments']):
    k = list(zip(b.column(0).to_pylist(), b.column(1).to_pylist()))
    for j, key in enumerate(k):
        if key not in want: continue
        seg = b.column(2)[j].as_py(); from collections import Counter
        g = Counter(a['gender'] for s in seg for a in {a['gender']: a for a in s}.values()).most_common(1)[0][0]; m = []
        for s in seg:
            c = [a for a in s if a['gender'] == g] or s; x = np.array(max(c, key=lambda a: np.sqrt(np.mean(np.square(a['audio']['wav']))))['audio']['wav'], 'float32'); sr = c[0]['audio']['sampling_rate']
            x = x / (np.sqrt(np.mean(x**2)) + 1e-6) * .06; e = np.flatnonzero(np.abs(x) > .012); x = x[max(0, e[0] - sr // 10):e[-1] + sr // 5]; m.append(rs(np.clip(x, -1, 1), sr))
        ecrit(want[key], m, .35)
# Contrôle : une reconnaissance vocale indépendante entend-elle le texte prévu ?
from faster_whisper import WhisperModel
M = WhisperModel('large-v3-turbo', compute_type='int8'); mots = lambda s: re.findall(r"[^\W_]+", s.lower())
def wer(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j-1] + 1, p + (x != y))
    return d[-1] / max(1, len(a))
for q in Q:
    if q['ecoute']:
        e = ' '.join(s.text for s in M.transcribe(f"w/{q['id']}.ogg", language=L)[0]); r = wer(mots(q['texte']), mots(e)); q['secondes'] = round(sf.info(f"w/{q['id']}.wav").duration, 1)
        print(f"WER {q['id']} {r:.2f} {q['secondes']}s" + (f" | {q['texte']} | {e}" if r > .12 else ''), flush=True)
json.dump({'v': 1, 'langue': L, 'questions': Q, 'sujets': W}, open('w/test.json', 'w', encoding='utf-8'), ensure_ascii=False)
with zipfile.ZipFile(f'niveau-{L}.zip', 'w', zipfile.ZIP_STORED) as z:
    z.write('w/test.json', 'test.json', zipfile.ZIP_DEFLATED)
    for q in Q:
        if q['ecoute']: z.write(f"w/{q['son']}", q['son'])
print('TAILLE', L, os.path.getsize(f'niveau-{L}.zip'), len(Q))
