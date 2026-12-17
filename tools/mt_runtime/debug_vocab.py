"""MADLAD-400 avec CTranslate2 : découpage de SentencePiece comparé à celui de transformers."""
import os
import sys

import ctranslate2
import sentencepiece as spm
from transformers import AutoTokenizer

d = sys.argv[1]
sp = spm.SentencePieceProcessor(model_file=os.path.join(d, 'spiece.model'))
tok = AutoTokenizer.from_pretrained('google/madlad400-3b-mt')
tr = ctranslate2.Translator(d, device='cpu', compute_type='int8')
for text in ['Wake us up when the storm is over', 'Can you check the oil and the tyres, please?']:
    a = ['<2fr>'] + sp.encode(text, out_type=str) + ['</s>']
    b = tok.convert_ids_to_tokens(tok.encode(f'<2fr> {text}'))
    print('sp ', a)
    print('hf ', b)
    print('ids sp', [sp.piece_to_id(x) for x in a])
    print('ids hf', tok.encode(f'<2fr> {text}'))
    for name, toks in (('sp', a), ('hf', b)):
        r = tr.translate_batch([toks], max_decoding_length=128, beam_size=2)
        h = r[0].hypotheses[0]
        print(name, '->', h)
        print(name, '=>', tok.decode(tok.convert_tokens_to_ids(h), skip_special_tokens=True), flush=True)
