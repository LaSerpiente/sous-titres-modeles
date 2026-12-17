"""Moteur de traduction hors ligne de Sous-titres interactifs : CTranslate2 (MIT) et SentencePiece (Apache 2.0).

Lancé par le lecteur avec le dossier d'un modèle : python mt_server.py <dossier du modèle> [fils]
Le dossier contient le modèle CTranslate2 (model.bin, config.json, vocabulaire) et mt.json :
  {"kind": "marian" | "madlad", "source_spm": "source.spm", "target_spm": "target.spm",
   "prefix": {"fr": ">>fra<<", …}}   (marian à plusieurs langues cibles : jeton en tête de la phrase)
Ensuite, une requête par ligne sur l'entrée standard : {"id": 1, "text": "…", "src": "en", "tgt": "fr"}
et une réponse par ligne sur la sortie standard : {"id": 1, "text": "…"} ou {"id": 1, "error": "…"}.
La première ligne écrite est {"ready": true} (ou {"error": "…"}).
"""
import json
import os
import sys


def main():
    # Échanges en UTF-8 quelle que soit la langue de Windows
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    model_dir = sys.argv[1]
    threads = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    try:
        import ctranslate2
        import sentencepiece as spm
        conf = json.load(open(os.path.join(model_dir, 'mt.json'), encoding='utf-8'))
        tr = ctranslate2.Translator(model_dir, device='cpu', compute_type='int8', intra_threads=threads)
        sp_src = spm.SentencePieceProcessor(model_file=os.path.join(model_dir, conf['source_spm']))
        sp_tgt = spm.SentencePieceProcessor(model_file=os.path.join(model_dir, conf.get('target_spm') or conf['source_spm']))
    except Exception as e:  # noqa: BLE001
        out({'error': f'{type(e).__name__}: {e}'})
        return
    out({'ready': True})
    kind = conf.get('kind', 'marian')
    prefix = conf.get('prefix') or {}
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            q = json.loads(line)
        except ValueError:
            continue
        rid = q.get('id')
        try:
            text = (q.get('text') or '').strip()
            if not text:
                out({'id': rid, 'text': ''})
                continue
            tgt = q.get('tgt', 'fr')
            toks = sp_src.encode(text, out_type=str)
            if kind == 'madlad':
                # Comme le découpage de transformers : « ▁ » avant le jeton de langue (sinon la traduction se dégrade)
                toks = ['▁', f'<2{tgt}>'] + toks + ['</s>']
            else:
                p = prefix.get(tgt)
                toks = ([p] if p else []) + toks + ['</s>']
            r = tr.translate_batch([toks], beam_size=int(q.get('beam', 2)), max_decoding_length=int(q.get('max', 256)),
                                   repetition_penalty=1.05)
            hyp = [t for t in r[0].hypotheses[0] if t not in ('</s>', '<pad>') and not (t.startswith('>>') and t.endswith('<<'))]
            out({'id': rid, 'text': sp_tgt.decode(hyp)})
        except Exception as e:  # noqa: BLE001
            out({'id': rid, 'error': f'{type(e).__name__}: {e}'})


def out(d):
    sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\n')
    sys.stdout.flush()


if __name__ == '__main__':
    main()
