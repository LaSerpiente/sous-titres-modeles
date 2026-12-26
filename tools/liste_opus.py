"""Quels modèles OPUS-MT (et voisins, licences ouvertes) existent entre les langues du logiciel."""
import re, json, collections
from huggingface_hub import HfApi
A = {'en':'en eng','fr':'fr fra','es':'es spa','it':'it ita','de':'de deu','pt':'pt por','nl':'nl nld','ru':'ru rus','sv':'sv swe','uk':'uk ukr','ca':'ca cat','el':'el ell','pl':'pl pol','ro':'ro ron','cs':'cs ces','ar':'ar ara','he':'he heb','fa':'fa fas pes','zh':'zh zho cmn','ja':'ja jpn jap','ko':'ko kor','th':'th tha','tr':'tr tur'}
C = {c: l for l, v in A.items() for c in v.split()}
api = HfApi(); ms = [m.id.split('/')[1] for m in api.list_models(author='Helsinki-NLP', limit=5000) if 'opus' in m.id]
print('TOTAL', len(ms)); pairs = collections.defaultdict(list); grp = []
for m in ms:
    x = re.match(r'opus-mt-(?:tc-(?:base|big)-|tc-bible-big-)?([\w_]+)-([\w_]+)$', m)
    if not x: continue
    a, b = x[1].lower(), x[2].lower()
    if a in C and b in C: pairs[(C[a], C[b])].append(m)
    else: grp.append(m)
for l in A: print('DEPUIS', l, ' ; '.join(f'{b}:{",".join(v)}' for (a, b), v in sorted(pairs.items()) if a == l))
print('GROUPES', ' '.join(sorted(m for m in grp if 'tc-' in m or re.search(r'-(mul|ROMANCE|SLA|sla|zle|zls|zlw|gmq|gmw|itc|sem|tai|iir|ira|trk|jpx|kor)\b', m))))
for a in ('gsarti/opus-mt-tc-big-en-pt', 'Mitsua/elan-mt-bt-en-ja', 'Mitsua/elan-mt-bt-ja-en', 'staka/fugumt-en-ja', 'staka/fugumt-ja-en'):
    try: i = api.model_info(a); print('AUTRE', a, i.card_data.get('license'), [s.rfilename for s in i.siblings][:14])
    except Exception as e: print('AUTRE', a, 'absent', str(e)[:80])
