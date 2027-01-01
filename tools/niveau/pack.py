"""Paquet du test de niveau d'une langue : niveau-<l>.ctn.
Questions A1, A2, B1 et C2 : écrites pour Cartouche (tools/niveau/items). B2 et C1 : Belebele (Meta, CC BY-SA 4.0), lues par les voix de FLEURS et 2M-Belebele ;
le galicien, absent de Belebele, a les mêmes passages (FLORES-200, CC BY-SA 4.0) et les questions traduites ici (belebele-gl.txt)."""
import io, json, os, re, subprocess, sys, zipfile
import numpy as np, soundfile as sf
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
L = sys.argv[1]; BASE = ('en', 'fr', 'es', 'it', 'de', 'pt'); SUITE = L in ('zh', 'ja', 'th')  # écrits sans espaces
FL = dict(en='eng_Latn', fr='fra_Latn', es='spa_Latn', it='ita_Latn', de='deu_Latn', pt='por_Latn', cs='ces_Latn', et='est_Latn', ar='arb_Arab', nl='nld_Latn', sv='swe_Latn', ca='cat_Latn', el='ell_Grek', ro='ron_Latn', ru='rus_Cyrl', uk='ukr_Cyrl', pl='pol_Latn', he='heb_Hebr', fa='pes_Arab', hi='hin_Deva', tr='tur_Latn', ko='kor_Hang', fi='fin_Latn', hr='hrv_Latn', bg='bul_Cyrl', hu='hun_Latn', da='dan_Latn', id='ind_Latn', gl='glg_Latn', no='nob_Latn', vi='vie_Latn', sk='slk_Latn', sl='slv_Latn', lv='lvs_Latn', lt='lit_Latn', ja='jpn_Jpan', zh='zho_Hans', th='tha_Thai')[L]
# Voix de synthèse, femme puis homme.
# Kokoro (Apache 2.0)
K = {'en': ('a', 'af_heart', 'am_michael'), 'fr': ('f', 'ff_siwis', None), 'es': ('e', 'ef_dora', 'em_alex'), 'it': ('i', 'if_sara', 'im_nicola'), 'pt': ('p', 'pf_dora', 'pm_alex'), 'zh': ('z', 'zf_xiaobei', 'zm_yunxi')}
# Coqui (Apache 2.0 et BSD), apprises sur des données libres : Thorsten (CC0), CSS10 (domaine public)
P = {'fr': (None, 'tts_models/fr/css10/vits'), 'de': ('tts_models/de/css10/vits-neon', 'tts_models/de/thorsten/vits')}
NOS = {'F': 'proxectonos/Nos_TTS-celtia-vits-graphemes', 'M': 'proxectonos/Nos_TTS-brais-vits-graphemes'}  # Proxecto Nós (Apache 2.0)
# Piper : Festcat (CC BY-SA 3.0), NB Tale (CC0), Amir (CC0). Un nombre : le demi-ton dont la voix est montée, faute de voix de femme libre
PIPER = {'ca': ('ca/ca_ES/upc_ona/medium/ca_ES-upc_ona-medium', 'ca/ca_ES/upc_pau/x_low/ca_ES-upc_pau-x_low'), 'no': ('no/no_NO/nvcc/medium/no_NO-nvcc-medium',) * 2, 'fa': (5, 'fa/fa_IR/amir/medium/fa_IR-amir-medium')}
VOX = ('he', 'th')  # VoxCPM2 (Apache 2.0). Les autres langues : Supertonic 3 (OpenRAIL-M)
NIV = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']; LENT = {0: .86, 1: .92, 2: 1.0, 5: 1.0}
os.makedirs('w', exist_ok=True); SR = 24000
def rs(x, sr):
    return x if sr == SR else np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x).astype('float32')
_k = {}; _p = {}
def tempo(x, v, haut=0):
    """[v] : vitesse ; [haut] : demi-tons."""
    sf.write('w/_t.wav', x, SR); k = 2 ** (haut / 12)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'w/_t.wav', '-af', f'asetrate={round(SR * k)},aresample={SR},atempo={v / k:.4f}', 'w/_u.wav'], check=True); return sf.read('w/_u.wav', dtype='float32')[0]
