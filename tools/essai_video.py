"""Comprendre une vidéo entière : l'extrait d'un bloc (0.9.96), ou scène par scène, avec des images dans l'ordre ou la vidéo elle-même (« input_video »).
Films libres de Blender (CC BY 3.0) : Sintel et Tears of Steel."""
import os, sys; sys.path.insert(0, 'tools')
exec(open('tools/essai_comprehension.py', encoding='utf-8').read().split("films = [")[0])
from scenes_video import frames, scenes, FPS
from PIL import Image
import io
VIDEO_ONLY = os.environ.get('VIDEO_ONLY') == '1'; COURT = os.environ.get('VIDEO_ONLY') == 'court'  # court : l'extrait d'un bloc et le texte seulement
SC = "You help a language teacher follow a video, scene by scene. You get what happened before, then one scene: {what}. Say in English, in 1 to 3 short sentences (at most 55 words), what happens in this scene, from beginning to end: where it is, who is there, what they do or say, how they feel. The same person can look a little different from one picture to the next. Only what is seen or heard; if something is not clear, leave it out."
SC2 = SC + ' A video usually follows the same few people: when someone looks like a person of the scenes before, it is the same person, so call them the same way ("the red-haired girl"). Use a name only if somebody is called by it. Do not comment on the video ("the scene opens", "the mood"): tell what happens.'
ALL2 = "You help a language teacher. You get the scenes of a video in order: what was understood of each one, and the words heard in it. Tell the whole story in English in 90 to 150 words, as you would tell it to a friend: who the main people are and how they are related, what they want, what happens from beginning to end and why, how it ends. The same people come back from scene to scene, even when they are described a little differently. The words heard are the surest. Follow the order of the scenes. If the link between two scenes is not clear, just tell them one after the other; never invent."
SC3 = SC2 + ' The words after "Before" only help you recognise the people: never repeat them, and tell only what is new in this scene.'
SEUL = 'You help a language teacher. You get one scene of a video, and what is heard in it. Say in English, in 2 to 4 short sentences (at most 65 words), what happens, from beginning to end: where it is, who is there (describe each person in two or three words: "the red-haired girl"), what they do to each other, how they feel. Only what is seen or heard; if something is not clear, leave it out. Use a name only if somebody is called by it. Do not comment on the video ("the scene opens", "the camera"): tell what happens.'
def video(sys_, user, path, n):
    c = [{'type': 'input_video', 'input_video': {'data': base64.b64encode(open(path, 'rb').read()).decode()}}, {'type': 'text', 'text': user}]
    body = {'messages': [{'role': 'system', 'content': sys_}, {'role': 'user', 'content': c}], 'temperature': .2, 'max_tokens': n, 'chat_template_kwargs': {'enable_thinking': False}}
    r = urllib.request.Request('http://127.0.0.1:8099/v1/chat/completions', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try: j = json.loads(urllib.request.urlopen(r, timeout=1500).read()); return j['choices'][0]['message']['content'].strip(), j.get('usage')
    except urllib.error.HTTPError as e: return 'ERREUR ' + e.read()[:300].decode(errors='replace'), None
flat = lambda t: re.sub(r'\s+', ' ', t)
W = os.environ['LARGEUR']; FAST = int(os.environ['VITE']); f = os.environ['FILM']; end = {'sintel': 740, 'tos': 590}[f]
m = glob.glob(f + '.m*')[0]; L = [x for x in srt(f + '.srt') if x[0] < end]; shots, cuts = scenes(frames(m, 0, end)); sc = list(zip(cuts, cuts[1:]))
heard = lambda a, b: [l for x, y, l in L if a <= (x + y) / 2 < b]  # noqa: E731
print('######', os.environ['NOM'], f, W, os.environ['FPS'], cuts); t = time.time(); out = []; toks = 0
for k, (a, b) in enumerate(sc):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-i', m, '-t', str(b - a), '-an', '-vf', f'fps={4 if FAST == 1 else 1},setpts=PTS/{FAST},scale={W}:-2', '-c:v', 'mpeg4', '-q:v', '4', 'c.mp4'])
    h = heard(a, b); t1 = time.time(); before = ' '.join(out[-3:])
    r, us = video(SEUL, ('Heard: ' + ' / '.join(h) if h else 'Nobody speaks.'), 'c.mp4', 110)
    out.append(flat(r)); toks += (us or {}).get('prompt_tokens', 0); print(f'  scène {k+1} {a:.0f}-{b:.0f} {time.time()-t1:.0f}s {(us or {}).get("prompt_tokens")} : {out[-1]}', flush=True)
print(f'  TOTAL {os.environ["NOM"]} {f} {W} {os.environ["FPS"]} : {time.time()-t:.0f}s pour {end}s de film, {toks} jetons')
body = '\n'.join(f'Scene {i+1}: {x}' + ('\nHeard: ' + ' / '.join(heard(*sc[i])) if heard(*sc[i]) else '') for i, x in enumerate(out))
for _ in (0, 1): print('  HISTOIRE', flat(ask(ALL2, body, 320)), flush=True)
