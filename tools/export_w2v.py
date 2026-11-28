"""Export d'un modèle wav2vec2 CTC (Transformers) en ONNX compressé, pour essayer le calage direct dans une langue
sans modèle NVIDIA utilisable commercialement (portugais : jonatasgrosman/wav2vec2-large-xlsr-53-portuguese,
Apache-2.0, entraîné sur Common Voice). Entrée input_values [1, N] (16 kHz, normalisée), sortie logprobs [1, N/320, V]."""
import json, os, sys, hashlib
import torch
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
from onnxruntime.quantization import quantize_dynamic, QuantType

name, d = sys.argv[1], sys.argv[2]
os.makedirs(d, exist_ok=True)
proc = Wav2Vec2Processor.from_pretrained(name)
m = Wav2Vec2ForCTC.from_pretrained(name).eval()


class LogProbs(torch.nn.Module):
    def __init__(self, m):
        super().__init__(); self.m = m

    def forward(self, x):
        return torch.log_softmax(self.m(x).logits, dim=-1)


x = torch.randn(1, 16000 * 4)
torch.onnx.export(LogProbs(m), (x,), f'{d}/model.onnx', input_names=['input_values'], output_names=['logprobs'],
                  dynamic_axes={'input_values': {1: 'n'}, 'logprobs': {1: 't'}}, opset_version=17, dynamo=False)
quantize_dynamic(f'{d}/model.onnx', f'{d}/model.int8.onnx', weight_type=QuantType.QInt8, op_types_to_quantize=['MatMul'])
for f in os.listdir(d):
    if f != 'model.int8.onnx': os.remove(f'{d}/{f}')
vocab = proc.tokenizer.get_vocab()
json.dump({'type': 'chars', 'vocab': vocab, 'blank': proc.tokenizer.pad_token_id, 'word': vocab.get('|'),
           'unk': proc.tokenizer.unk_token_id}, open(f'{d}/tokenizer.json', 'w', encoding='utf-8'), ensure_ascii=False)
fe = proc.feature_extractor
json.dump({'sampling_rate': fe.sampling_rate, 'do_normalize': fe.do_normalize, 'model': name,
           'stride': 320}, open(f'{d}/config.json', 'w'), indent=1)
import onnxruntime as ort, numpy as np
s = ort.InferenceSession(f'{d}/model.int8.onnx')
y = s.run(None, {'input_values': np.random.randn(1, 48000).astype(np.float32)})[0]
print('sortie', y.shape, 'vocab', len(vocab))
for f in sorted(os.listdir(d)):
    p = f'{d}/{f}'; print(f, os.path.getsize(p), hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16])
