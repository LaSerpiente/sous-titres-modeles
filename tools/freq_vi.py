"""Fréquences du vietnamien, mots composés compris (« nhà hàng ») : Wikipédia en vietnamien (CC BY-SA), découpée au plus long d'après les mots du
dictionnaire complet, et wordfreq (CC BY-SA 4.0) pour les syllabes seules.
  python tools/freq_vi.py <complet-vi.wkp> <freq-vi.txt.gz>"""
import gzip, json, re, struct, sys, zlib
from collections import Counter

import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download

b = open(sys.argv[1], 'rb').read()
n = struct.unpack('<I', b[4:8])[0]; p = 8 + n; k = struct.unpack('<I', b[p:p + 4])[0]
pos = struct.unpack(f'<{k + 1}I', b[p + 4:p + 8 + 4 * k]); o = p + 8 + 4 * k
mots = {w for i in range(k) for w, a in json.loads(zlib.decompress(b[o + pos[i]:o + pos[i + 1]])) if ' ' in w and w.count(' ') < 4 and any(y[0] not in 'px' for l in (*a.get('d', {}).values(), *a.get('t', {}).values()) for y in l)}
W = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
C, S, tot = Counter(), Counter(), 0
R = 'wikimedia/wikipedia'
f = sorted(x for x in HfApi().list_repo_files(R, repo_type='dataset') if x.startswith('20231101.vi/'))
for x in f[:3]:
    for t in pq.read_table(hf_hub_download(R, x, repo_type='dataset'), columns=['text']).column('text').to_pylist():
        if len(t) < 1500:
            continue
        for ph in re.split(r'[.,;:!?()\n"“”]', t.lower()):
            w = W.findall(ph); i = 0
            while i < len(w):
                for m in (4, 3, 2):
                    y = ' '.join(w[i:i + m])
                    if i + m <= len(w) and y in mots:
                        C[y] += 1; i += m
                        break
                else:
                    S[w[i]] += 1; i += 1
                tot += 1
import wordfreq
F = {w: c * 1e6 / tot for w, c in C.items() if c > 2}
for w, c in S.items():
    if c > 20 and re.fullmatch(W, w):
        F[w] = c * 1e6 / tot / 2
for w in wordfreq.top_n_list('vi', 20000):
    if re.fullmatch(W, w):
        F[w] = max(F.get(w, 0), wordfreq.word_frequency(w, 'vi') * 1e6)
l = sorted(F, key=lambda w: (-F[w], w))[:60000]
with gzip.open(sys.argv[2], 'wt', encoding='utf-8', compresslevel=9) as fh:
    fh.write('\n'.join(l) + '\n')
print('FREQ VI', len(l), 'dont composés', sum(' ' in w for w in l), l[:15], [w for w in l if ' ' in w][:60], flush=True)
