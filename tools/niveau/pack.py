"""Paquet du test de niveau d'une langue : niveau-<l>.ctn.
Questions A1, A2, B1 et C2 : écrites pour Cartouche (tools/niveau/items). B2 et C1 : Belebele (Meta, CC BY-SA 4.0), lues par les voix de FLEURS et 2M-Belebele."""
import io, json, os, re, subprocess, sys, wave, zipfile
import numpy as np, soundfile as sf
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
L = sys.argv[1]; FL = dict(en='eng_Latn', fr='fra_Latn', es='spa_Latn', it='ita_Latn', de='deu_Latn', pt='por_Latn')[L]
K = {'en': ('a', 'af_heart', 'am_michael'), 'fr': ('f', 'ff_siwis', None), 'es': ('e', 'ef_dora', 'em_alex'), 'it': ('i', 'if_sara', 'im_nicola'), 'pt': ('p', 'pf_dora', 'pm_alex')}
# Voix Coqui (Apache 2.0 et BSD), apprises sur des données libres : Thorsten (CC0), CSS10 (domaine public)
P = {'fr': (None, 'tts_models/fr/css10/vits'), 'de': ('tts_models/de/css10/vits-neon', 'tts_models/de/thorsten/vits')}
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
    from TTS.api import TTS
    n = P[L][0 if g == 'F' else 1]
    if n not in _p: _p[n] = TTS(n, progress_bar=False)
    m = _p[n].synthesizer.tts_model; m.length_scale = 1 / v
    return rs(np.array(_p[n].tts(t), 'float32'), _p[n].synthesizer.output_sample_rate)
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
# Contrôle : une reconnaissance vocale indépendante entend-elle le texte prévu ?
from faster_whisper import WhisperModel
M = WhisperModel('large-v3-turbo', compute_type='int8'); mots = lambda s: re.findall(r"[^\W_]+", s.lower())
def wer(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j-1] + 1, p + (x != y))
    return d[-1] / max(1, len(a))
entend = lambda f: ' '.join(x.text for x in M.transcribe(f, language=L, condition_on_previous_text=False)[0])
t = pq.ParquetFile(hf_hub_download('facebook/2M-Belebele', f'data/lang={FL}/{FL}.parquet', repo_type='dataset')); want = {(u, k): i for i, u, k in V}
for b in t.iter_batches(batch_size=4, columns=['link', 'question_number', 'audio_segments', 'flores_sentences']):
    k = list(zip(b.column(0).to_pylist(), b.column(1).to_pylist()))
    for j, key in enumerate(k):
        if key not in want: continue
        seg = b.column(2)[j].as_py(); ph = b.column(3)[j].as_py(); m = []; notes = []; genre = None
        for s, t_ in zip(seg, ph):
            best = None
            for a in s:  # la prise la mieux comprise ; à égalité, la voix du même genre
                sr = a['audio']['sampling_rate']; x = np.array(a['audio']['wav'], 'float32'); x = x / (np.sqrt(np.mean(x**2)) + 1e-6) * .06
                e = np.flatnonzero(np.abs(x) > .012); x = np.clip(x[max(0, e[0] - sr // 10):e[-1] + sr // 5], -1, 1); sf.write('w/_.wav', x, sr)
                r = wer(mots(t_), mots(entend('w/_.wav'))) + (.06 if genre and a['gender'] != genre else 0)
                if best is None or r < best[0]: best = (r, rs(x, sr), a['gender'])
            if best[0] > .3: print('SYNTHESE', want[key], round(best[0], 2), t_[:90]); best = (0, dire(t_, 'F' if genre == 'FEMALE' else 'M', 1), genre)
            genre = genre or best[2]; m.append(best[1]); notes.append(round(best[0], 2))
        print('PRISES', want[key], notes)
        ecrit(want[key], m, .35)
for q in Q:
    if q['ecoute']:
        e = entend(f"w/{q['id']}.ogg"); r = wer(mots(q['texte']), mots(e)); q['secondes'] = round(sf.info(f"w/{q['id']}.wav").duration, 1)
        print(f"WER {q['id']} {r:.2f} {q['secondes']}s" + (f" | {q['texte']} | {e}" if r > .12 else ''), flush=True)
# Un seul fichier : « CTNV1 », longueur de l'en-tête (4 octets), en-tête JSON compressé (questions, place de chaque son), puis les sons bout à bout
import gzip, struct
at, sons = 0, []
for q in Q:
    if q['ecoute']: b = open(f"w/{q['son']}", 'rb').read(); q['son'] = [at, len(b)]; at += len(b); sons.append(b)
h = gzip.compress(json.dumps({'v': 1, 'langue': L, 'questions': Q, 'sujets': W}, ensure_ascii=False).encode(), mtime=0)
open(f'niveau-{L}.ctn', 'wb').write(b'CTNV1' + struct.pack('<I', len(h)) + h + b''.join(sons))
print('TAILLE', L, os.path.getsize(f'niveau-{L}.ctn'), len(Q), 'sujets', len(W))
