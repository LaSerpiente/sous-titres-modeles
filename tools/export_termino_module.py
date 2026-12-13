"""Module complémentaire de vocabulaire de Sous-titres interactifs : noms d'organismes, titres de postes, titres de
documents et de programmes, administration publique. Source : TERMIUM Plus®, gouvernement du Canada (Licence du
gouvernement ouvert – Canada), domaines « Appellations » et « Administration ».

Un fichier trié par langue de traduction (fr, es, pt) : « terme anglais<TAB>traductions (|)<TAB>domaines (|) »,
termino-module-en-xx.tsv.gz, lu par le logiciel par recherche dichotomique.

Usage : python3 export_termino_module.py <dossier de sortie>
"""
import collections
import csv
import gzip
import io
import os
import re
import sys
import time
import urllib.request
import zipfile

UA = {'User-Agent': 'SousTitresInteractifs-terminologie/1.0 (https://github.com/LaSerpiente/sous-titres-modeles)'}
BASE = 'https://donnees-data.tpsgc-pwgsc.gc.ca/bt1/tp-tp/'
ZIPS = ['domaine-subject-administration.zip', 'domaine-Appellations-subject-NamesAndTitles.zip']
COLS = {
    'fr': ('TERME_FR', 'TERME_FR_PARAMETRE', 'SYNONYMES_FR'),
    'es': ('TERME_TERM_ES', 'TERME_TERM_PARAM_ES', 'SYNO_ES'),
    'pt': ('TERME_TERM_PT', 'TERME_TERM_PARAM_PT', 'SYNO_PT'),
}


def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print('  échec', url, e, flush=True)
            time.sleep(10 * (k + 1))
    raise SystemExit('téléchargement impossible : ' + url)


def rows(raw):
    for enc in ('utf-8-sig', 'cp1252', 'latin-1'):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return csv.DictReader(io.StringIO(text))


def clean(t):
    t = (t or '').replace('""', '"').replace('\t', ' ').replace('|', '/').strip()
    t = re.sub(r'\s+', ' ', t)
    return t


def ok(param):
    p = (param or '').lower()
    return not any(x in p for x in ('avoid', 'à éviter', 'obsolete', 'objectionable', 'incorrect', 'proposal'))


def terms(r, term, param, syn):
    out = []
    t = clean(r.get(term))
    if t and ok(r.get(param)):
        out.append(t)
    for s in (r.get(syn) or '').split(';'):
        s = clean(s)
        if s and s not in out and len(out) < 4:
            out.append(s)
    return [x for x in out if len(x) <= 160]


def key(t):
    t = t.strip().strip('"«»“”').strip().lower().replace('’', "'").replace('‘', "'")
    return re.sub(r'\s+', ' ', t)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'out'
    os.makedirs(out, exist_ok=True)
    by = {l: collections.defaultdict(lambda: ([], [])) for l in COLS}
    for z in ZIPS:
        zf = zipfile.ZipFile(io.BytesIO(get(BASE + z)))
        n = 0
        for name in zf.namelist():
            if not name.lower().endswith('.csv'):
                continue
            for r in rows(zf.read(name)):
                en = [t for t in terms(r, 'TERM_EN', 'TERM_EN_PARAMETER', 'SYNONYMS_EN') if len(t.split()) <= 14]
                if not en:
                    continue
                subj = clean((r.get('SUBJECT_EN') or '').split(';')[0])
                for l, (c1, c2, c3) in COLS.items():
                    ts = terms(r, c1, c2, c3)
                    if not ts:
                        continue
                    for e in en:
                        k = key(e)
                        if len(k) < 2:
                            continue
                        trs, subs = by[l][k]
                        for t in ts:
                            if t not in trs and len(trs) < 4:
                                trs.append(t)
                        if subj and subj not in subs and len(subs) < 2:
                            subs.append(subj)
                n += 1
        print(z, n, 'fiches', flush=True)
    for l, m in by.items():
        lines = [f'{k}\t{"|".join(v[0])}\t{"|".join(v[1])}' for k, v in sorted(m.items()) if v[0]]
        data = ('\n'.join(lines) + '\n').encode('utf-8')
        p = os.path.join(out, f'termino-module-en-{l}.tsv.gz')
        with gzip.open(p, 'wb', compresslevel=9) as g:
            g.write(data)
        print(l, len(lines), 'termes ;', os.path.getsize(p), 'octets', flush=True)
    with open(os.path.join(out, 'termino-module-SOURCES.txt'), 'w', encoding='utf-8') as f:
        f.write('Source : TERMIUM Plus®, la banque de données terminologiques et linguistiques du gouvernement du Canada.\n'
                'Contient des informations visées par la Licence du gouvernement ouvert – Canada :\n'
                'https://ouvert.canada.ca/fr/licence-du-gouvernement-ouvert-canada\n'
                'Domaines repris : Appellations (noms d\'organismes, titres de postes, de documents, de programmes) et '
                'Administration.\n')


main()
