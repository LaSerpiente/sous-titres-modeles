import json
from huggingface_hub import HfApi, hf_hub_download
import pyarrow.parquet as pq
api=HfApi()
for d in api.list_datasets(author='UniversalCEFR'):
    try:
        f=[x for x in api.list_repo_files(d.id,repo_type='dataset') if x.endswith(('.json','.parquet','.jsonl'))]
        import collections
        p=hf_hub_download(d.id,f[0],repo_type='dataset'); 
        r=pq.read_table(p).to_pylist() if p.endswith('parquet') else (json.load(open(p)) if p.endswith('.json') else [json.loads(l) for l in open(p)])
        print('UC',d.id,len(r),r[0].get('license'),r[0].get('category'),r[0].get('format'),r[0].get('lang'),dict(collections.Counter(x.get('cefr_level') for x in r).most_common(9)),flush=True)
    except Exception as e: print('UC',d.id,'ERR',str(e)[:120])
f=api.list_repo_files('facebook/belebele',repo_type='dataset'); print('BB',len(f),[x for x in f if 'eng' in x or 'README' in x])
f=api.list_repo_files('facebook/2M-Belebele',repo_type='dataset'); print('2M',len(f),[x for x in f if any(k in x for k in('eng_','fra_','spa_','ita_','deu_','por_'))], sorted({x.split('=')[1].split('/')[0] for x in f if 'lang=' in x}))
g=[x for x in f if 'eng_' in x][0]; p=hf_hub_download('facebook/2M-Belebele',g,repo_type='dataset'); t=pq.ParquetFile(p); print(t.schema_arrow, t.metadata.num_rows)
def cut(x):
    if isinstance(x,bytes): return f'<{len(x)}>'
    if isinstance(x,dict): return {k:cut(v) for k,v in x.items()}
    if isinstance(x,list): return [cut(v) for v in x[:2]]+[len(x)]
    return str(x)[:300]
print(cut(next(t.iter_batches(batch_size=1)).to_pylist()[0]))
p=[x for x in api.list_repo_files('facebook/belebele',repo_type='dataset') if 'eng_Latn' in x][0]; p=hf_hub_download('facebook/belebele',p,repo_type='dataset'); r=[json.loads(l) for l in open(p)]; print(len(r),r[0])
for d in ('hexgrad/Kokoro-82M','rhasspy/piper-voices'):
    i=api.model_info(d); print(d,i.card_data.get('license')); fs=api.list_repo_files(d); print([x for x in fs if 'voices/' in x and x.endswith('.pt')] or [x for x in fs if x.endswith('MODEL_CARD') and x[:2] in('de','fr','it','es','pt','en')])
