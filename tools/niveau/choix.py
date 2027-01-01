import json, re
from huggingface_hub import hf_hub_download
import pyarrow.parquet as pq
G={}
for l in ('eng_Latn','fra_Latn','spa_Latn','ita_Latn','deu_Latn','por_Latn'):
    t=pq.ParquetFile(hf_hub_download('facebook/2M-Belebele',f'data/lang={l}/{l}.parquet',repo_type='dataset'))
    for b in t.iter_batches(batch_size=8,columns=['link','question_number','audio_segments','flores']):
        for r in b.to_pylist():
            n=len(r['flores']['flores_sentences']); s=r['audio_segments'] or []; ok=len(s)==n and all(s)
            G.setdefault((r['link'],r['question_number']),{})[l]=ok
B={(x['link'],x['question_number']):x for x in map(json.loads,open(hf_hub_download('facebook/belebele','data/eng_Latn.jsonl',repo_type='dataset')))}
C=sorted((k for k,v in G.items() if len(v)==6 and all(v.values())),key=lambda k:len(B[k]['flores_passage'])); print('avec les six voix',len(C),'sur',len(G))
vus=set(); n=0
for k in C:
    x=B[k]; w=len(x['flores_passage'].split())
    if x['flores_passage'] in vus or not 45<=w<=85 or re.search(r'\bnot\b|NOT|n.t |except|least',x['question']): continue
    vus.add(x['flores_passage']); n+=1
    print(f"C\t{n}\t{k[0]}#{k[1]}\t{w}\t{x['flores_passage']}\t{x['question']}\t"+' / '.join(('*' if str(i)==str(x['correct_answer_num']) else '')+x[f'mc_answer{i}'] for i in range(1,5)))
