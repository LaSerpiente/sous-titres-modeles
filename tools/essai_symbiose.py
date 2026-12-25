"""La traduction gagne-t-elle à passer par le modèle de rédaction (Qwen3.5) ? MADLAD seul, le modèle seul, et le modèle qui relit le
brouillon de MADLAD avec les répliques voisines. Notes : COMET (wmt22-comet-da) et chrF, sur FLORES-200 (CC BY-SA 4.0) et Tatoeba (CC BY).
Puis, sur des répliques inventées : note d'une traduction d'élève, questions de compréhension."""
import json, os, re, sys, time, urllib.request, random, tarfile, collections, pickle
import ctranslate2, sentencepiece as spm
NAMES = {'fr':'French','en':'English','es':'Spanish','de':'German','it':'Italian','pt':'Portuguese','ar':'Arabic','ja':'Japanese','zh':'Chinese (simplified)','ru':'Russian','nl':'Dutch'}
FL = {'en':'eng_Latn','fr':'fra_Latn','es':'spa_Latn','de':'deu_Latn','ar':'arb_Arab','ja':'jpn_Jpan','zh':'zho_Hans','ru':'rus_Cyrl'}
d, nom = sys.argv[1], sys.argv[2]
sp = spm.SentencePieceProcessor(d + '/spiece.model')
mt = ctranslate2.Translator(d, inter_threads=1, intra_threads=4, compute_type='int8')
def madlad(xs, b):
    r = mt.translate_batch([['▁', f'<2{b}>'] + sp.encode(x, out_type=str) + ['</s>'] for x in xs], beam_size=2, repetition_penalty=1.05, max_decoding_length=160, max_batch_size=8)
    return [sp.decode(y.hypotheses[0]) for y in r]
def ask(sys_, user, n=200, ex=()):
    body = {'messages': [{'role':'system','content':sys_}, *[m for q, r in ex for m in ({'role':'user','content':q}, {'role':'assistant','content':r})], {'role':'user','content':user}], 'temperature': 0.1, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(r, timeout=900).read())['choices'][0]['message']['content'].strip()
ALONE = "You translate film and song subtitles from {a} to {b}. Translate the meaning, not word for word: natural, idiomatic {b}, correct grammar and agreement, same register. Answer with the translation only."
POST = """You check subtitle translations from {a} to {b}. You get the line, the lines around it, and a draft made by a translation program that does not see the other lines.
Correct what is wrong in the draft: meaning, idioms, grammar, agreement, pronouns, register. Keep everything that is right: if the draft is good, copy it unchanged.
Answer with the final {b} translation of the line only. No comment."""
def alone(xs, a, b, ctx): return [ask(ALONE.format(a=NAMES[a], b=NAMES[b]), x) for x in xs]
def post(xs, a, b, ctx):
    dr = madlad(xs, b); out = []
    for i, x in enumerate(xs):
        c = (f'Before: {xs[i-1]}\n' if ctx and i else '') + f'Line: {x}\n' + (f'After: {xs[i+1]}\n' if ctx and i + 1 < len(xs) else '')
        out.append(ask(POST.format(a=NAMES[a], b=NAMES[b]), f'{c}Draft: {dr[i]}'))
    return out
rows = []
def run(corpus, a, b, src, ref, ctx):
    for s, f in (('madlad', lambda *z: madlad(z[0], b)), ('seul', alone), ('relu', post)):
        t = time.time(); h = f(src, a, b, ctx); t = (time.time() - t) / len(src)
        rows.extend(dict(corpus=corpus, dir=f'{a}-{b}', sys=s, src=x, mt=y, ref=z) for x, y, z in zip(src, h, ref))
        print('TEMPS', corpus, a, b, s, f'{t:.2f} s', flush=True)
tarfile.open('flores.tgz').extractall('fl', filter='data')
def fl(l): return open(f'fl/flores200_dataset/devtest/{FL[l]}.devtest', encoding='utf-8').read().strip().split('\n')
for a, b in (('en','fr'), ('fr','en'), ('es','fr'), ('en','ar'), ('ja','fr'), ('en','zh')):
    run('flores', a, b, fl(a)[:30], fl(b)[:30], True)
random.seed(3)
for a, b, f in (('en','fr','en-fr'), ('fr','en','en-fr'), ('en','es','en-es'), ('en','de','de-en')):
    A, B = [open(f'tato/{f}/Tatoeba.{f}.{l}', encoding='utf-8').read().split('\n') for l in (a, b)]
    k = [i for i in range(min(len(A), len(B))) if 6 <= len(A[i].split()) <= 16]
    k = random.sample(k, 50); run('tatoeba', a, b, [A[i] for i in k], [B[i] for i in k], False)
