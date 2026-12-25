"""Suite de essai_symbiose : la relecture par le modèle abîme plus qu'elle ne corrige. Peut-il choisir entre plusieurs traductions, ou
retraduire une expression dont le dictionnaire donne le sens ? Étapes : mt (candidats de MADLAD), llm, score (MADLAD dans les deux sens), notes."""
import json, sys, random, pickle, os, math, urllib.request, collections, time
step = sys.argv[1]
N = {'fr':'French','en':'English','es':'Spanish','de':'German'}
IDIOMS = [ # réplique, traduction de référence, expression, son sens
 ('en','fr',"I didn't want to put you out","Je ne voulais pas te déranger","put someone out","déranger, embêter"),
 ('en','fr',"It cost her an arm and a leg","Ça lui a coûté les yeux de la tête","cost an arm and a leg","coûter les yeux de la tête"),
 ('en','fr',"I'm beat, let's go home","Je suis crevé, rentrons","beat","crevé, épuisé"),
 ('en','fr',"He let her down again last night","Il l'a encore déçue hier soir","let someone down","décevoir, laisser tomber"),
 ('en','fr',"We had to call it a day","On a dû s'arrêter là pour aujourd'hui","call it a day","s'arrêter là pour aujourd'hui"),
 ('en','fr',"Break a leg tonight, my friend","Bonne chance pour ce soir, mon ami","break a leg","bonne chance, merde"),
 ('en','fr',"She turned him down twice","Elle l'a repoussé deux fois","turn someone down","refuser, repousser"),
 ('en','fr',"I ran into my old teacher at the station","Je suis tombé sur mon ancien professeur à la gare","run into","tomber sur, rencontrer par hasard"),
 ('en','fr',"My boss is always on my back","Mon patron est toujours sur mon dos","on someone's back","sur le dos de quelqu'un"),
 ('en','fr',"They hit it off right away","Ils se sont tout de suite bien entendus","hit it off","bien s'entendre"),
 ('en','fr',"I can't make out what he says","Je n'arrive pas à comprendre ce qu'il dit","make out","distinguer, comprendre"),
 ('en','fr',"We're running out of time","On n'a presque plus de temps","run out of","être à court de"),
 ('en','fr',"It's raining cats and dogs","Il pleut des cordes","rain cats and dogs","pleuvoir des cordes"),
 ('en','fr',"He's got a chip on his shoulder","Il est aigri","have a chip on one's shoulder","être aigri, en vouloir à tout le monde"),
 ('en','fr',"You can't have your cake and eat it","On ne peut pas avoir le beurre et l'argent du beurre","have one's cake and eat it","avoir le beurre et l'argent du beurre"),
 ('en','fr',"Give me a hand with these boxes","Donne-moi un coup de main avec ces cartons","give a hand","donner un coup de main"),
 ('en','fr',"She made up the whole story","Elle a inventé toute l'histoire","make up","inventer"),
 ('en','fr',"I'm fed up with this old car","J'en ai marre de cette vieille voiture","fed up","en avoir marre"),
 ('fr','en',"Il s'est encore planté à son examen","He failed his exam again","se planter","to fail, to mess up"),
 ('fr','en',"Ça ne casse pas trois pattes à un canard","It's nothing to write home about","ne pas casser trois pattes à un canard","to be nothing special"),
 ('fr','en',"J'ai posé un lapin à mon cousin","I stood my cousin up","poser un lapin","to stand someone up"),
 ('fr','en',"Elle a le cafard depuis lundi","She's been feeling down since Monday","avoir le cafard","to feel down, to have the blues"),
 ('fr','en',"On s'est fait rouler par le vendeur","We got ripped off by the salesman","se faire rouler","to get ripped off"),
 ('fr','en',"Il pleut des cordes ce matin","It's pouring with rain this morning","pleuvoir des cordes","to rain cats and dogs"),
 ('fr','en',"Tu me casses les pieds avec ta radio","You're getting on my nerves with your radio","casser les pieds","to annoy, to get on someone's nerves"),
 ('fr','en',"Il est tombé dans les pommes au garage","He fainted at the garage","tomber dans les pommes","to faint, to pass out")]
