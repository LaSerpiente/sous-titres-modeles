"""Conversion des modèles de traduction en CTranslate2 int8 pour Sous-titres interactifs.

Usage : python convert.py <identifiant du module> <sortie>
Modules : opus-<src>-<tgt> (OPUS-MT, université d'Helsinki, CC BY 4.0) ; opus-romance (fr, es, it, pt entre elles) ;
madlad-3b (MADLAD-400 3B, Google, Apache 2.0).
"""
import json
import os
import shutil
import subprocess
import sys

import torch

# Anciens fichiers OPUS-MT (enregistrés avant PyTorch 1.6) : chargés sans « weights_only » (source connue : Helsinki-NLP)
_load = torch.load


def _patched(*a, **k):
    k['weights_only'] = False
    return _load(*a, **k)


torch.load = _patched

OPUS = {
    'en-fr': ['opus-mt-tc-big-en-fr'], 'fr-en': ['opus-mt-tc-big-fr-en'],
    'en-es': ['opus-mt-tc-big-en-es', 'opus-mt-en-es'], 'es-en': ['opus-mt-tc-big-es-en', 'opus-mt-es-en'],
    'en-it': ['opus-mt-tc-big-en-it', 'opus-mt-en-it'], 'it-en': ['opus-mt-tc-big-it-en', 'opus-mt-it-en'],
    'en-pt': ['opus-mt-tc-big-en-pt'], 'pt-en': ['opus-mt-tc-big-pt-en', 'opus-mt-ROMANCE-en'],
    'en-de': ['opus-mt-en-de', 'opus-mt-tc-big-gmw-gmw'], 'de-en': ['opus-mt-de-en', 'opus-mt-tc-big-gmw-gmw'],
    'de-fr': ['opus-mt-de-fr'], 'fr-de': ['opus-mt-fr-de'],
    'de-es': ['opus-mt-de-es'], 'es-de': ['opus-mt-es-de'],
    'de-it': ['opus-mt-de-it'], 'it-de': ['opus-mt-it-de'],
    'de-pt': ['opus-mt-tc-bible-big-gmw-fra_ita_por_spa'], 'pt-de': ['opus-mt-tc-bible-big-deu_eng_fra_por_spa-gmw'],
    'romance': ['opus-mt-tc-big-itc-itc'],
}
# Jetons de langue cible des modèles à plusieurs langues cibles
TARGET_TOKENS = {'fr': '>>fra<<', 'es': '>>spa<<', 'it': '>>ita<<', 'pt': '>>por<<', 'de': '>>deu<<', 'en': '>>eng<<'}


def run(cmd):
    print('+', ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def convert(src, out, **kw):
    from ctranslate2.converters import TransformersConverter
    print('conversion', src, flush=True)
    TransformersConverter(src, **kw).convert(out, quantization='int8', force=True)


def licence(name):
    try:
        from huggingface_hub import model_info
        return model_info(name).card_data.get('license') or '?'
    except Exception:  # noqa: BLE001
        return '?'


def main():
    mid, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    from huggingface_hub import snapshot_download
    if mid == 'madlad-3b':
        name = 'google/madlad400-3b-mt'
        src = snapshot_download(name, allow_patterns=['*.json', '*.model', '*.safetensors', '*.safetensors.index.json'])
        convert(src, out, low_cpu_mem_usage=True)
        shutil.copy(os.path.join(src, 'spiece.model'), os.path.join(out, 'spiece.model'))
        conf = {'kind': 'madlad', 'source_spm': 'spiece.model', 'target_spm': 'spiece.model', 'model': name,
                'licence': 'Apache-2.0'}
    else:
        pair = mid.removeprefix('opus-')
        last = None
        for cand in OPUS[pair]:
            name = f'Helsinki-NLP/{cand}'
            try:
                src = snapshot_download(name)
                convert(src, out)
                break
            except Exception as e:  # noqa: BLE001
                print('échec :', name, e, flush=True)
                last = e
        else:
            raise SystemExit(f'aucun modèle pour {pair} : {last}')
        for f in ('source.spm', 'target.spm'):
            shutil.copy(os.path.join(src, f), os.path.join(out, f))
        vocab = json.load(open(os.path.join(src, 'vocab.json'), encoding='utf-8'))
        prefix = {l: t for l, t in TARGET_TOKENS.items() if t in vocab}
        conf = {'kind': 'marian', 'source_spm': 'source.spm', 'target_spm': 'target.spm', 'prefix': prefix, 'model': name,
                'licence': licence(name)}
    json.dump(conf, open(os.path.join(out, 'mt.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('fini', mid, name, flush=True)


if __name__ == '__main__':
    main()
