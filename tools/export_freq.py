"""Listes de fréquence des mots pour les jeux de Sous-titres interactifs (Mind the Gap!, Word Match…).

Source : Leipzig Corpora Collection (Université de Leipzig), CC BY 4.0, via le jeu de données Hugging Face
« cluesurf/leipzig-frequency » (mêmes listes, converties en Parquet). On prend, pour chaque langue, les corpus
de presse et du web les plus récents (1 million de phrases chacun ; pas Wikipédia), on met les mots en minuscules,
on garde ceux faits de lettres (apostrophe ou trait d'union permis à l'intérieur), on fait la moyenne des
fréquences par million entre les corpus, et on écrit les N mots les plus fréquents, un par ligne, du plus fréquent
au moins fréquent.

Usage : python export_freq.py dossier_de_sortie [nombre_de_mots]
"""
import gzip
import os
import re
import sys
from collections import defaultdict

import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download

REPO = 'cluesurf/leipzig-frequency'
TOUTES = {'en': ['eng'], 'es': ['spa'], 'it': ['ita'], 'de': ['deu'], 'pt': ['por', 'por-br', 'por-pt'], 'fr': ['fra'],
         'nl': ['nld'], 'sv': ['swe'], 'ru': ['rus'], 'uk': ['ukr'], 'ca': ['cat'], 'el': ['ell'], 'pl': ['pol'], 'ro': ['ron'],
         'cs': ['ces'], 'ar': ['ara'], 'he': ['heb'], 'fa': ['fas', 'pes'], 'zh': ['zho', 'cmn'], 'ja': ['jpn'], 'ko': ['kor'],
         'th': ['tha'], 'tr': ['tur'], 'hi': ['hin'],
         'fi': ['fin'], 'hr': ['hrv'], 'bg': ['bul'], 'hu': ['hun'], 'da': ['dan', 'dan-dk'], 'id': ['ind', 'ind-id'], 'gl': ['glg'], 'no': ['nob', 'nob-no', 'nor'], 'vi': ['vie', 'vie-vn'],
         'sk': ['slk'], 'sl': ['slv'], 'et': ['ekk', 'est'], 'lv': ['lav', 'lvs'], 'lt': ['lit']}
LANGS = {k: v for k, v in TOUTES.items() if k in os.environ.get('LANGUES', 'en es it de pt fr').split()}
# Lettres, et signes de voyelles (arabe, hébreu, thaï)
L_ = r"(?:[^\W\d_]|[\u0591-\u05C7\u064B-\u065F\u0670\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0900-\u0903\u093A-\u093C\u093E-\u094F\u0962\u0963])+"
WORD = re.compile(rf"^{L_}(?:['’-]{L_})*$")
NAME = re.compile(r'^(?P<src>[a-z-]+?)-(?P<year>\d{4})-(?P<size>\d+[KM])$')


def size_of(s):
    return int(s[:-1]) * (1_000_000 if s.endswith('M') else 1_000)


def pick(api, dirs):
    """Corpus retenus : les 3 de presse et les 2 du web les plus récents, en 1M de préférence (sinon le plus grand)."""
    found = []
    for d in dirs:
        try:
            items = list(api.list_repo_tree(REPO, path_in_repo=f'base/{d}', repo_type='dataset'))
        except Exception as e:  # dossier absent pour cette variante
            print(f'  {d} : absent ({type(e).__name__})')
            continue
        for it in items:
            name = it.path.split('/')[-1]
            m = NAME.match(name)
            if not m:
                continue
            src = m['src']
            kind = 'news' if src.startswith('news') else ('web' if src.startswith('web') else None)
            if kind is None:
                continue
            found.append((kind, int(m['year']), size_of(m['size']), it.path))
    out = []
    for kind, n in (('news', 3), ('web', 2)):
        c = [f for f in found if f[0] == kind]
        # Le plus récent d'abord, le plus grand (jusqu'à 1M) à année égale
        c.sort(key=lambda f: (f[1], min(f[2], 1_000_000)), reverse=True)
        seen = set()
        for f in c:
            if f[1] in seen:
                continue
            seen.add(f[1])
            out.append(f[3])
            if len(seen) == n:
                break
    return out


