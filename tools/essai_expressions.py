"""Les expressions que le dictionnaire connaît et que MADLAD traduit autrement : le modèle de rédaction corrige-t-il le brouillon avec leurs sens ?
Sur de vraies phrases de Tatoeba (CC BY), notées par COMET. Étapes : mt, llm, score, notes."""
import sys, json, gzip, random, re, pickle, unicodedata, collections, math, time, urllib.request
step = sys.argv[1]
N = {'fr':'French','en':'English','es':'Spanish','de':'German'}
def bare(t): return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if not unicodedata.combining(c))
def toks(t): return re.findall(r"[a-z]+", bare(t))
def madlad():
    import ctranslate2, sentencepiece as spm
    return spm.SentencePieceProcessor('m/spiece.model'), ctranslate2.Translator('m', inter_threads=1, intra_threads=4, compute_type='int8')
def enc(sp, x, b): return ['▁', f'<2{b}>'] + sp.encode(x, out_type=str) + ['</s>']
load = lambda: pickle.load(open('d.pkl', 'rb')); save = lambda d: pickle.dump(d, open('d.pkl', 'wb'))
if step == 'mt':
    import simplemma
    sys.argv = ['x', 'aucune']; ns = {}
    src = open('tools/essai_choix.py', encoding='utf-8').read(); exec(src[src.index('IDIOMS = ['):src.index('def madlad')], ns)
    random.seed(5); sp, t = madlad(); D = []
    STOP = set("a an the of to in on at for and or be is it i you he she we they do not that this one ones someone something somebody oneself so as by with from up down out off over le la les de des du un une et a au aux en se ne pas que ce il elle on je tu nous vous etre avoir faire qqn quelqu un quelque chose par pour sur dans get have make take go come put be give let all my your his her their sa son ses leur mon ton".split())
    def stems(words, lang): return {x[:5] for w in words for x in {bare(w), bare(simplemma.lemmatize(w, lang=lang))}}
    for a, b, f in (('en','fr','en-fr'), ('fr','en','en-fr'), ('en','es','en-es'), ('en','de','de-en')):
        dic = json.load(gzip.open(f'dico-{a}.json.gz')); tr = dic['tr'][b]; low = {}
        for k, v in tr.items(): low.setdefault(bare(k), []).extend(x[1] for x in v)
        ent = {}
        for k, v in tr.items():
            w = k.split()
            if 2 <= len(w) <= 6:
                core = [x for x in w if bare(x) not in STOP and len(x) > 2]
                g = [x for x in dict.fromkeys(re.sub(r'\s*\([^)]*\)', '', x[1]).strip() for x in v) if 2 < len(x) < 45][:4]
                if g and core: ent[tuple(bare(x) for x in w)] = (k, g, core)
        def find(line):
            w = [bare(x) for x in re.findall(r"[\w'’-]+", line)]; l = [bare(simplemma.lemmatize(x, lang=a)) for x in w]
            for m in (6, 5, 4, 3, 2):
                for s_ in range(len(w) - m + 1):
                    for c in (tuple(w[s_:s_+m]), tuple([l[s_]] + w[s_+1:s_+m])):
                        if c in ent: return ent[c]
        def literal(core, draft):
            """Chaque mot plein de l'expression (hors le verbe de tête s'il y en a d'autres) se retrouve mot à mot dans le brouillon."""
            have = stems(re.findall(r"\w+", draft), b)
            hit = [bool(have & stems([x for g in low.get(bare(w), [])[:12] for x in re.findall(r"\w+", g) if bare(x) not in STOP and len(x) > 2], b)) for w in core]
            return all(hit) or (len(hit) > 1 and all(hit[1:]))
        A, B = [open(f'tato/{f}/Tatoeba.{f}.{l}', encoding='utf-8').read().split('\n') for l in (a, b)]
        ks = [i for i in range(min(len(A), len(B))) if 4 <= len(A[i].split()) <= 14]; random.shuffle(ks)
        pool = [('tato', A[i].strip(), B[i].strip()) for i in ks[:60000]]
        mine = [('idiome', x[2], x[3]) for x in ns['IDIOMS'] if (x[0], x[1]) == (a, b)]
        used, n, kept = collections.Counter(), 0, 0
        for kind, x, ref in mine + pool:
            hit = find(x)
            if not hit or used[hit[0]] >= 2: 
                if kind == 'idiome': print('SANS', x)
                continue
            used[hit[0]] += 1; n += 1
            d = sp.decode(t.translate_batch([enc(sp, x, b)], beam_size=2, repetition_penalty=1.05, max_decoding_length=120)[0].hypotheses[0])
            have = stems(re.findall(r"\w+", d), b)
            says = any((q := [y for y in re.findall(r"\w+", g) if bare(y) not in STOP and len(y) > 2]) and sum(bool(stems([y], b) & have) for y in q) * 2 >= len(q) for g in hit[1])
            if says or not literal(hit[2], d):
                if kind == 'idiome': print('ECARTEE', x, '|', hit[0], hit[1], '|', d, says)
                continue
            kept += 1; D.append(dict(set=kind, a=a, b=b, src=x, ref=ref, mt=d, expr=hit[0], sens=hit[1]))
            if n >= 700 or kept >= 45: break
        print('PARTS', a, b, 'expressions traduites', n, 'mot à mot', kept, flush=True)
    save(D)
