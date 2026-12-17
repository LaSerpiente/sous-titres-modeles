"""Banc d'essai de traduction automatique : MyMemory (en ligne), OPUS-MT (Helsinki, CC BY 4.0) et MADLAD-400 3B
(Google, Apache 2.0), sur des phrases inventées (tools/mt_bench/<langue>.txt).

Usage : python3 run.py mymemory|opus|madlad <paires séparées par des virgules, ex. en-fr,es-fr> <sortie.json>
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ISO3 = {'en': 'eng', 'fr': 'fra', 'es': 'spa', 'it': 'ita', 'de': 'deu', 'pt': 'por'}


def lines(pair):
    src, _ = pair.split('-')
    ls = [x.strip() for x in open(os.path.join(HERE, f'{src}.txt'), encoding='utf-8') if x.strip()]
    # L'anglais vers les autres langues que le français : les 40 premières phrases
    return ls if pair == 'en-fr' or src != 'en' else ls[:40]


def mymemory(pair, ls):
    src, tgt = pair.split('-')
    out = []
    for x in ls:
        url = 'https://api.mymemory.translated.net/get?q=' + urllib.parse.quote(x) + '&langpair=' + urllib.parse.quote(f'{src}|{tgt}')
        t0 = time.time()
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                j = json.load(r)
            t = j.get('responseData', {}).get('translatedText', '')
            if 'MYMEMORY WARNING' in t:
                t = '(quota dépassé)'
        except Exception as e:  # noqa: BLE001
            t = f'(erreur : {e})'
        out.append((t, time.time() - t0))
        time.sleep(1)
    return out


OPUS = {
    'en-fr': ['Helsinki-NLP/opus-mt-tc-big-en-fr'],
    'en-es': ['Helsinki-NLP/opus-mt-tc-big-en-es', 'Helsinki-NLP/opus-mt-en-es'],
    'en-it': ['Helsinki-NLP/opus-mt-tc-big-en-it', 'Helsinki-NLP/opus-mt-en-it'],
    'en-de': ['Helsinki-NLP/opus-mt-tc-big-en-de', 'Helsinki-NLP/opus-mt-en-de'],
    'en-pt': ['Helsinki-NLP/opus-mt-tc-big-en-pt', 'Helsinki-NLP/opus-mt-en-ROMANCE'],
    'es-fr': ['Helsinki-NLP/opus-mt-tc-big-itc-itc', 'Helsinki-NLP/opus-mt-es-fr'],
    'it-fr': ['Helsinki-NLP/opus-mt-tc-big-itc-itc', 'Helsinki-NLP/opus-mt-it-fr'],
    'pt-fr': ['Helsinki-NLP/opus-mt-tc-big-itc-itc', 'Helsinki-NLP/opus-mt-pt-fr'],
    'de-fr': ['Helsinki-NLP/opus-mt-de-fr'],
    'fr-en': ['Helsinki-NLP/opus-mt-tc-big-fr-en'],
}
# Jetons de langue cible des modèles à plusieurs langues cibles
TARGET_TOKEN = {'en-pt': '>>por<< ', 'es-fr': '>>fra<< ', 'it-fr': '>>fra<< ', 'pt-fr': '>>fra<< '}


def opus(pair, ls):
    from transformers import MarianMTModel, MarianTokenizer
    for name in OPUS[pair]:
        try:
            tok = MarianTokenizer.from_pretrained(name)
            model = MarianMTModel.from_pretrained(name)
            break
        except Exception as e:  # noqa: BLE001
            print('indisponible :', name, e, flush=True)
    else:
        return [('(pas de modèle)', 0)] * len(ls), ''
    pre = TARGET_TOKEN.get(pair, '') if 'tc-big-itc' in name or 'tc-big-en-pt' in name or 'ROMANCE' in name else ''
    if 'ROMANCE' in name:
        pre = '>>pt_br<< '
    out = []
    for x in ls:
        t0 = time.time()
        b = tok([pre + x], return_tensors='pt')
        g = model.generate(**b, num_beams=4, max_new_tokens=128)
        out.append((tok.decode(g[0], skip_special_tokens=True), time.time() - t0))
    return out, name


def madlad(pair, ls, state={}):
    import torch
    from transformers import AutoTokenizer, T5ForConditionalGeneration
    if 'm' not in state:
        name = 'google/madlad400-3b-mt'
        state['tok'] = AutoTokenizer.from_pretrained(name)
        state['m'] = T5ForConditionalGeneration.from_pretrained(name, torch_dtype=torch.bfloat16)
        torch.set_num_threads(os.cpu_count() or 4)
    tok, m = state['tok'], state['m']
    tgt = pair.split('-')[1]
    out = []
    for x in ls:
        t0 = time.time()
        b = tok(f'<2{tgt}> {x}', return_tensors='pt')
        with torch.no_grad():
            g = m.generate(**b, num_beams=2, max_new_tokens=128)
        out.append((tok.decode(g[0], skip_special_tokens=True), time.time() - t0))
        print(pair, len(out), out[-1], flush=True)
    return out, 'google/madlad400-3b-mt'


def main():
    engine, pairs, dest = sys.argv[1], sys.argv[2].split(','), sys.argv[3]
    res = {}
    for p in pairs:
        ls = lines(p)
        if engine == 'mymemory':
            r, name = mymemory(p, ls), 'MyMemory'
        elif engine == 'opus':
            r, name = opus(p, ls)
        else:
            r, name = madlad(p, ls)
        res[p] = {'engine': engine, 'model': name, 'src': ls, 'out': [x for x, _ in r], 'sec': [round(s, 2) for _, s in r]}
        print(p, name, 'fini', flush=True)
    json.dump(res, open(dest, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
