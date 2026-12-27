"""Termes retirés des packs de lexique après relecture avec le professeur (27/12/2026) : autre produit, faux sens, contresens, terme abandonné
ou remplacé par la loi.  python tools/retraits.py <dossier des packs>  (les fichiers sans retrait sont effacés, les autres réécrits)"""
import gzip, glob, os, sys
# Langue -> terme -> le terme anglais dont il n'est pas la traduction
RETRAITS = {
    'el': {'χλωρικό νάτριο': 'sodium chlorite', 'διϊσοκυανικό άλας': 'diisocyanate', 'ξυλοσουλφονικόν οξύ': 'lignosulfonic acid', 'κινηματισμός ελέγχου ισχύος': 'speed control lever', 'αιωρούμενο βάρος': 'sprung mass', 'σταθερή προσθήκη': 'standard addition'},
    'nl': {'indicator van milieusparendheid': 'environmental performance indicator'},
    'pl': {'wewnętrzna konkurencja międzymarkowa': 'intra-brand competition'},
    'sv': {'sektorsgruppering': 'category', 'registerförare': 'processor'},
}
if __name__ == '__main__':
    for f in sorted(glob.glob(sys.argv[1] + '/pack-*.tsv.gz')):
        l = f[:-7].split('-')[-1]
        rows = gzip.open(f, 'rt', encoding='utf-8').read().splitlines()
        keep = [r for r in rows if RETRAITS.get(l, {}).get(r.split('\t')[0]) != r.split('\t')[2]]
        if len(keep) == len(rows): os.remove(f); continue
        with gzip.open(f, 'wt', encoding='utf-8', compresslevel=9) as h: h.write('\n'.join(keep) + '\n')
        print('PACK', os.path.basename(f), len(rows), len(keep), os.path.getsize(f), [r.split('\t')[0] for r in rows if r not in keep])
