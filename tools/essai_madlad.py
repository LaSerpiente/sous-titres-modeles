import json, sys, ctranslate2, sentencepiece as spm
d = sys.argv[1]
v = json.load(open(d + '/shared_vocabulary.json', encoding='utf-8'))
s = set(v)
for c in 'nl sv ru uk ca el pl ro cs ar he iw fa zh ja ko th tr'.split():
    print('JETON', c, f'<2{c}>' in s)
sp = spm.SentencePieceProcessor(d + '/spiece.model')
t = ctranslate2.Translator(d, inter_threads=1, intra_threads=4, compute_type='int8')
S = {'en': 'Wake us up when the storm is over', 'fr': 'Le moteur fait un bruit bizarre quand je freine', 'nl': 'Doe de deur dicht, het is hier koud',
     'ru': 'Закрой дверь, здесь холодно', 'pl': 'Zamknij drzwi, tu jest zimno', 'zh': '请把门关上，这里很冷', 'ar': 'أغلق الباب، الجو بارد هنا'}
T = {'en': 'nl sv ru uk ca el pl ro cs ar he iw fa zh ja ko th tr'.split(), 'fr': 'nl ru pl zh ar'.split()}
for a, x in S.items():
    for b in T.get(a, ['fr', 'en', 'ru', 'zh']):
        if a == b or f'<2{b}>' not in s:
            continue
        r = t.translate_batch([['▁', f'<2{b}>'] + sp.encode(x, out_type=str) + ['</s>']], beam_size=2, repetition_penalty=1.05, max_decoding_length=80)
        print('MADLAD', a, b, '|', sp.decode(r[0].hypotheses[0]), flush=True)
