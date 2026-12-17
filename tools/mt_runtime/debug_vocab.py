"""Essais de MADLAD-400 avec CTranslate2 : plusieurs réglages de décodage, sur des phrases inventées."""
import os
import sys

import ctranslate2
import sentencepiece as spm

d = sys.argv[1]
spf = sys.argv[2] if len(sys.argv) > 2 else os.path.join(d, 'spiece.model')
sp = spm.SentencePieceProcessor(model_file=spf)
tr = ctranslate2.Translator(d, device='cpu', compute_type='int8')
for text in ['Wake us up when the storm is over', 'Can you check the oil and the tyres, please?']:
    toks = ['<2fr>'] + sp.encode(text, out_type=str) + ['</s>']
    for kw in [dict(beam_size=2), dict(beam_size=4), dict(beam_size=1), dict(beam_size=2, repetition_penalty=1.05)]:
        r = tr.translate_batch([toks], max_decoding_length=128, **kw)
        h = r[0].hypotheses[0]
        print(kw, '->', sp.decode(h), flush=True)
