"""Découpe une vidéo en scènes (comme au théâtre : un lieu, un moment), d'après de toutes petites images : les plans d'abord (coupes nettes), puis les plans qui
se ressemblent sont réunis (champ, contrechamp). Même calcul que lib/core/scenes.dart."""
import subprocess, sys
W, H, FPS = 32, 18, 2


def frames(video, a=None, b=None):
    cmd = ['ffmpeg', '-v', 'error', *(['-ss', str(a)] if a else []), '-i', video, *(['-t', str(b - (a or 0))] if b else []), '-an', '-vf', f'fps={FPS},scale={W}:{H}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    d = subprocess.run(cmd, stdout=subprocess.PIPE).stdout; n = W * H * 3
    return [d[i:i + n] for i in range(0, len(d) - n + 1, n)]


def sign(f):
    """Couleurs d'une image : 8 teintes x 3 clartés pour les points colorés, 8 clartés pour les gris ; et la clarté de 4 x 3 cases."""
    h = [0.0] * 32; g = [0.0] * 12
    for p in range(0, len(f), 3):
        r, v, b = f[p], f[p + 1], f[p + 2]; M, m = max(r, v, b), min(r, v, b); d = M - m
        if d < 24 or M < 24: h[24 + M // 32] += 1
        else:
            t = ((v - b) / d) % 6 if M == r else (b - r) / d + 2 if M == v else (r - v) / d + 4
            h[int(t / 6 * 8) % 8 * 3 + (0 if M < 85 else 1 if M < 170 else 2)] += 1
        k = p // 3; g[(k // W) * 3 // H * 4 + (k % W) * 4 // W] += (r * 3 + v * 6 + b) / 10
    n = len(f) / 3
    return [x / n for x in h], [x / (n / 12) for x in g]


def near(a, b):
    """Ressemblance de deux images, de 0 à 1 : la même palette surtout, la même répartition de la lumière un peu."""
    c = sum(min(x, y) for x, y in zip(a[0], b[0])); l = 1 - sum(abs(x - y) for x, y in zip(a[1], b[1])) / 12 / 128
    return .75 * c + .25 * max(0, l)


def scenes(fs, cut=.62, same=.72, back=45, least=12, most=150):
    s = [sign(f) for f in fs]; n = len(s)
    if not n: return [], []
    shots = [0] + [i for i in range(1, n) if near(s[i - 1], s[i]) < cut and (i < 2 or near(s[i - 2], s[i]) < cut + .1)]
    ends = shots[1:] + [n]
    # Chaque plan : trois de ses images
    look = [[s[a], s[(a + b) // 2], s[b - 1]] for a, b in zip(shots, ends)]
    like = lambda i, j: max(near(x, y) for x in look[i] for y in look[j])  # noqa: E731
    bounds = []
    for k in range(1, len(shots)):
        t = shots[k]
        A = [i for i in range(k) if t - ends[i] < back * FPS]; B = [j for j in range(k, len(shots)) if shots[j] - t < back * FPS]
        # Un plan d'avant revient après : c'est encore la même scène
        bounds.append((t, max(like(i, j) for i in A for j in B)))
    cuts = []
    for t, v in sorted(bounds, key=lambda x: x[1]):
        if v < same and all(abs(t - c) >= least * FPS for c in [0, n, *cuts]): cuts.append(t)
    # Une scène trop longue est coupée à son changement de plan le plus net
    while True:
        c = sorted([0, *cuts, n]); long = next(((a, b) for a, b in zip(c, c[1:]) if b - a > most * FPS), None)
        if not long: break
        a, b = long; inside = [(v, t) for t, v in bounds if a + least * FPS <= t <= b - least * FPS]
        cuts.append(min(inside)[1] if inside else (a + b) // 2)
    return [x / FPS for x in shots], [x / FPS for x in sorted([0, *cuts, n])]


if __name__ == '__main__':
    p, s = scenes(frames(sys.argv[1])); print(len(p), 'plans', s)