def madlad():
    import ctranslate2, sentencepiece as spm
    return spm.SentencePieceProcessor('m/spiece.model'), ctranslate2.Translator('m', inter_threads=1, intra_threads=4, compute_type='int8')
def enc(sp, x, b): return ['▁', f'<2{b}>'] + sp.encode(x, out_type=str) + ['</s>']
def ask(turns, n=120, lp=False):
    body = {'messages': [{'role': r, 'content': t} for r, t in turns], 'temperature': 0 if lp else 0.1, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    if lp: body.update(logprobs=True, top_logprobs=15)
    q = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    c = json.loads(urllib.request.urlopen(q, timeout=900).read())['choices'][0]
    return c if lp else c['message']['content'].strip()
load = lambda: pickle.load(open('d.pkl', 'rb')); save = lambda d: pickle.dump(d, open('d.pkl', 'wb'))
if step == 'mt':
    random.seed(11); D = []
    for a, b, f in (('en','fr','en-fr'), ('fr','en','en-fr'), ('en','es','en-es'), ('en','de','de-en')):
        A, B = [open(f'tato/{f}/Tatoeba.{f}.{l}', encoding='utf-8').read().split('\n') for l in (a, b)]
        k = [i for i in range(min(len(A), len(B))) if 5 <= len(A[i].split()) <= 16]
        D += [dict(set='tato', a=a, b=b, src=A[i].strip(), ref=B[i].strip()) for i in random.sample(k, 60)]
    D += [dict(set='idiomes', a=a, b=b, src=s, ref=r, expr=e, sens=g) for a, b, s, r, e, g in IDIOMS]
    sp, t = madlad()
    for x in D:
        y = t.translate_batch([enc(sp, x['src'], x['b'])], beam_size=2, repetition_penalty=1.05, max_decoding_length=120)[0]
        z = t.translate_batch([enc(sp, x['src'], x['b'])], beam_size=6, num_hypotheses=5, max_decoding_length=120)[0]
        x['mt'] = sp.decode(y.hypotheses[0]); x['nbest'] = list(dict.fromkeys([x['mt']] + [sp.decode(h) for h in z.hypotheses]))
    save(D)
elif step == 'llm':
    D = load(); t0 = time.time()
    for x in D:
        A, B = N[x['a']], N[x['b']]
        x['seul'] = ask([('system', f'You translate film and song subtitles from {A} to {B}. Translate the meaning, not word for word: natural, idiomatic {B}, correct grammar and agreement, same register. Answer with the translation only.'), ('user', x['src'])])
        c = x['nbest'] + ([x['seul']] if x['seul'] not in x['nbest'] else [])
        x['cand'] = c
        P = [0.0] * len(c)
        for order in (list(range(len(c))), list(range(len(c)))[::-1]):
            r = ask([('system', f'You compare {B} translations of a {A} subtitle. Choose the one with the right meaning that sounds most natural in {B}. Answer with its letter only.'),
                     ('user', f"{x['src']}\n\n" + '\n'.join(f'{chr(65+i)}. {c[k]}' for i, k in enumerate(order)))], 1, True)
            for q in r['logprobs']['content'][0]['top_logprobs']:
                i = ord(q['token'].strip()[:1] or '?') - 65
                if 0 <= i < len(c) and len(q['token'].strip()) == 1: P[order[i]] += math.exp(q['logprob']) / 2
        x['llm'] = P
        if 'expr' in x:
            x['guide'] = ask([('system', f'You correct subtitle translations from {A} to {B}. The line contains an expression that the translation program may have translated word for word. You get its meaning in {B}. Rewrite the translation so that the expression has this meaning here, conjugated and agreeing with the sentence. Keep the rest. Answer with the {B} translation only.'),
              ('user', f"Line: {x['src']}\nExpression: {x['expr']} = {x['sens']}\nDraft: {x['mt']}")])
            print('IDIOME', x['src'], '| MADLAD', x['mt'], '| SEUL', x['seul'], '| GUIDE', x['guide'], flush=True)
    print('TEMPS llm', (time.time() - t0) / len(D)); save(D)
    # morceaux
    for L, T, ps in (("I want to lie down, like the captain did, on Monday", "Je veux m'allonger, comme le capitaine l'a fait, lundi", ["I want to lie down", "captain did", "Monday"]),
                     ("She turned the old radio down before he could pick up the phone", "Elle a baissé la vieille radio avant qu'il puisse décrocher le téléphone", ["turned … down", "he could pick up", "the phone", "old"]),
                     ("They used to run a bakery by the harbour, but the bank took it back", "Ils tenaient une boulangerie près du port, mais la banque l'a reprise", ["used to run", "by the harbour", "took it back", "bakery"])):
        for p in ps:
            ex = "She picked the kids up after work, like her sister did"; ex2 = "Elle est passée prendre les enfants après le travail, comme sa sœur"
            u = lambda l, t, p: f'Line: {l}\nIts French translation: {t}\nPart: {p}'
            print('MORCEAU', p, '->', ask([('system', 'You translate one part of a subtitle from English to French, with the meaning it has in the line. Translate only the part, nothing from the rest of the line. "…" marks words left out. Answer with the French translation of the part only, no quotation marks, no comment.'),
                ('user', u(ex, ex2, 'picked … up')), ('assistant', 'est passée prendre'), ('user', u(ex, ex2, 'her sister did')), ('assistant', "sa sœur l'a fait"), ('user', u(L, T, p))]), flush=True)
    # questions, avec un exemple
    SY = lambda n, q, lv: f"""You are a language teacher preparing a listening comprehension worksheet. From the numbered lines, write exactly {n} open questions in {q}, for students at level {lv}.
Each question asks about the meaning: who, what, where, when, how many, why, how someone feels. Write about the people in the third person ("the speaker", "she"): never "you" or "I".
The answer must be heard in the lines; never repeat a line as a question, never ask about something the lines do not say, never give the answer in the question.
Go through the lines from beginning to end, a different fact each time.
For each question, copy the exact words of the lines that answer it, in the language of the lines (as few words as possible, exactly as written).
One question per line, in this format: line number | question | exact words"""
    EXL = "1. I left my keys at my brother's place.\n2. He called me at midnight, and he was furious.\n3. So I walked back in the rain."
    EX = {'English': "1 | Where did the speaker leave the keys? | at my brother's place\n2 | When did the brother call? | at midnight\n2 | How did the brother feel? | furious\n3 | What was the weather like? | in the rain",
          'French': "1 | Où la personne a-t-elle laissé ses clés ? | at my brother's place\n2 | Quand le frère a-t-il appelé ? | at midnight\n2 | Comment se sentait le frère ? | furious\n3 | Quel temps faisait-il ? | in the rain"}
    T1 = ["We took the night train to the coast.","Eleven hours, and nobody slept.","My sister had packed nine sandwiches and one umbrella.","When we arrived, the sea was grey and the hotel was closed.","So we ate on the beach and laughed until it rained."]
    T2 = ["Where have you been, Emma?","I'm beat. I was stuck at the garage all day.","Did they fix it?","They did, but it cost an arm and a leg.","You should have called me, you know.","I didn't want to put you out."]
    T3 = ["Ma tante tient une boulangerie dans le port.","Tous les matins, elle se lève à quatre heures.","Elle dit que le bruit des bateaux lui tient compagnie."]
    QS = []
    for L, q, lv in ((T1,'English','A2'),(T1,'French','B1'),(T2,'English','B1'),(T2,'French','A2'),(T3,'French','A2'),(T3,'English','A2')):
        r = ask([('system', SY(4, q, lv)), ('user', EXL), ('assistant', EX[q]), ('system', SY(6, q, lv))][:3] + [('user', '\n'.join(f'{i+1}. {l}' for i, l in enumerate(L)) + f'\n\n{min(6, len(L)+1)} questions in {q}, level {lv}:')], 500)
        for l in r.split('\n'): print('QUESTION', l, flush=True)
        if q == 'English': QS += [l.split('|')[1].strip() for l in r.split('\n') if l.count('|') == 2]
        print('QUESTION --')
    # réponses dans une autre langue : directement, avec les répliques traduites, ou dans la langue des répliques puis traduites
    AN = lambda l: f"You write the model answer of a listening exercise, for a language teacher.\nYou get the lines the students hear, the key elements the teacher picked in them, and the teacher's question.\nRules:\n- Answer the question directly, in ONE short, natural, grammatical sentence in {l}.\n- Use every key element, expressed in {l}; never leave a word in another language.\n- Say only what the lines say. If the speaker says \"I\", write about the speaker in the third person; follow the question for he/she.\n- Never repeat the question. No comment, no quotation marks."
    U = lambda ls, k, q, l: 'Lines:\n' + '\n'.join(ls) + f'\nKey elements: {k}\nQuestion: {q}\nLanguage: {l}'
    A = []
    for ls, tr, k, q, qe in ((["I'm beat, I was stuck at the garage all day.","They fixed the brakes, but it cost me an arm and a leg."],["Je suis crevé, j'ai été coincé au garage toute la journée.","Ils ont réparé les freins, mais ça m'a coûté les yeux de la tête."],"stuck at the garage all day","Pourquoi est-il fatigué ?","Why is he tired?"),
        (["She used to sail every summer with her grandfather.","Now the boat sleeps under a sheet, and nobody dares to touch it."],["Elle faisait de la voile tous les étés avec son grand-père.","Maintenant le bateau dort sous une bâche, et personne n'ose y toucher."],"sleeps under a sheet; nobody dares to touch it","Que devient le bateau aujourd'hui ?","What has become of the boat today?"),
        (["We ran out of petrol ten miles from the harbour.","So my brother walked, and I slept on the back seat."],["Nous sommes tombés en panne d'essence à dix miles du port.","Alors mon frère a marché, et j'ai dormi sur la banquette arrière."],"ran out of petrol; my brother walked","Que s'est-il passé avant le port ?","What happened before the harbour?")):
        print('REPONSE directe', q, '->', ask([('system', AN('French')), ('user', U(ls, k, q, 'French'))]), flush=True)
        print('REPONSE aidée', q, '->', ask([('system', AN('French')), ('user', U([f'{a} (= {b})' for a, b in zip(ls, tr)], k, q, 'French'))]), flush=True)
        A.append(ask([('system', AN('English')), ('user', U(ls, k, qe, 'English'))])); print('REPONSE anglaise', qe, '->', A[-1], flush=True)
    pickle.dump(A + QS, open('a.pkl', 'wb'))
elif step == 'score':
    D = load(); sp, t = madlad()
    for a in pickle.load(open('a.pkl', 'rb')): print('TRADUITE', a, '->', sp.decode(t.translate_batch([enc(sp, a, 'fr')], beam_size=2, repetition_penalty=1.05)[0].hypotheses[0]), flush=True)
    for x in D:
        f = t.score_batch([enc(sp, x['src'], x['b'])] * len(x['cand']), [sp.encode(c, out_type=str) for c in x['cand']])
        g = t.score_batch([enc(sp, c, x['a']) for c in x['cand']], [sp.encode(x['src'], out_type=str)] * len(x['cand']))
        x['fwd'] = [sum(s.log_probs) / len(s.log_probs) for s in f]; x['back'] = [sum(s.log_probs) / len(s.log_probs) for s in g]
    save(D)
else:
    import torch, sacrebleu
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    M = 'MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7'
    tk = AutoTokenizer.from_pretrained(M); nm = AutoModelForSequenceClassification.from_pretrained(M).eval()
    def ent(p):
        with torch.no_grad(): return torch.softmax(nm(**tk([a for a, _ in p], [b for _, b in p], return_tensors='pt', padding=True, truncation=True)).logits, -1)[:, 0].tolist()
    D = load()
    for x in D: x['nli'] = [min(a, b) for a, b in zip(ent([(x['src'], c) for c in x['cand']]), ent([(c, x['src']) for c in x['cand']]))]
    from comet import download_model, load_from_checkpoint
    cm = load_from_checkpoint(download_model('Unbabel/wmt22-comet-da'))
    R = [dict(src=x['src'], mt=c, ref=x['ref']) for x in D for c in x['cand'] + ([x['guide']] if 'guide' in x else [])]
    S = iter(cm.predict(R, batch_size=16, gpus=0, num_workers=1).scores)
    for x in D:
        x['c'] = [next(S) for _ in x['cand']]
        if 'guide' in x: x['cg'] = next(S)
    pick = {'madlad': lambda x: 0, 'beam6': lambda x: 1 if len(x['nbest']) > 1 else 0, 'seul': lambda x: x['cand'].index(x['seul']), 'oracle': lambda x: max(range(len(x['c'])), key=lambda i: x['c'][i])}
    def mix(lb, ll, ln):
        return lambda x: max(range(len(x['cand'])), key=lambda i: x['fwd'][i] + lb * x['back'][i] + ll * math.log(x['llm'][i] + .02) + ln * math.log(x['nli'][i] + .02))
    for lb in (0, .5, 1):
        for ll in (0, .1, .3, 1):
            for ln in (0, .1, .3): pick[f'choix retour={lb} llm={ll} nli={ln}'] = mix(lb, ll, ln)
    T = [x for x in D if x['set'] == 'tato']; I = [x for x in D if x['set'] == 'idiomes']
    for k, f in pick.items(): print('RESULTAT', f'{k:38s}', *[f"{n} {100*sum(x['c'][f(x)] for x in s)/len(s):.2f}" for n, s in (('pairs', T[::2]), ('impairs', T[1::2]), ('idiomes', I))])
    print('RESULTAT guide idiomes', f"{100*sum(x['cg'] for x in I)/len(I):.2f}")
    b = mix(1, .3, .1)
    for x in T:
        i = b(x)
        if abs(x['c'][i] - x['c'][0]) > .04: print('ECART', f"{100*(x['c'][i]-x['c'][0]):+.0f} | {x['src']} | {x['mt']} | {x['cand'][i]}")
    G = [("My brother bought bread and cheese at the market", [("mon frere a acheter du pain et du fromage au marché",100),("mon frère a acheté du pain au marché",75),("ma soeur a vendu du pain",25),("il fait beau aujourd'hui",0),("frère fromage",25),("Au marché, mon frangin s'est acheté du pain et du fromage",100),("mon frère a acheté du pain",50),("mon frère a acheté quelque chose",25)]),
         ("I didn't want to put you out", [("je voulais pas t'embêter",100),("je voulais te déranger",0),("je ne voulais pas te mettre dehors",25),("je ne veux pas te déranger",75)]),
         ("He let her down again last night", [("il l'a encore laissée tomber hier soir",100),("il l'a déçue",50),("il l'a déçue hier soir",75),("elle l'a déçu hier soir",25)]),
         ("The boat went down the river before the morning", [("le bateau a descendu la riviere avant le matin",100),("le bateau a coulé dans la rivière",25),("le bateau a descendu la rivière",75),("le bateau a descendu la rivière après le matin",50)])]
    for s, cs in G:
        for c, w in cs:
            a, b2 = ent([(s, c), (c, s)]); print('NLI', f'attendu {w} aller {a:.2f} retour {b2:.2f} | {c}')
