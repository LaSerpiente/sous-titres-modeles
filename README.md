# Modèles pour Sous-titres interactifs

Ce dépôt ne contient que des modèles téléchargés par l'application *Sous-titres interactifs* pour caler
automatiquement les paroles sur la voix (« calage direct »). Ils sont publiés dans la version **ctc-v1**.

## Contenu

Pour l'espagnol (`es`), l'italien (`it`), l'allemand (`de`) et le français (`fr`) :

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

## Portugais

- `ctc-pt-model.int8.onnx` : modèle wav2vec2 (XLSR-53) affiné pour le portugais, exporté en ONNX (sortie :
  log-probabilités des lettres toutes les 20 ms) et compressé en entiers 8 bits ;
- `ctc-pt-tokenizer.json` : ses lettres ; `ctc-pt-config.json` : ses réglages ;
- `ctc-pt-LICENSE.txt` : texte de sa licence.

Dérivé de [jonatasgrosman/wav2vec2-large-xlsr-53-portuguese](https://huggingface.co/jonatasgrosman/wav2vec2-large-xlsr-53-portuguese)
(Jonatas Grosman, licence [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0)), lui-même affiné à partir de
[facebook/wav2vec2-large-xlsr-53](https://huggingface.co/facebook/wav2vec2-large-xlsr-53) (Meta, Apache 2.0) sur
Mozilla Common Voice. Modifications : export au format ONNX avec une couche log-softmax ajoutée en sortie, poids
quantifiés en entiers 8 bits, vocabulaire extrait en JSON. Redistribué sous la même licence Apache 2.0.

Le modèle portugais de NVIDIA (stt_pt_fastconformer_hybrid_large_pc) n'est pas utilisé : sa licence
(CC-BY-NC-4.0) interdit l'usage commercial.
