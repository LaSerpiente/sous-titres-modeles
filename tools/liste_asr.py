"""Les modèles de reconnaissance vocale d'une langue sur Hugging Face : licence, accès, taille."""
import sys
from huggingface_hub import HfApi
api = HfApi(); seen = set()
def show(m):
    if m.id in seen: return
    seen.add(m.id)
    try: i = api.model_info(m.id, files_metadata=True)
    except Exception as e: print('ILLISIBLE', m.id, str(e)[:80]); return
    lic = [t[8:] for t in i.tags if t.startswith('license:')]; f = sorted(((s.size or 0), s.rfilename) for s in i.siblings)[-3:]
    print('MODELE', m.id, lic, 'gated' if i.gated else 'libre', i.downloads, [(n, round(s / 1e6)) for s, n in f], flush=True)
for q in sys.argv[1:]:
    for m in api.list_models(search=q, limit=25, sort='downloads'): show(m)
