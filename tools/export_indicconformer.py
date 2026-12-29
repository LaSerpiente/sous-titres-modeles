"""Prépare IndicConformer hindi (AI4Bharat, MIT ; export ONNX d'OpenVoiceOS) pour sherpa-onnx : les renseignements attendus sont ajoutés au modèle."""
import hashlib, os, onnx
from huggingface_hub import hf_hub_download as get
R = 'OpenVoiceOS-Model-Exports/ai4bharat-indicconformer-hi-onnx'
m = onnx.load(get(R, 'model.int8.onnx'))
for k, v in (('vocab_size', '257'), ('normalize_type', 'per_feature'), ('subsampling_factor', '4'), ('model_type', 'EncDecCTCModelBPE'), ('version', '1'), ('model_author', 'ai4bharat'), ('url', 'https://huggingface.co/ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large')):
    q = m.metadata_props.add(); q.key = k; q.value = v
os.makedirs('out', exist_ok=True); onnx.save(m, 'out/indicconformer-hi.int8.onnx')
v = [l.rstrip('\n') for l in open(get(R, 'vocab.txt'), encoding='utf-8')]; assert len(v) in (256, 257)
v = v[:256] + ['<blk> 256']
open('out/indicconformer-hi.tokens.txt', 'w', encoding='utf-8').write('\n'.join(v) + '\n')
open('out/indicconformer-hi.LICENCE.txt', 'w', encoding='utf-8').write("""IndicConformer (hindi), AI4Bharat, IIT Madras. Modèle : https://huggingface.co/ai4bharat/indicconformer_stt_hi_hybrid_ctc_rnnt_large (licence MIT)
Export ONNX compressé : https://huggingface.co/%s (licence MIT). Seule modification : les renseignements attendus par sherpa-onnx.

MIT License. Copyright (c) AI4Bharat

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
""" % R)
# Un vrai extrait pour les essais : FLEURS (Google, CC BY 4.0)
import csv, tarfile
rows = [r for r in csv.reader(open(get('google/fleurs', 'data/hi_in/test.tsv', repo_type='dataset'), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)]
row = next(r for r in rows if 'मनोविज्ञान' in r[2])
with tarfile.open(get('google/fleurs', 'data/hi_in/audio/test.tar.gz', repo_type='dataset')) as t:
    n = next(x for x in t.getmembers() if x.name.endswith(row[1])); open('out/voix-hi.wav', 'wb').write(t.extractfile(n).read())
print('EXTRAIT', row[1], row[2])
for f in sorted(os.listdir('out')): print('PRET', f, os.path.getsize('out/' + f), hashlib.sha256(open('out/' + f, 'rb').read()).hexdigest()[:16])