def piper(n, t, v, qui=None):
    from piper import PiperVoice, SynthesisConfig
    if n not in _p:
        f = [hf_hub_download('rhasspy/piper-voices', n + x) for x in ('.onnx', '.onnx.json')]; _p[n] = PiperVoice.load(f[0], f[1])
    c = list(_p[n].synthesize(t, SynthesisConfig(length_scale=1 / v, speaker_id=qui)))
    return rs(np.concatenate([a.audio_float_array for a in c]).astype('float32'), c[0].sample_rate)
def hauteur(x):
    import librosa
    f = librosa.yin(x.astype('float64'), fmin=65, fmax=400, sr=SR, frame_length=2048); return float(np.median(f))
def dire(t, g, v):
    k = K.get(L); voix = k and k[1 if g == 'F' else 2]
    if voix:
        from kokoro import KPipeline
        kp = _k.get(0) or _k.setdefault(0, KPipeline(lang_code=k[0], repo_id='hexgrad/Kokoro-82M'))
        return np.concatenate([a.numpy() for _, _, a in kp(t, voice=voix, speed=v)])
    if L in PIPER:
        n = PIPER[L][0 if g == 'F' else 1]
        if L == 'no':
            # Dix lecteurs : la voix la mieux comprise parmi les aiguës et parmi les graves
            if 'qui' not in _k:
                e = 'God morgen, jeg heter Kari og jeg bor i en liten by ved havet.'; s = [(wer(mots(e), mots(ecoute(x))), hauteur(x), q) for q in range(10) for x in [piper(n, e, 1, q)]]; print('LECTEURS', s)
                _k['qui'] = {'F': min(x for x in s if x[1] > 165)[2], 'M': min(x for x in s if x[1] < 150)[2]}
            return piper(n, t, v, _k['qui'][g])
        return tempo(piper(PIPER[L][1], t, v), 1, n) if isinstance(n, int) else piper(n, t, v)
    if L in VOX:
        from voxcpm import VoxCPM
        m = _k.get(1) or _k.setdefault(1, VoxCPM.from_pretrained('openbmb/VoxCPM2', load_denoiser=False))
        # La première phrase fixe la voix ; les suivantes la reprennent
        r = dict(prompt_wav_path=f'w/_{g}.wav', prompt_text=_k[g]) if g in _k else {}
        x = np.array(m.generate(text=t if r else ('(A woman, clear and calm voice)' if g == 'F' else '(A man, clear and calm voice)') + t, cfg_value=2.0, inference_timesteps=10, **r), 'float32').reshape(-1); sr = m.tts_model.sample_rate
        if not r: sf.write(f'w/_{g}.wav', x, sr); _k[g] = t
        x = rs(x, sr); return x if v == 1 else tempo(x, v)
    if L in P or L == 'gl':
        from TTS.api import TTS
        if L == 'gl':
            if g not in _p:
                from huggingface_hub import snapshot_download, HfApi
                d = snapshot_download(NOS[g]); f = [x for x in os.listdir(d)]; print('NOS', f); _p[g] = TTS(model_path=os.path.join(d, [x for x in f if x.endswith('.pth')][0]), config_path=os.path.join(d, 'config.json'), progress_bar=False)
            n = g
        else:
            n = P[L][0 if g == 'F' else 1]
            if n not in _p: _p[n] = TTS(n, progress_bar=False)
        m = _p[n].synthesizer.tts_model; m.length_scale = 1 / v
        return rs(np.array(_p[n].tts(t), 'float32'), _p[n].synthesizer.output_sample_rate)
    from supertonic import TTS
    m = _k.get(2) or _k.setdefault(2, TTS(auto_download=True))
    w, _ = m.synthesize(t, voice_style=m.get_voice_style(voice_name=g + '1'), lang=L, speed=1.0 * v)
    return rs(np.array(w, 'float32').reshape(-1), m.sample_rate if hasattr(m, 'sample_rate') else 44100)
