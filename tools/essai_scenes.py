"""Une image par moment, ou trois images qui se suivent : le modèle comprend-il mieux l'action ? Films libres de Blender (CC BY 3.0)."""
exec(open('tools/essai_comprehension.py', encoding='utf-8').read().split("films = [")[0])
ONE = "You describe one picture of a video for someone who cannot see it, in one sentence of at most 25 words: who is there, what they do, how they look (happy, afraid, angry), where. Only what is clearly visible. No names, no guesses."
SEQ = "You get {n} pictures of the same video, one second apart, in order. Describe the moment for someone who cannot see it, in one or two sentences of at most 40 words: who is there, what they do from the first picture to the last, how they look (happy, afraid, angry), where. Only what is clearly visible. No names, no guesses."
for f, s, a, b in (('tos', 'tos.srt', 20, 260), ('sintel', 'sintel.srt', 100, 330)):
    if not glob.glob(f + '.m*'): print('ABSENT', f); continue
    last = -99; k = 0
    for x, y, l in srt(s):
        if not a <= x < b or x - last < 20 or k >= 9: continue
        last = x; k += 1; print(f'\n  MOMENT {f} {x:.0f}s « {l} »')
        for w in (512, 384):
            js = []
            for j, d in enumerate((-1, 0, 1)):
                p = f'{f}{k}{j}{w}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(max(0, (x + y) / 2 + d * 1.5)), '-i', glob.glob(f + '.m*')[0], '-frames:v', '1', '-vf', f'scale={w}:-2', p]); js.append(p)
            for lab, im, pr in ((f'1x{w}', js[1:2], ONE), (f'3x{w}', js, SEQ.format(n=3))):
                t = time.time(); r = ask(pr, 'Describe.', 110, images=im).replace('\n', ' '); print(f'  VU {lab} {time.time()-t:.1f}s : {r}', flush=True)
