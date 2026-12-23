import sys,time,numpy as np,torch
sys.path.insert(0,'sem')
from pairs import P
from transformers import AutoTokenizer,AutoModel,AutoModelForSequenceClassification
gold=np.array([g for *_,g in P])
S={}
def best(name,s):
    s=np.array(s,float);S[name]=s;ts=sorted(set(s));acc=max((((s>=t).astype(int)==gold).mean(),t) for t in ts)
    pos=s[gold==1];neg=s[gold==0];auc=np.mean([(a>b)+.5*(a==b) for a in pos for b in neg]);print(f'{name:55s} acc {acc[0]:.3f} seuil {acc[1]:.3f} auc {auc:.3f}',flush=True)
def emb(m,pre='',cls=False):
    t=AutoTokenizer.from_pretrained(m);mo=AutoModel.from_pretrained(m).eval();out=[]
    for a,b,_ in P:
        v=[]
        for x in (a,b):
            i=t(pre+x,return_tensors='pt')
            with torch.no_grad(): h=mo(**i).last_hidden_state[0]
            h=h[0] if cls else h.mean(0);v.append(h/h.norm())
        out.append(float(v[0]@v[1]))
    best(m,out)
def nli(m):
    t=AutoTokenizer.from_pretrained(m);mo=AutoModelForSequenceClassification.from_pretrained(m).eval();e=[k for k,v in mo.config.id2label.items() if v.lower().startswith('entail')][0];c=[k for k,v in mo.config.id2label.items() if v.lower().startswith('contra')]
    A=[];B=[];C=[];T=time.time()
    for a,b,_ in P:
        r=[];k=[]
        for x,y in((a,b),(b,a)):
            with torch.no_grad(): p=mo(**t(x,y,return_tensors='pt')).logits[0].softmax(-1)
            r.append(float(p[e]));k.append(float(p[c[0]]) if c else 0)
        A.append(min(r));B.append(sum(r)/2);C.append(1-max(k))
    n=sum(p.numel() for p in mo.parameters())/1e6
    best(m+' min',A);best(m+' moy',B);best(m+' 1-contra',C);print('   ',round(n),'M',round((time.time()-T)/len(P)/2*1000),'ms')
def safe(f,*a,**k):
    try:f(*a,**k)
    except Exception as x:print('ERREUR',a,repr(x)[:200],flush=True)
for m in ['sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2','sentence-transformers/paraphrase-multilingual-mpnet-base-v2']:safe(emb,m)
safe(emb,'intfloat/multilingual-e5-small',pre='query: ');safe(emb,'sentence-transformers/LaBSE',cls=True);safe(emb,'BAAI/bge-m3',cls=True)
for m in ['MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli','MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7','MoritzLaurer/multilingual-MiniLMv2-L12-mnli-xnli','MoritzLaurer/ernie-m-base-mnli-xnli','MoritzLaurer/bge-m3-zeroshot-v2.0','joeddav/xlm-roberta-large-xnli']:safe(nli,m)
ks=list(S)
for a in ks:
    for b in ks:
        if a<b and ('nli' in a)!=('nli' in b):
            best(a.split('/')[1][:25]+' + '+b.split('/')[1][:30],[x+y for x,y in zip((S[a]-S[a].mean())/S[a].std(),(S[b]-S[b].mean())/S[b].std())])
print()
top=[k for k in ks if 'mDeBERTa' in k and 'min' in k]+[k for k in ks if 'LaBSE' in k or 'L12-v2' in k or 'MiniLMv2-L6' in k and 'min' in k]
for i,(a,b,g) in enumerate(P): print(g,*[f'{S[k][i]:.2f}' for k in top],a,'|',b)
print(top)