def ecrit(i, morceaux, pause):
    s = []
    for m in morceaux: s += [m, np.zeros(int(SR * pause), 'float32')]
    sf.write(f'w/{i}.wav', np.concatenate([np.zeros(int(SR * .25), 'float32')] + s[:-1]), SR)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'w/{i}.wav', '-af', 'highpass=f=70,loudnorm=I=-18:TP=-2:LRA=7', '-ac', '1', '-ar', '48000', '-c:a', 'libopus', '-b:a', '28k', f'w/{i}.ogg'], check=True)
# Contrôle : une reconnaissance vocale indépendante entend-elle le texte prévu ?
from faster_whisper import WhisperModel
M = WhisperModel('large-v3-turbo', compute_type='int8'); mots = lambda s: [x for x in re.sub(r'[\u064B-\u0652\u05B0-\u05C7]', '', s.lower()) if x.isalnum()] if SUITE else re.findall(r"[\w\u0900-\u097F]+", re.sub(r'[\u064B-\u0652\u05B0-\u05C7]', '', s.lower()))
def wer(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j-1] + 1, p + (x != y))
    return d[-1] / max(1, len(a))
entend = lambda f: ' '.join(x.text for x in M.transcribe(f, language=L, condition_on_previous_text=False, initial_prompt='以下是普通话的句子。' if L == 'zh' else None)[0])
def ecoute(x): sf.write('w/_e.wav', x, SR); return entend('w/_e.wav')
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
lit = lambda f: {(x['link'], x['question_number']): x for x in map(json.loads, open(hf_hub_download('facebook/belebele', f'data/{f}.jsonl', repo_type='dataset')))}
SANS = L in ('hr', 'uk', 'ar', 'gl'); EN = lit('eng_Latn') if SANS else {}  # pas d'enregistrement dans 2M-Belebele
B = EN if L == 'gl' else lit(FL); GL = iter(open('tools/niveau/belebele-gl.txt', encoding='utf-8')) if L == 'gl' else None
if SANS: import flores
def sq(s):
    """Espaces, et guillemets doublés par les exports successifs de Belebele."""
    s = re.sub(r'\s+', ' ', s).strip()
    if '""' in s and s[0] == s[-1] == '"': s = s[1:-1]
    return (s.replace('""""', '\0').replace('""', '').replace('\0', '"') if '""""' in s else s.replace('""', '"')).strip()
V = []
for l in open('tools/niveau/belebele.tsv'):
    c, u = l.rstrip('\n').split('\t'); u, k = u.rsplit('#', 1); x = B[(u, int(k))]; i = num(c); o = int(x['correct_answer_num'])
    q = {'id': i, 'ecoute': c[0] == 'E', 'niveau': NIV.index(c[1:]), 'texte': sq(x['flores_passage']), 'question': sq(x['question']), 'reponses': [sq(x[f'mc_answer{j}']) for j in [o] + [j for j in range(1, 5) if j != o]], 'source': u}
    if GL:
        g = next(GL).rstrip('\n').split('|'); assert len(g) == 5; q['texte'] = ' '.join(flores.passage(x['flores_passage'])); q['question'], q['reponses'] = g[0], g[1:]
    if c[0] == 'E':
        V.append((i, u, int(k))); q['son'] = i + '.ogg'
        if SANS: PH = globals().setdefault('PH', {}); PH[i] = flores.passage(EN[(u, int(k))]['flores_passage'], FL) or re.split(r'(?<=[.!?؟])\s+', q['texte'])
    Q.append(q)
