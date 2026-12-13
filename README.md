# Modèles pour Sous-titres interactifs

Ce dépôt ne contient que des modèles et des modules téléchargés par l'application *Sous-titres interactifs* :
les modèles qui calent automatiquement les paroles sur la voix (« calage direct »), publiés dans la version
**ctc-v1**, et le module de vocabulaire des noms d'organismes, titres de postes et administration, publié dans la
version **termino-v1** (voir plus bas).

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

# Données des jeux

## Listes de fréquence (version `freq-v1`)

`freq-<langue>.txt.gz` (en, es, it, de, pt, fr) : les 60 000 mots les plus fréquents de chaque langue, un par ligne,
du plus fréquent au moins fréquent. Tirées de la [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/)
(Université de Leipzig ; D. Goldhahn, T. Eckart, U. Quasthoff, LREC 2012), licence
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), via le jeu de données Hugging Face
`cluesurf/leipzig-frequency`. Modifications : mots en minuscules, seuls les mots faits de lettres, moyenne des
fréquences de corpus de presse et du web récents (détail dans `SOURCES.txt`). Script : `tools/export_freq.py`.

## Lexique (version `lex-v1`)

`lex-<langue>.json.gz` : pour chaque mot des listes de fréquence, son mot du dictionnaire, ses natures, ses
synonymes, ses contraires et ses champs lexicaux. Licence [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
(texte dans `LICENCE-CC-BY-SA-4.0.txt`). Sources :
- le Wiktionnaire anglais ([Wiktionary](https://en.wiktionary.org/), contributeurs du Wiktionary, CC BY-SA 4.0),
  extrait par [wiktextract](https://github.com/tatuylonen/wiktextract) (T. Ylonen, LREC 2022) et publié par
  [kaikki.org](https://kaikki.org/) ;
- Open English WordNet (CC BY 4.0), Multilingual Central Repository pour l'espagnol (CC BY 3.0), MultiWordNet pour
  l'italien (CC BY 3.0), OpenWN-PT (CC BY-SA), Offenes Deutsches WordNet (CC BY-SA 4.0), par le paquet Python `wn`.

Modifications : mots en minuscules, restreints aux listes de fréquence, formes reliées à leur mot du dictionnaire,
natures, synonymes, contraires et champs lexicaux regroupés (détail dans `SOURCES-LEX.txt`). Script :
`tools/export_lex.py`.

## Module de vocabulaire : organismes, titres, administration (termino-v1)

- `termino-module-en-fr.tsv.gz`, `termino-module-en-es.tsv.gz`, `termino-module-en-pt.tsv.gz` : noms d'organismes,
  titres de postes, de documents et de programmes, vocabulaire de l'administration publique, de l'anglais vers le
  français, l'espagnol et le portugais (une ligne par terme : terme anglais, traductions, domaines).

Source : [TERMIUM Plus®](https://www.btb.termiumplus.gc.ca/), la banque de données terminologiques et linguistiques
du gouvernement du Canada (domaines « Appellations » et « Administration »). Contient des informations visées par la
[Licence du gouvernement ouvert – Canada](https://ouvert.canada.ca/fr/licence-du-gouvernement-ouvert-canada).
Fichiers produits par `tools/export_termino_module.py` (workflow « Module de vocabulaire »).
