"""Compare le vocabulaire du modèle CTranslate2 et celui de SentencePiece, puis traduit en passant par les numéros."""
import json
import os
import sys

import ctranslate2
import sentencepiece as spm

d = sys.argv[1]
sp = spm.SentencePieceProcessor(model_file=os.path.join(d, 'spiece.model'))
voc = json.load(open(os.path.join(d, 'shared_vocabulary.json'), encoding='utf-8'))
print('ct2', len(voc), 'spm', sp.get_piece_size())
diff = [(i, v, sp.id_to_piece(i)) for i, v in enumerate(voc[:sp.get_piece_size()]) if v != sp.id_to_piece(i)]
print('différences', len(diff), diff[:30])
text = 'Wake us up when the storm is over'
toks = ['<2fr>'] + sp.encode(text, out_type=str) + ['</s>']
print('source', toks)
print('inconnus', [t for t in toks if t not in set(voc)])
tr = ctranslate2.Translator(d, device='cpu', compute_type='int8')
r = tr.translate_batch([toks], beam_size=2, max_decoding_length=128)
h = r[0].hypotheses[0]
print('sortie', h)
print('décodée', sp.decode([sp.piece_to_id(t) for t in h if t != '</s>']))