def lire(i, ph, prises):
    """[prises] : pour chaque phrase, des lectures (son, fréquence, genre). La mieux comprise ; à égalité, la voix du même genre."""
    m, notes, genre = [], [], None
    for t_, s in zip(ph, prises):
        best = None
        for x, sr, qui in s:
            x = x / (np.sqrt(np.mean(x**2)) + 1e-6) * .06
            e = np.flatnonzero(np.abs(x) > .012); x = np.clip(x[max(0, e[0] - sr // 10):e[-1] + sr // 5], -1, 1); sf.write('w/_.wav', x, sr)
            r = wer(mots(t_), mots(entend('w/_.wav'))) + (.06 if genre and qui != genre else 0)
            if best is None or r < best[0]: best = (r, rs(x, sr), qui)
        if best is None or best[0] > .35: print('SYNTHESE', i, best and round(best[0], 2), t_[:90]); best = (0, dire(t_, 'F' if genre == 'FEMALE' else 'M', 1), genre)
        genre = genre or best[2]; m.append(best[1]); notes.append(round(best[0], 2))
    print('PRISES', i, notes, flush=True); ecrit(i, m, .35)
if SANS:
    F = flores.lectures({'hr': 'hr_hr', 'uk': 'uk_ua', 'ar': 'ar_eg', 'gl': 'gl_es'}[L], [p for x in PH.values() for p in x]); print('FLEURS', len(F), 'phrases lues sur', sum(map(len, PH.values())))
    for i, ph in PH.items():
        lire(i, ph, [[(lambda a: (a[0].astype('float32'), a[1], g.upper()))(sf.read(io.BytesIO(b))) for b, g in F.get(p, [])[:6]] for p in ph])
else:
    t = pq.ParquetFile(hf_hub_download('facebook/2M-Belebele', f'data/lang={FL}/{FL}.parquet', repo_type='dataset')); want = {(u, k): i for i, u, k in V}
    for b in t.iter_batches(batch_size=4, columns=['link', 'question_number', 'audio_segments', 'flores_sentences']):
        for j, key in enumerate(zip(b.column(0).to_pylist(), b.column(1).to_pylist())):
            if key in want: lire(want[key], b.column(3)[j].as_py(), [[(np.array(a['audio']['wav'], 'float32'), a['audio']['sampling_rate'], a['gender']) for a in s] for s in b.column(2)[j].as_py()])
manque = [i for i, *_ in V if not os.path.exists(f'w/{i}.ogg')]; assert not manque, manque
for q in Q:
    if q['ecoute']:
        e = entend(f"w/{q['id']}.ogg"); r = wer(mots(q['texte']), mots(e)); q['secondes'] = round(sf.info(f"w/{q['id']}.wav").duration, 1)
        print(f"WER {q['id']} {r:.2f} {q['secondes']}s" + (f" | {q['texte']} | {e}" if r > (.2 if SUITE else .12) else ''), flush=True)
# Un seul fichier : « CTNV1 », longueur de l'en-tête (4 octets), en-tête JSON compressé (questions, place de chaque son), puis les sons bout à bout
import gzip, struct
at, sons = 0, []
for q in Q:
    if q['ecoute']: b = open(f"w/{q['son']}", 'rb').read(); q['son'] = [at, len(b)]; at += len(b); sons.append(b)
mots_ = {}
if L not in BASE:
    # La liste de fréquence : le test note un texte sans le pack de la langue
    for v in ('langues-v1', 'langues-v2', 'langues-v3'):
        if subprocess.run(['gh', 'release', 'download', v, '-p', f'freq-{L}.txt.gz', '-D', 'f', '--clobber'], capture_output=True).returncode == 0: mots_ = {'mots': gzip.open(f'f/freq-{L}.txt.gz', 'rt', encoding='utf-8').read().strip()}; break
    assert mots_; print('MOTS', mots_['mots'].count('\n') + 1)
h = gzip.compress(json.dumps({'v': 1, 'langue': L, 'questions': Q, 'sujets': W, **mots_}, ensure_ascii=False).encode(), mtime=0)
open(f'niveau-{L}.ctn', 'wb').write(b'CTNV1' + struct.pack('<I', len(h)) + h + b''.join(sons))
print('TAILLE', L, os.path.getsize(f'niveau-{L}.ctn'), len(Q), 'sujets', len(W))