elif step == 'llm':
    def ask(turns, n=120):
        q = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps({'messages': [{'role': r, 'content': t} for r, t in turns], 'temperature': 0.1, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}).encode(), {'Content-Type':'application/json'})
        return json.loads(urllib.request.urlopen(q, timeout=900).read())['choices'][0]['message']['content'].strip()
    D = load(); t0 = time.time()
    for x in D:
        A, B = N[x['a']], N[x['b']]
        x['gate'] = 'YES' in ask([('system', f'You are a bilingual lexicographer. Some expressions can be used literally or figuratively. Read the {A} line and decide whether, in this line, the expression has the given meaning. Answer with one word: YES or NO.'),
            ('user', 'Line: She took a bath before dinner.\nExpression: take a bath\nMeaning: lose a lot of money'), ('assistant', 'NO'),
            ('user', 'Line: The team kicked the bucket list idea around until old Sam kicked the bucket.\nExpression: kick the bucket\nMeaning: die'), ('assistant', 'YES'),
            ('user', f"Line: {x['src']}\nExpression: {x['expr']}\nMeaning: {'; '.join(x['sens'])}")], 3).upper()
        x['g1'] = ask([('system', f'You correct subtitle translations from {A} to {B}. The line contains an expression that the translation program may have translated word for word. You get its possible meanings in {B}. If one of them fits the line and the draft misses it, rewrite the draft so that the expression has this meaning, conjugated and agreeing with the sentence. If the draft is already right, copy it unchanged. Keep the rest. Answer with the {B} translation only.'),
            ('user', f"Line: {x['src']}\nExpression: {x['expr']} = {'; '.join(x['sens'])}\nDraft: {x['mt']}")])
    print('TEMPS', (time.time() - t0) / len(D)); save(D)
    for x in D[::4]: print('LIRE', x['src'], '|', x['expr'], '=', '; '.join(x['sens']), '|', x['mt'], '|', x['g1'], '| ref', x['ref'])
elif step == 'score':
    D = load(); sp, t = madlad()
    for x in D:
        c = [x['mt'], x['g1']]
        g = t.score_batch([enc(sp, y, x['a']) for y in c], [sp.encode(x['src'], out_type=str)] * 2); f = t.score_batch([enc(sp, x['src'], x['b'])] * 2, [sp.encode(y, out_type=str) for y in c])
        x['back'] = [sum(s.log_probs) / len(s.log_probs) for s in g]; x['fwd'] = [sum(s.log_probs) / len(s.log_probs) for s in f]
    save(D)
else:
    from comet import download_model, load_from_checkpoint
    D = load(); cm = load_from_checkpoint(download_model('Unbabel/wmt22-comet-da'))
    S = cm.predict([dict(src=x['src'], mt=y, ref=x['ref']) for x in D for y in (x['mt'], x['g1'])], batch_size=16, gpus=0, num_workers=1).scores
    for i, x in enumerate(D): x['c'] = S[2*i:2*i+2]
    for nom, T in (('tatoeba', [x for x in D if x['set'] == 'tato']), ('idiomes', [x for x in D if x['set'] != 'tato'])):
        m = lambda f: 100 * sum(x['c'][int(f(x))] for x in T) / max(1, len(T))
        bk = lambda x: x['back'][1] - x['back'][0]
        print('RESULTAT', nom, len(T), f"madlad {m(lambda x: 0):.2f} toutes {m(lambda x: 1):.2f} avis {m(lambda x: x['gate']):.2f}", *[f"avis+retour>{k} {m(lambda x: x['gate'] and bk(x) > k):.2f}" for k in (-1.5, -1, -.5, 0)], 'oui', sum(x['gate'] for x in T))
    for x in sorted(D, key=lambda x: x['c'][1] - x['c'][0]):
        print('ECART', f"{100*(x['c'][1]-x['c'][0]):+.0f} {'OUI' if x['gate'] else 'non'} r{x['back'][1]-x['back'][0]:+.2f} | {x['src']} | {x['expr']} = {'; '.join(x['sens'])} | {x['mt']} | {x['g1']}")
