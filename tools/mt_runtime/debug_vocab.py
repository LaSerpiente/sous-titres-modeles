"""Essais de MADLAD-400 avec CTranslate2 : types de calcul, sur des phrases inventées."""
import os
import sys
import time

import ctranslate2
import sentencepiece as spm

d = sys.argv[1]
sp = spm.SentencePieceProcessor(model_file=os.path.join(d, 'spiece.model'))
print('ctranslate2', ctranslate2.__version__, flush=True)
for ct in ['int8', 'int8_float32', 'float32']:
    try:
        tr = ctranslate2.Translator(d, device='cpu', compute_type=ct)
    except Exception as e:  # noqa: BLE001
        print(ct, 'impossible', e)
        continue
    for text in ['Wake us up when the storm is over', 'Can you check the oil and the tyres, please?']:
        toks = ['<2fr>'] + sp.encode(text, out_type=str) + ['</s>']
        t0 = time.time()
        r = tr.translate_batch([toks], max_decoding_length=128, beam_size=2)
        print(ct, round(time.time() - t0, 1), 's ->', sp.decode(r[0].hypotheses[0]), flush=True)
    del tr
