"""Comprendre une vidéo entière : l'extrait d'un bloc (0.9.96), ou scène par scène, avec des images dans l'ordre ou la vidéo elle-même (« input_video »).
Films libres de Blender (CC BY 3.0) : Sintel et Tears of Steel."""
import os, sys; sys.path.insert(0, 'tools')
exec(open('tools/essai_comprehension.py', encoding='utf-8').read().split("films = [")[0])
from scenes_video import frames, scenes, FPS
from PIL import Image
import io
VIDEO_ONLY = os.environ.get('VIDEO_ONLY') == '1'; COURT = os.environ.get('VIDEO_ONLY') == 'court'  # court : l'extrait d'un bloc et le texte seulement
ONE = "You describe one picture of a video for someone who cannot see it, in one sentence of at most 25 words: who is there, what they do, how they look (happy, afraid, angry), where. Only what is clearly visible. No names, no guesses."
OLD_S = "You help a language teacher. You get the numbered lines of a recording, and what is seen on the screen [between brackets]. Sum it up in English in 60 to 110 words: who the people are and how they are related, where they are, what happens and why, how they feel. Lines have no speaker names: when two people talk, work out who says what. A song uses images: say what they stand for. If something is not clear, say so; never invent."
SC = "You help a language teacher follow a video, scene by scene. You get what happened before, then one scene: {what}. Say in English, in 1 to 3 short sentences (at most 55 words), what happens in this scene, from beginning to end: where it is, who is there, what they do or say, how they feel. The same person can look a little different from one picture to the next. Only what is seen or heard; if something is not clear, leave it out."
ALL = "You help a language teacher. You get the scenes of a video in order, each summed up in a few words. Tell the whole story in English in 80 to 140 words: who the people are and how they are related, where they are, what happens from beginning to end and why, how they feel. Follow the order of the scenes. Keep only what the scenes say; if something is not clear, say so; never invent."
def video(sys_, user, path, n):
    c = [{'type': 'input_video', 'input_video': {'data': base64.b64encode(open(path, 'rb').read()).decode()}}, {'type': 'text', 'text': user}]
    body = {'messages': [{'role': 'system', 'content': sys_}, {'role': 'user', 'content': c}], 'temperature': .2, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try: j = json.loads(urllib.request.urlopen(r, timeout=1500).read()); return j['choices'][0]['message']['content'].strip(), j.get('usage')
    except urllib.error.HTTPError as e: return 'ERREUR ' + e.read()[:300].decode(errors='replace'), None
flat = lambda t: re.sub(r'\s+', ' ', t)
for f, end in (os.environ.get('FILM') and [x for x in (('sintel', 740), ('tos', 590)) if x[0] == os.environ['FILM']] or (('sintel', 740), ('tos', 590))):
    m = glob.glob(f + '.m*')[0]; L = [x for x in srt(f + '.srt') if x[0] < end]
    t = time.time(); fs = frames(m, 0, end); t1 = time.time() - t; shots, cuts = scenes(fs); t2 = time.time() - t - t1
    print(f'\n######## {f} : {len(L)} répliques, {len(shots)} plans, {len(cuts)-1} scènes, images {t1:.0f}s calcul {t2:.0f}s', cuts, flush=True)
    sc = list(zip(cuts, cuts[1:])); mont = Image.new('RGB', (6 * 160, len(sc) * 68))
    pics = {}
    for k, (a, b) in enumerate(sc):
        n = min(6, max(1, round((b - a) / 10))); pics[k] = []
        for j in range(6):
            q = a + (b - a) * (j + .5) / 6; p = f'm{f}{k}_{j}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(q), '-i', m, '-frames:v', '1', '-vf', 'scale=160:68', p])
            if os.path.exists(p): mont.paste(Image.open(p), (j * 160, k * 68))
        for j in range(n):
            q = a + (b - a) * (j + .5) / n; p = f'p{f}{k}_{j}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(q), '-i', m, '-frames:v', '1', '-vf', 'scale=512:-2', p])
            if os.path.exists(p): pics[k].append((q, p))
    if not VIDEO_ONLY:
        o = io.BytesIO(); mont.save(o, 'JPEG', quality=45); s = base64.b64encode(o.getvalue()).decode()
        for i in range(0, len(s), 4000): print('MONT', f, s[i:i + 4000])
    heard = lambda a, b: [l for x, y, l in L if a <= (x + y) / 2 < b]  # noqa: E731
    def story(lab, one):
        t = time.time(); out = []
        for k, (a, b) in enumerate(sc):
            before = ' '.join(out[-3:]); r = flat(one(k, a, b, f"Before: {before or 'nothing yet, this is the beginning.'}\nScene {k+1} of {len(sc)}.")); out.append(r); print(f'  {lab} scène {k+1} {a:.0f}-{b:.0f} {time.time()-t:.0f}s : {r}', flush=True)
        t3 = time.time(); print(f'  HISTOIRE {f} {lab} {t3-t:.0f}s :', flat(ask(ALL, '\n'.join(f'Scene {i+1}: {x}' for i, x in enumerate(out)), 300)), f'({time.time()-t3:.0f}s)', flush=True)
    if not VIDEO_ONLY:
        t = time.time(); D = {k: [(q, flat(ask(ONE, 'Describe this picture.', 60, images=[p]))) for q, p in v] for k, v in pics.items()}; print(f'  IMAGES {sum(map(len, D.values()))} en {time.time()-t:.0f}s', flush=True)
        # 0.9.96 : les images au moment des répliques seulement, tout d'un bloc
        t = time.time(); seq = []; last = -99
        for i, (x, y, l) in enumerate(L):
            if x - last >= 7.5:
                last = x; p = 'o.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str((x + y) / 2), '-i', m, '-frames:v', '1', '-vf', 'scale=512:-2', p]); seq.append('[On screen: ' + flat(ask(ONE, 'Describe this picture.', 60, images=[p])) + ']')
            seq.append(f'{i+1}. {l}')
        print(f'  HISTOIRE {f} ACTUEL {time.time()-t:.0f}s :', flat(ask(OLD_S, '\n'.join(seq), 230)), flush=True)
        def text(k, a, b, u):
            ev = sorted([(q, f'[On screen: {d}]') for q, d in D[k]] + [((x + y) / 2, f'Heard: {l}') for x, y, l in L if a <= (x + y) / 2 < b])
            return ask(SC.format(what='what is seen on the screen [between brackets] and what is heard, in order'), u + '\n' + '\n'.join(x for _, x in ev), 110)
        if not COURT: story('TEXTE', text)
        # Deuxième consigne : les mêmes personnes gardent leur nom d'une scène à l'autre, et le récit final a aussi les répliques
        SC2 = SC + ' A video usually follows the same few people: when someone looks like a person of the scenes before, it is the same person, so call them the same way ("the red-haired girl"). Use a name only if somebody is called by it. Do not comment on the video ("the scene opens", "the mood"): tell what happens.'
        ALL2 = "You help a language teacher. You get the scenes of a video in order: what was understood of each one, and the words heard in it. Tell the whole story in English in 90 to 150 words, as you would tell it to a friend: who the main people are and how they are related, what they want, what happens from beginning to end and why, how it ends. The same people come back from scene to scene, even when they are described a little differently. The words heard are the surest. Follow the order of the scenes. If the link between two scenes is not clear, just tell them one after the other; never invent."
        def two(lab, sc_, with_lines):
            t = time.time(); out = []
            for k, (a, b) in enumerate(sc):
                ev = sorted([(q, f'[On screen: {d}]') for q, d in D[k]] + [((x + y) / 2, f'Heard: {l}') for x, y, l in L if a <= (x + y) / 2 < b])
                before = ' '.join(out[-3:]); r_ = flat(ask(sc_.format(what='what is seen on the screen [between brackets] and what is heard, in order'), f"Before: {before or 'nothing yet, this is the beginning.'}\nScene {k+1} of {len(sc)}.\n" + '\n'.join(x for _, x in ev), 110)); out.append(r_); print(f'  {lab} scène {k+1} : {r_}', flush=True)
            for v in (0, 1):
                body = '\n'.join(f'Scene {i+1}: {x}' + ('\nHeard: ' + ' / '.join(heard(*sc[i])) if with_lines and heard(*sc[i]) else '') for i, x in enumerate(out))
                print(f'  HISTOIRE {f} {lab} {time.time()-t:.0f}s :', flat(ask(ALL2, body, 320)), flush=True)
        two('DEUX', SC2, True)
        def look(k, a, b, u):
            h = heard(a, b); return ask(SC.format(what='its pictures in order, and what is heard'), f"{u}\nThe {len(pics[k])} pictures are in order.\n" + ('Heard: ' + ' / '.join(h) if h else 'Nobody speaks.'), 110, images=[p for _, p in pics[k]])
        if not COURT: story('IMAGES', look)
    def clip(k, a, b, u):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-i', m, '-t', str(b - a), '-an', '-vf', 'scale=384:-2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', 'c.mp4'])
        h = heard(a, b); r, us = video(SC.format(what='the video itself, and what is heard'), u + '\n' + ('Heard: ' + ' / '.join(h) if h else 'Nobody speaks.'), 'c.mp4', 110)
        if k < 2 or r.startswith('ERREUR'): print('   usage', us, r[:300] if r.startswith('ERREUR') else '')
        return r
    if not COURT: story('VIDEO', clip)
