"""Listen Up! : des questions sur le sens mieux comprises. Compare la consigne actuelle et une lecture en trois temps (notes de lecture, questions en
trop, contrôle), avec ou sans ce qu'on voit à l'image. Films : Sintel et Tears of Steel (Blender, CC BY 3.0) ; le reste est inventé."""
import json, sys, time, re, base64, subprocess, urllib.request, urllib.error, math, os, glob
def ask(sys_, user, n=300, ex=(), images=(), lp=False, temp=0.2, think=False):
    c = [{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,' + base64.b64encode(open(i,'rb').read()).decode()}} for i in images] + [{'type':'text','text':user}] if images else user
    body = {'messages': [{'role':'system','content':sys_}, *[m for q, r in ex for m in ({'role':'user','content':q}, {'role':'assistant','content':r})], {'role':'user','content':c}], 'temperature': 0 if lp else temp, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': think}}
    if lp: body.update(logprobs=True, top_logprobs=12)
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type':'application/json'})
    j = json.loads(urllib.request.urlopen(r, timeout=1500).read())['choices'][0]
    if lp: return sum(math.exp(q['logprob']) for q in j['logprobs']['content'][0]['top_logprobs'] if q['token'].strip().upper().startswith('Y'))
    return j['message']['content'].strip()
def srt(p):
    out = []
    for b in re.split(r'\n\s*\n', open(p, encoding='utf-8-sig', errors='replace').read().replace('\r', '')):
        m = re.search(r'(\d+):(\d+):(\d+)[,.](\d+) --> (\d+):(\d+):(\d+)[,.](\d+)[^\n]*\n(.+)', b, re.S)
        if m:
            g = list(map(int, m.groups()[:8])); out.append((g[0]*3600+g[1]*60+g[2]+g[3]/1000, g[4]*3600+g[5]*60+g[6]+g[7]/1000, re.sub(r'<[^>]+>', '', m.group(9)).replace('\n', ' ').strip()))
    return out
OLD = """You are a language teacher preparing a listening comprehension worksheet. From the numbered lines, write exactly {n} open questions in English, for students at level {lv}.
Each question asks about the meaning: who, what, where, when, how many, why, how someone feels. Write about the people in the third person ("the speaker", "she"): never "you" or "I".
The answer must be heard in the lines; never repeat a line as a question, never ask about something the lines do not say, never give the answer in the question.
Go through the lines from beginning to end, a different fact each time.
For each question, copy the exact words of the lines that answer it, in the language of the lines (as few words as possible, exactly as written).
One question per line, in this format: line number | question | exact words"""
EX = ("1. I left my keys at my brother's place.\n2. He called me at midnight, and he was furious.\n3. So I walked back in the rain.\n\n4 questions in English:",
      "1 | Where did the speaker leave the keys? | at my brother's place\n2 | When did the brother call? | at midnight\n2 | How did the brother feel? | furious\n3 | What was the weather like? | in the rain")
SEE = """You describe one picture of a video for someone who cannot see it. One or two short sentences: the people (man, woman, child; what they do, how they look: happy, afraid, angry), the place, the important objects. Say only what is visible. Do not guess names. No comment."""
NOTES = """You help a language teacher understand a recording before writing questions. You get the numbered lines that are heard{see}.
Write short notes in English:
Situation: who speaks, to whom, where (say "unclear" if the lines do not tell).
Story: what happens, in order, in 3 to 6 short sentences, each with the line numbers in brackets.
Feelings and reasons: how the people feel and why.
Expressions: the figurative or idiomatic words, and what they mean here.
Do not invent anything. A song often uses images: explain them as images, not as facts."""
NEW = """You are an experienced language teacher preparing a listening comprehension worksheet for students at level {lv}. You get notes about the recording, then the numbered lines the students hear.
Write exactly {n} open questions in English about the meaning. Vary them: facts (who, where, when, what), reasons (why), feelings and attitudes (how does ... feel about ...), consequences, what a person wants or means{deep}.
Rules:
- A question must make sense for someone who has only heard the recording: name the person or the situation ("the man", "the girl", "the singer"), never "you" or "I", never "line 3".
- The answer must be heard in the lines. Never ask about something that is only in the notes or in the pictures, never about something the lines do not say.
- Never give the answer in the question, never turn a line into a question word for word.
- Go through the lines from beginning to end, a different point each time.
For each question, copy the exact words of one line that answer it (exactly as written, 2 to 10 words).
One question per line, in this format: line number | question | exact words"""
CHECK = """You check a listening comprehension exercise. You get notes, some lines, a question, and the words of the lines that should answer it. Say YES only if the question is clear, is correct about the people and the facts, and these words really answer it. Otherwise say NO."""
EXC = [("Lines:\n1. I left my keys at my brother's place.\nQuestion: Where are the keys?\nWords: at my brother's place", "YES"), ("Lines:\n2. He called me at midnight, and he was furious.\nQuestion: Who did the speaker call?\nWords: at midnight", "NO"), ("Lines:\n3. So I walked back in the rain.\nQuestion: How did the speaker go home?\nWords: walked back", "YES"), ("Lines:\n1. I left my keys at my brother's place.\nQuestion: Why was the brother travelling?\nWords: my brother's place", "NO")]
norm = lambda t: re.findall(r"[\w']+", t.lower().replace('’', "'"))
def parse(t, lines):
    out = []
    for l in t.split('\n'):
        m = re.match(r'^\s*(?:[-*•]\s*)?(?:line\s*)?(\d+)[^|]*\|\s*(.+?)\s*\|\s*(.+?)\s*\|?\s*$', l, re.I)
        if not m: print('  REJET format :', l[:120]); continue
        w = norm(m[3]); i = int(m[1]) - 1; near = sorted(range(len(lines)), key=lambda k: abs(k - i))
        at = next((k for k in near[:7] if w and any(norm(lines[k])[s:s+len(w)] == w for s in range(len(norm(lines[k]))))), None)
        if at is None: print('  REJET introuvable :', l[:160]); continue
        out.append((at, m[2], m[3]))
    return out
def go(name, lines, lv, n, scenes=None):
    num = '\n'.join(f'{i+1}. {x}' for i, x in enumerate(lines))
    t = time.time(); r = ask(OLD.format(n=n + 2, lv=lv), f'{num}\n\n{n+2} questions in English, level {lv}:', 700, [EX])
    print(f'\n##### {name} {lv} : ACTUEL'); [print('  A', a + 1, '|', q, '|', w) for a, q, w in parse(r, lines)]; print(f'  TEMPS {time.time()-t:.0f}')
    for lab, sc in (('NOTES', None), ('NOTES+IMAGE', scenes)):
        if lab != 'NOTES' and not sc: continue
        body = num if not sc else '\n'.join(x for i, l in enumerate(lines) for x in ([f'[On screen: {sc[i]}]'] if i in sc else []) + [f'{i+1}. {l}'])
        t = time.time(); notes = ask(NOTES.format(see=', and what is seen on the screen at that moment [between brackets]' if sc else ''), body, 500)
        print(f'\n##### {name} {lv} : {lab}\n' + '\n'.join('  N ' + x for x in notes.split('\n'))); t1 = time.time() - t
        t = time.time(); m = min(2 * n, 14)
        r = ask(NEW.format(n=m, lv=lv, deep=', what can be understood without being said' if lv[0] == 'B' else ''), f'Notes:\n{notes}\n\nLines:\n{num}\n\n{m} questions in English, level {lv}:', 1100, [EX])
        qs = parse(r, lines); t2 = time.time() - t; t = time.time()
        for a, q, w in qs:
            near = '\n'.join(f'{k+1}. {lines[k]}' for k in range(max(0, a - 2), min(len(lines), a + 3)))
            print(f'  B {ask(CHECK, f"Notes: {notes}"[:1500] + chr(10) + f"Lines:{chr(10)}{near}{chr(10)}Question: {q}{chr(10)}Words: {w}", 1, EXC, lp=True):.2f}', a + 1, '|', q, '|', w)
        print(f'  TEMPS notes {t1:.0f} questions {t2:.0f} contrôle {time.time()-t:.0f}', flush=True)
films = [('sintel', 'sintel.srt', 100, 330), ('tos', 'tos.srt', 20, 260)]
for f, s, a, b in films:
    if not os.path.exists(s) or not [x for x in glob.glob(f + '.m*')]: print('ABSENT', s); continue
    cues = [c for c in srt(s) if a <= c[0] < b][:26]; sc, last = {}, -99; t = time.time()
    for i, (x, y, l) in enumerate(cues):
        if x - last < 5: continue
        last = x; jpg = f'{f}{i}.jpg'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str((x + y) / 2), '-i', glob.glob(f + '.m*')[0], '-frames:v', '1', '-vf', 'scale=512:-2', jpg])
        if os.path.exists(jpg):
            t0 = time.time(); sc[i] = ask(SEE, 'Describe this picture.', 90, images=[jpg]).replace('\n', ' '); print(f'  IMAGE {f} {x:.0f}s ({time.time()-t0:.1f} s) « {l[:50]} » : {sc[i]}', flush=True)
    go(f, [c[2] for c in cues], 'B1', 6, sc)
SONG = ["I built a house of paper by the sea","You said the wind would never come for me","But every night I hear it at the door","And I don't sleep like I did before","My mother called, she said come home, my dear","I told her everything is fine out here","I lied, I lied, the roof is on the floor","And I can't find the strength to build some more","So bring your hammer, bring your heart of stone","I was wrong to think I'd make it on my own"]
DIAL = ["Emma, you're soaked! What happened?","The van broke down near the bridge.","Again? Didn't Karim change the alternator last week?","He did, but he fitted the wrong one. He's mortified.","So how did you get here?","I walked. Forty minutes, in this weather.","You could have called me, you know.","My battery was dead, and honestly, I needed to cool off.","Is the boss going to give him the sack?","No, she thinks it's partly her fault. She was rushing him.","Come in, I'll put the kettle on."]
go('chanson', SONG, 'A2', 5); go('dialogue', DIAL, 'B1', 6); go('dialogue', DIAL, 'A2', 3)