def load(api, path):
    files = [it.path for it in api.list_repo_tree(REPO, path_in_repo=path, repo_type='dataset')
             if it.path.split('/')[-1].startswith('string.') and it.path.endswith('.parquet')]
    counts = defaultdict(int)
    for f in sorted(files):
        local = hf_hub_download(REPO, f, repo_type='dataset')
        t = pq.read_table(local, columns=['text', 'frequency'])
        for w, n in zip(t.column('text').to_pylist(), t.column('frequency').to_pylist()):
            if w and n and len(w) <= 30 and WORD.match(w):
                counts[w.replace('’', "'").lower()] += n
    total = sum(counts.values()) or 1
    return {w: n * 1e6 / total for w, n in counts.items()}


def direct(lang):
    """Langues absentes du jeu de données : listes de wordfreq (R. Speer, données CC BY-SA 4.0)."""
    if lang == 'th':
        # PyThaiNLP (CC0) : fréquences du Thai National Corpus et du Thai Textbook Corpus, puis sa liste de mots
        from pythainlp.corpus import thai_words, tnc, ttc
        m = {}
        for l in (tnc.word_freqs(), ttc.word_freqs()):
            tot = sum(n for _, n in l) or 1
            for w, n in l:
                if len(w) <= 30 and WORD.match(w):
                    m[w] = m.get(w, 0) + n * 5e5 / tot
        for w in thai_words():
            if len(w) <= 30 and WORD.match(w):
                m.setdefault(w, 1e-6 / len(w))
        print('  PyThaiNLP :', len(m), 'mots', flush=True)
        return [m], ['x/PyThaiNLP words_th, tnc_freq, ttc_freq (CC0 1.0)']
    import wordfreq
    code = {'no': 'nb', 'hr': 'sh'}.get(lang, lang)
    if code not in wordfreq.available_languages('best'):
        return [], []
    m = {w.replace('’', "'").lower(): wordfreq.word_frequency(w, code) * 1e6
         for w in wordfreq.top_n_list(code, 90000) if len(w) <= 30 and WORD.match(w)}
    print('  wordfreq :', lang, len(m), 'mots', flush=True)
    return [m], ['x/wordfreq ' + lang + ' (CC BY-SA 4.0)']


def main():
    out_dir = sys.argv[1]
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
    os.makedirs(out_dir, exist_ok=True)
    api = HfApi()
    sources = []
    for lang, dirs in LANGS.items():
        corpora = pick(api, dirs)
        print(f'{lang} : {corpora}')
        tables = [load(api, c) for c in corpora]
        if not corpora and lang not in ('en', 'es', 'it', 'de', 'pt', 'fr'):
            tables, corpora = direct(lang)
        if not corpora:
            if lang in ('en', 'es', 'it', 'de', 'pt', 'fr'):
                raise SystemExit(f'aucun corpus pour {lang}')
            print(f'aucun corpus pour {lang}')
            continue
        words = set().union(*tables)
        mean = {w: sum(t.get(w, 0.0) for t in tables) / len(tables) for w in words}
        # Un mot vu dans un seul corpus sur plusieurs est souvent un nom propre de l'actualité : on le garde, mais
        # la moyenne le fait déjà descendre.
        ranked = sorted(mean, key=lambda w: (-mean[w], w))[:top]
        with gzip.open(os.path.join(out_dir, f'freq-{lang}.txt.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
            f.write('\n'.join(ranked) + '\n')
        print(f'  {len(ranked)} mots ; en tête : {ranked[:12]}')
        sources.append(f'{lang}: ' + ', '.join(c.split('/', 1)[1] for c in corpora))
    with open(os.path.join(out_dir, 'SOURCES.txt'), 'w', encoding='utf-8') as f:
        f.write('Listes de fréquence tirées de la Leipzig Corpora Collection (Université de Leipzig), CC BY 4.0.\n'
                'D. Goldhahn, T. Eckart, U. Quasthoff : Building Large Monolingual Dictionaries at the Leipzig '
                'Corpora Collection: From 100 to 200 Languages. LREC 2012.\n'
                'Modifications : mots en minuscules, seuls les mots faits de lettres, moyenne des fréquences entre '
                'corpus, classement du plus fréquent au moins fréquent.\n'
                'Corpus utilisés :\n' + '\n'.join(sources) + '\n')


if __name__ == '__main__':
    main()
