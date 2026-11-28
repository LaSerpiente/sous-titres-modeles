# Modèles pour Sous-titres interactifs

Ce dépôt ne contient que des modèles téléchargés par l'application *Sous-titres interactifs* pour caler
automatiquement les paroles sur la voix (« calage direct »). Ils sont publiés dans la version **ctc-v1**.

## Contenu

Pour chaque langue (`es` espagnol, `it` italien, `de` allemand, `fr` français) :

- `ctc-<langue>-model.int8.onnx` : tête CTC du modèle NVIDIA FastConformer hybride, exportée en ONNX et
  compressée en entiers 8 bits ;
- `ctc-<langue>-tokenizer.json` : ses morceaux SentencePiece et leurs scores ;
- `ctc-<langue>-config.json` : réglages de son préprocesseur.

## Origine et licence

Ces fichiers sont dérivés des modèles NVIDIA suivants, distribués sous licence
[Creative Commons Attribution 4.0 (CC-BY-4.0)](https://creativecommons.org/licenses/by/4.0/) :

- [nvidia/stt_es_fastconformer_hybrid_large_pc](https://huggingface.co/nvidia/stt_es_fastconformer_hybrid_large_pc)
- [nvidia/stt_it_fastconformer_hybrid_large_pc](https://huggingface.co/nvidia/stt_it_fastconformer_hybrid_large_pc)
- [nvidia/stt_de_fastconformer_hybrid_large_pc](https://huggingface.co/nvidia/stt_de_fastconformer_hybrid_large_pc)
- [nvidia/stt_fr_fastconformer_hybrid_large_pc](https://huggingface.co/nvidia/stt_fr_fastconformer_hybrid_large_pc)

© NVIDIA. Modifications : seule la branche CTC est conservée (le décodeur Transducer est retiré), le réseau est
exporté au format ONNX et ses poids sont quantifiés en entiers 8 bits ; la liste des morceaux du découpeur est
extraite en JSON. Ces fichiers sont redistribués sous la même licence CC-BY-4.0.
