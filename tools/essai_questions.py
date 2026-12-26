"""Listen Up! : la réponse d'abord (des mots exacts d'une réplique, imposés par une grammaire), puis la question ; ensuite un contrôle.
Avec ou sans résumé, avec ou sans ce qu'on voit. Tears of Steel (Blender, CC BY 3.0) ; le reste est inventé."""
import sys, re, json, time, os, glob, subprocess, random
src = open('tools/essai_comprehension.py', encoding='utf-8').read().split("films = [")[0]
exec(src)
def gen(msgs, n, grammar=None, temp=0.3):
    body = {'messages': msgs, 'temperature': temp, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    if grammar: body['grammar'] = grammar
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    try: return json.loads(urllib.request.urlopen(r, timeout=600).read())['choices'][0]['message']['content'].strip()
    except urllib.error.HTTPError as e: return 'ERREUR ' + e.read().decode()[:300]
lit = lambda s: '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'
def spans(l):
    w = l.split(); out = []
    for a in range(len(w)):
        for b in range(a + 1, min(len(w), a + 9) + 1):
            s = re.sub(r'^\W+|\W+$', '', ' '.join(w[a:b]))
            if s and s not in out and not re.search(r'[.!?…] ', s): out.append(s)
    return out
def grammar(l, start): return 'root ::= span " | " q\nspan ::= ' + ' | '.join(map(lit, spans(l))) + '\nq ::= ' + start + ' [^|\\n?]{8,130} "?"'
SUM = """You help a language teacher. You get the numbered lines of a recording{see}. Sum it up in English in 60 to 110 words: who the people are and how they are related, where they are, what happens and why, how they feel. Lines have no speaker names: when two people talk, work out who says what. A song uses images: say what they stand for. If something is not clear, say so; never invent."""
Q = """You are an experienced language teacher. You prepare open questions in English for a listening worksheet, level {lv}: students hear the recording and answer with words they hear.
For the target line you first choose the answer: the words of that line that carry the most interesting information (a fact, a reason, a feeling, an intention). Then you write one question that these words answer.
- The question must be natural and precise: say who and what it is about, using the summary, so that it can be understood without seeing the line.
- Write about the people in the third person, by their name or role ("the singer", "the man", "her mother"). Never "the speaker says", never "in line 3".
- Never use the words of the answer in the question. The words chosen must be the complete answer.
- {deep}
Format: words of the line | question"""
DEEP = {'A2': 'Keep the question short and simple: who, what, where, when, how many, why, how someone feels.', 'B1': 'Prefer why, how, what for, what someone feels, wants, fears or regrets; use who, where, when, how long when the line gives a plain fact.'}
EXQ = [('Summary: The narrator lost touch with his brother after an argument about a car.\nLines around:\n1. I left my keys at my brother\'s place.\n2. He called me at midnight, and he was furious.\n3. So I walked back in the rain.\nTarget line: He called me at midnight, and he was furious.', "furious | How did the narrator's brother feel when he phoned?"),
       ('Summary: A girl tells her friend why she has given up the violin.\nLines around:\n4. My teacher moved to Spain,\n5. and nobody else in town could teach me.\n6. So the violin is in the attic now.\nTarget line: and nobody else in town could teach me.', 'nobody else in town could teach me | Why did the girl stop taking lessons once her teacher had left?')]
CK = """You check a listening worksheet. You get a summary, some lines, a question and the expected answer (words of the lines). Judge strictly: is the question correct about who and what, and do the expected words really answer it? Answer YES or NO."""
EXK = [('Summary: The narrator lost touch with his brother.\nLines:\n1. I left my keys at my brother\'s place.\nQuestion: Where are the keys?\nExpected answer: at my brother\'s place', 'YES'), ('Summary: The narrator lost touch with his brother.\nLines:\n2. He called me at midnight, and he was furious.\nQuestion: Who did the narrator phone at midnight?\nExpected answer: furious', 'NO'), ('Summary: Two friends talk about a trip.\nLines:\n3. So I walked back in the rain.\nQuestion: How did the man get home?\nExpected answer: walked back', 'YES'), ('Summary: Two friends talk about a trip.\nLines:\n4. I paid for the hotel.\nQuestion: Why was the hotel closed?\nExpected answer: I paid for the hotel', 'NO')]
def go2(name, lines, lv, n, scenes=None):
    num = '\n'.join(f'{i+1}. {x}' for i, x in enumerate(lines))
    for lab, sc in (('SEUL', None), ('IMAGE', scenes)):
        if lab == 'IMAGE' and not sc: continue
        body = num if not sc else '\n'.join(x for i, l in enumerate(lines) for x in ([f'[On screen: {sc[i]}]'] if i in sc else []) + [f'{i+1}. {l}'])
        t = time.time(); s = gen([{'role':'system','content':SUM.format(see=', and what is seen on the screen [between brackets]' if sc else '')}, {'role':'user','content':body}], 230).replace('\n', ' ')
        print(f'\n##### {name} {lv} {lab}\n  RESUME ({time.time()-t:.0f} s) {s}', flush=True)
        ok = [i for i, l in enumerate(lines) if len(l.split()) >= 4]; m = min(len(ok), n * 2); pick = [ok[int(k * len(ok) / m)] for k in range(m)]
        sysm = Q.format(lv=lv, deep=DEEP[lv]); t = time.time(); res = []; asked = []
        for i in pick:
            near = '\n'.join(f'{k+1}. {lines[k]}' for k in range(max(0, i - 3), min(len(lines), i + 3)))
            on = next((sc[k] for k in range(i, max(-1, i - 3), -1) if k in sc), '') if sc else ''
            u = f'Summary: {s}\nLines around:\n{near}\n' + (f'On screen: {on}\n' if on else '') + f'Target line: {lines[i]}'
            r = gen([{'role':'system','content':sysm}] + [m for q, a in EXQ for m in ({'role':'user','content':q}, {'role':'assistant','content':a})] + [{'role':'user','content':u}], 70, grammar(lines[i], '("Who" | "What" | "Where" | "When" | "Why" | "How" | "Which")'))
            if ' | ' not in r: print('  RATE', r[:200]); continue
            a, q = r.split(' | ', 1); near = near if len(near) < 900 else lines[i]
            p = ask(CK, f'Summary: {s}\nLines:\n{near}\nQuestion: {q}\nExpected answer: {a}', 1, EXK, lp=True)
            res.append((p, i, q, a))
        for p, i, q, a in res: print(f'  Q {p:.2f} {i+1} | {q} | {a}')
        print(f'  TEMPS {time.time()-t:.0f} pour {len(res)}', flush=True)
SONG = ["I built a house of paper by the sea","You said the wind would never come for me","But every night I hear it at the door","And I don't sleep like I did before","My mother called, she said come home, my dear","I told her everything is fine out here","I lied, I lied, the roof is on the floor","And I can't find the strength to build some more","So bring your hammer, bring your heart of stone","I was wrong to think I'd make it on my own"]
DIAL = ["Emma, you're soaked! What happened?","The van broke down near the bridge.","Again? Didn't Karim change the alternator last week?","He did, but he fitted the wrong one. He's mortified.","So how did you get here?","I walked. Forty minutes, in this weather.","You could have called me, you know.","My battery was dead, and honestly, I needed to cool off.","Is the boss going to give him the sack?","No, she thinks it's partly her fault. She was rushing him.","Come in, I'll put the kettle on."]
go2('chanson', SONG, 'A2', 5); go2('dialogue', DIAL, 'B1', 5)
for f, s, a, b in [('tos', 'tos.srt', 20, 260), ('sintel', 'sintel.srt', 100, 330)]:
    if not os.path.exists(s) or not glob.glob(f + '.m*'): print('ABSENT', s); continue
    cues = [c for c in srt(s) if a <= c[0] < b][:26]; sc, last = {}, -99
    for i, (x, y, l) in enumerate(cues):
        if x - last < 8: continue
        last = x; jpg = f'{f}{i}.jpg'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str((x + y) / 2), '-i', glob.glob(f + '.m*')[0], '-frames:v', '1', '-vf', 'scale=512:-2', jpg])
        if os.path.exists(jpg): sc[i] = ask("You describe one picture of a video for someone who cannot see it, in one sentence of at most 25 words: who is there, what they do, how they look (happy, afraid, angry), where. Only what is clearly visible. No names, no guesses.", 'Describe this picture.', 60, images=[jpg]).replace('\n', ' ')
    print('SCENES', f, json.dumps(sc)); go2(f, [c[2] for c in cues], 'B1', 6, sc)
