"""Ce que les Wiktionnaires (kaikki.org, CC BY-SA 4.0) offrent pour chaque langue : mots avec définitions, prononciation,
synonymes, antonymes, formes fléchies ; et mots traduits depuis l'anglais et le français. Sert à choisir les packs de langues.

Usage : python mesure_langues.py <sortie.json> <édition>=<fichier.jsonl.gz ou -> …"""
import collections, gzip, json, sys
import orjson

out = {}
for arg in sys.argv[2:]:
    ed, path = arg.split('=', 1)
    c = collections.defaultdict(collections.Counter)
    names = {}
    words = collections.defaultdict(set)
    f = sys.stdin.buffer if path == '-' else gzip.open(path, 'rb')
    for line in f:
        try:
            e = orjson.loads(line)
        except ValueError:
            continue
        l, w = e.get('lang_code'), e.get('word')
        if not l or not w:
            continue
        names.setdefault(l, e.get('lang'))
        if l == ed:
            for t in e.get('translations') or []:
                k = t.get('lang_code') or t.get('code')
                if k and t.get('word'):
                    c[k]['trad'] += 1
        ss = [s for s in e.get('senses') or [] if s.get('glosses')]
        real = [s for s in ss if not s.get('form_of') and 'form-of' not in (s.get('tags') or [])]
        if not real or e.get('pos') == 'name':
            c[l]['formes'] += bool(ss) and not real
            continue
        if w in words[l]:
            continue
        words[l].add(w)
        c[l]['mots'] += 1
        c[l]['son'] += any(s.get('ipa') for s in e.get('sounds') or [])
        c[l]['syn'] += bool(e.get('synonyms') or any(s.get('synonyms') for s in ss))
        c[l]['ant'] += bool(e.get('antonyms') or any(s.get('antonyms') for s in ss))
    rows = sorted(c.items(), key=lambda x: -(x[1]['mots']))
    out[ed] = {l: {'nom': names.get(l), **v} for l, v in rows if v['mots'] >= 300 or v['trad'] >= 1000}
    print('EDITION', ed, 'langues :', len(c), flush=True)
    for l, v in rows[:120]:
        print('LANGUE', ed, l, names.get(l), v['mots'], v['son'], v['syn'], v['ant'], v['formes'], v['trad'], sep='|')
json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