json.dump(rows, open('rows.json', 'w'))
# --- répliques inventées, à lire
D = [('en','fr',["Where have you been, Emma?","I'm beat. I was stuck at the garage all day.","Did they fix it?","They did, but it cost an arm and a leg.","You should have called me, you know.","I didn't want to put you out."]),
     ('en','fr',["He let her down again last night","And now she's done with waiting","Hang in there, the tide will turn","You can't have your cake and eat it"]),
     ('fr','en',["T'en fais pas, on va s'en sortir.","Il s'est encore planté à son examen.","J'en ai marre de faire la queue.","Ça ne casse pas trois pattes à un canard."]),
     ('es','fr',["Me quedé en blanco cuando me preguntó.","No me tomes el pelo, por favor.","Mañana echamos una mano a tu hermana."])]
for a, b, L in D:
    for x, m, s, p in zip(L, madlad(L, b), alone(L, a, b, 1), post(L, a, b, 1)):
        print('LIRE', f'{a}-{b} | {x} | MADLAD {m} | SEUL {s} | RELU {p}', flush=True)
GR = """You grade a student's translation of a subtitle from {a} to {b}. Only the meaning matters: other words, another word order, small spelling mistakes and missing accents are fine.
100 = all the meaning is there; 75 = one small nuance is missing or wrong; 50 = about half of the meaning; 25 = only a word or two is right; 0 = wrong, or the opposite.
Answer with one number: 0, 25, 50, 75 or 100."""
G = [("My brother bought bread and cheese at the market", "Mon frère a acheté du pain et du fromage au marché", [("mon frere a acheter du pain et du fromage au marché",100),("mon frère a pris du pain et du fromage au marché",100),("mon frère a acheté du pain au marché",75),("ma soeur a vendu du pain",25),("il fait beau aujourd'hui",0),("frère fromage",25),("Au marché, mon frangin s'est acheté du pain et du fromage",100)]),
     ("I didn't want to put you out", "Je ne voulais pas te déranger", [("je voulais pas t'embêter",100),("je voulais te déranger",0),("je ne voulais pas te mettre dehors",25),("je ne veux pas te déranger",75),("j'avais pas envie de vous gêner",100)]),
     ("He let her down again last night", "Il l'a encore déçue hier soir", [("il l'a encore laissée tomber hier soir",100),("il l'a déçue",50),("il l'a encore déçue hier soir",100),("elle l'a déçu hier soir",25),("il l'a descendue encore hier nuit",25)]),
     ("The boat went down the river before the morning", "Le bateau a descendu la rivière avant le matin", [("le bato a dessendu la riviere avant le matin",100),("le bateau a coulé dans la rivière",25),("le bateau a descendu la rivière",75),("le bateau a descendu la rivière après le matin",50),("before the morning",0)])]
for src, dr, cs in G:
    for t, w in cs:
        r = ask(GR.format(a='English', b='French'), f'Line: {src}\nOne correct translation: {dr}\nStudent: {t}\nGrade:', 5)
        print('NOTE', f'attendu {w} donné {r} | {t}', flush=True)
QG = """You are a language teacher preparing a listening comprehension worksheet. From the numbered lines, write exactly {n} open questions in {q}, for students at level {lv}.
Each question asks about the meaning: who, what, where, when, how many, why, how someone feels. The answer must be heard in the lines; never ask about something the lines do not say, never give the answer in the question.
Go through the lines from beginning to end, a different fact each time.
For each question, copy the exact words of the lines that answer it (as few words as possible, exactly as written).
One question per line, in this format: line number | question | exact words"""
for L, q, lv in (([x for a, b, L in D[:2] for x in L], 'English', 'A2'), (["We took the night train to the coast.","Eleven hours, and nobody slept.","My sister had packed nine sandwiches and one umbrella.","When we arrived, the sea was grey and the hotel was closed.","So we ate on the beach and laughed until it rained."], 'English', 'B1'),
                 (["We took the night train to the coast.","Eleven hours, and nobody slept.","My sister had packed nine sandwiches and one umbrella.","When we arrived, the sea was grey and the hotel was closed.","So we ate on the beach and laughed until it rained."], 'French', 'A2'),
                 (["Ma tante tient une boulangerie dans le port.","Tous les matins, elle se lève à quatre heures.","Elle dit que le bruit des bateaux lui tient compagnie."], 'French', 'B1')):
    t = time.time(); r = ask(QG.format(n=5, q=q, lv=lv), '\n'.join(f'{i+1}. {x}' for i, x in enumerate(L)), 500)
    for l in r.split('\n'): print('QUESTION', l)
    print('QUESTION --', f'{time.time()-t:.1f} s', flush=True)
