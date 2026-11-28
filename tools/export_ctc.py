"""Export de la tête CTC des modèles NVIDIA FastConformer hybrides (CC-BY-4.0) pour le calage direct des paroles.

Pour chaque langue : model.int8.onnx (entrée audio_signal [1, 80, T] et length [1], sortie logprobs [1, T/8, V+1]),
tokenizer.json (morceaux SentencePiece unigram avec leurs scores, indice du blanc) et config.json (réglages du
préprocesseur, pour vérifier qu'ils sont ceux que l'appli reproduit)."""
import json, os, sys, hashlib
import torch
from omegaconf import OmegaConf
import nemo.collections.asr as nemo_asr
from onnxruntime.quantization import quantize_dynamic, QuantType

out_root = 'out'
for lang in sys.argv[1:]:
    name = f'nvidia/stt_{lang}_fastconformer_hybrid_large_pc'
    print('==', name, flush=True)
    m = nemo_asr.models.ASRModel.from_pretrained(name, map_location='cpu')
    m.eval()
    d = f'{out_root}/{lang}'
    os.makedirs(d, exist_ok=True)
    m.set_export_config({'decoder_type': 'ctc'})
    m.export(f'{d}/model.onnx')
    quantize_dynamic(f'{d}/model.onnx', f'{d}/model.int8.onnx', weight_type=QuantType.QInt8)
    os.remove(f'{d}/model.onnx')
    for f in os.listdir(d):  # poids externes éventuels de l'export non quantifié
        if f not in ('model.int8.onnx',) and not f.endswith('.json'):
            os.remove(f'{d}/{f}')
    sp = m.tokenizer.tokenizer
    vocab = [[sp.id_to_piece(i), float(sp.get_score(i))] for i in range(sp.get_piece_size())]
    json.dump({'type': 'unigram', 'vocab': vocab, 'blank': len(vocab), 'unk': sp.unk_id()},
              open(f'{d}/tokenizer.json', 'w', encoding='utf-8'), ensure_ascii=False)
    cfg = OmegaConf.to_container(m.cfg.preprocessor, resolve=True)
    cfg['subsampling_factor'] = int(m.cfg.encoder.get('subsampling_factor', 8))
    json.dump(cfg, open(f'{d}/config.json', 'w'), indent=1)
    print(json.dumps(cfg, indent=1), flush=True)
    # Petit contrôle : 3 s de bruit faible, forme de la sortie
    import onnxruntime as ort, numpy as np
    s = ort.InferenceSession(f'{d}/model.int8.onnx')
    print('entrées', [(i.name, i.shape, i.type) for i in s.get_inputs()])
    print('sorties', [(o.name, o.shape, o.type) for o in s.get_outputs()])
    x = np.random.randn(1, 80, 300).astype(np.float32) * 0.1
    y = s.run(None, {s.get_inputs()[0].name: x, s.get_inputs()[1].name: np.array([300], dtype=np.int64)})[0]
    print('sortie', y.shape, 'somme exp première trame', float(np.exp(y[0, 0]).sum()))
    for f in sorted(os.listdir(d)):
        p = f'{d}/{f}'
        print(f, os.path.getsize(p), hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16])
