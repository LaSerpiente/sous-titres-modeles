import sys,time,json,gzip,os,shutil,numpy as np
sys.path.insert(0,'sem')
from pairs import P
from huggingface_hub import hf_hub_download,list_repo_files
import onnxruntime as ort
from tokenizers import Tokenizer
R='Xenova/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7'
fs=list_repo_files(R);print(fs)
cfg=json.load(open(hf_hub_download(R,'config.json')));print(cfg.get('id2label'))
tj=hf_hub_download(R,'tokenizer.json');tok=Tokenizer.from_file(tj);pass
J=json.load(open(tj));print({k:J[k] for k in ('normalizer','pre_tokenizer','post_processor')}.__repr__()[:1500]);print(J['model']['type'],len(J['model']['vocab']),J['model'].get('unk_id'),J['model']['vocab'][:6],[a for a in J['added_tokens']])
E=[int(k) for k,v in cfg['id2label'].items() if v.lower().startswith('entail')][0]
L=[ # Listen Up! : (répliques, éléments choisis, réponse, juste ?)
("The trains run on solar power",["solar power"],"They use solar power",1),
("The trains run on solar power",["solar power"],"Ils utilisent l'énergie du soleil",1),
("The trains run on solar power",["solar power"],"Les trains fonctionnent à l'énergie solaire",1),
("The trains run on solar power",["solar power"],"Les trains roulent au charbon",0),
("The trains run on solar power",["solar power"],"They use coal",0),
("The trains run on solar power",["solar power"],"There are trains",0),
("In the evening Maya cooks soup and washes the old boat",["cooks soup","washes the old boat"],"Maya makes soup and cleans her boat",1),
("In the evening Maya cooks soup and washes the old boat",["cooks soup","washes the old boat"],"Elle prépare de la soupe et elle lave le bateau",1),
("In the evening Maya cooks soup and washes the old boat",["cooks soup","washes the old boat"],"Elle mange au restaurant",0),
("In the evening Maya cooks soup and washes the old boat",["cooks soup","washes the old boat"],"Elle vend son bateau",0),
("The market opens at six and the fishermen arrive first",["at six","the fishermen"],"The market opens at 6 o'clock and the fishermen come first",1),
("The market opens at six and the fishermen arrive first",["at six","the fishermen"],"Le marché ouvre à six heures, les pêcheurs arrivent en premier",1),
("The market opens at six and the fishermen arrive first",["at six","the fishermen"],"Le marché ouvre à neuf heures",0),
("He lost his wallet near the station",["wallet","near the station"],"Il a perdu son portefeuille à côté de la gare",1),
("He lost his wallet near the station",["wallet","near the station"],"Il a trouvé un portefeuille",0),
]
M=[ # autres langues et tournures
("The night is falling on the silent town","La notte scende sulla città silenziosa",1),("The night is falling on the silent town","Il sole sorge sulla città",0),
("Paint the door in blue","Streich die Tür blau",1),("Paint the door in blue","Streich die Tür rot",0),
("Der Mechaniker wechselt das Öl","Le mécanicien change l'huile",1),("Der Mechaniker wechselt das Öl","Le mécanicien boit de l'huile",0),
("Perdí el tren esta mañana","J'ai raté le train ce matin",1),("Perdí el tren esta mañana","J'ai pris le train ce matin",0),
("O barco é velho mas bonito","The boat is old but beautiful",1),("O barco é velho mas bonito","The boat is new and ugly",0),
("I'm fed up with this rain","J'en ai marre de cette pluie",1),("I'm fed up with this rain","J'adore cette pluie",0),
("Hold on tight","Accroche-toi bien",1),("Hold on tight","Lâche tout",0),
("You'd better hurry up","Tu ferais mieux de te dépêcher",1),("You'd better hurry up","Prends ton temps",0),
("I wish I had a boat","J'aimerais avoir un bateau",1),("I wish I had a boat","J'ai un bateau",0),
("Come on!","Allez !",1),("Yes","Oui",1),("Yes","Non",0),("Good night","Bonne nuit",1),("Good night","Bonjour",0),
("The clutch is worn out and must be replaced","L'embrayage est usé et doit être remplacé",1),("The clutch is worn out and must be replaced","L'embrayage est neuf",0),
]
import onnx
from onnx import numpy_helper as nh,helper as oh,TensorProto as TP
from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer
def build(bits,block,out):
    m=onnx.load(hf_hub_download(R,'onnx/model.onnx'))
    # Matrice des mots : un octet par valeur, une échelle par mot
    g=m.graph;ini={i.name:i for i in g.initializer};big=max(ini.values(),key=lambda i:np.prod(i.dims));W=nh.to_array(big)
    uses=[n for n in g.node if big.name in n.input];print(big.name,W.shape,[(n.op_type,list(n.input)) for n in uses]);assert len(uses)==1 and uses[0].op_type=='Gather'
    sc=(np.abs(W).max(1,keepdims=True)/127).astype(np.float32);sc[sc==0]=1;q=np.clip(np.round(W/sc),-127,127).astype(np.int8)
    n=uses[0];i=list(g.node).index(n);y=n.output[0];g.initializer.remove(big);g.node.remove(n)
    g.initializer.extend([nh.from_array(q,'emb_q'),nh.from_array(sc,'emb_s')])
    for k,x in enumerate([oh.make_node('Gather',['emb_q',n.input[1]],['e1'],axis=0),oh.make_node('Cast',['e1'],['e2'],to=TP.FLOAT),oh.make_node('Gather',['emb_s',n.input[1]],['e3'],axis=0),oh.make_node('Mul',['e2','e3'],[y])]):g.node.insert(i+k,x)
    z=MatMulNBitsQuantizer(m,bits=bits,block_size=block,is_symmetric=True,accuracy_level=4);z.process();z.model.save_model_to_file(out,False);return out
res={}
for f in ['nb8','nb4']:
    p=build(int(f[2]),32,f+'.onnx');sz=os.path.getsize(p)/1e6
    o=ort.SessionOptions();o.intra_op_num_threads=4
    try:s=ort.InferenceSession(p,o)
    except Exception as x:print('ERREUR',f,repr(x)[:150]);continue
    names=[i.name for i in s.get_inputs()]
    def ent(a,b):
        ids=tok.encode(a,b).ids;d={'input_ids':np.array([ids],np.int64),'attention_mask':np.ones((1,len(ids)),np.int64)}
        if 'token_type_ids' in names:d['token_type_ids']=np.zeros((1,len(ids)),np.int64)
        x=s.run(None,{k:v for k,v in d.items() if k in names})[0][0].astype(float);x=np.exp(x-x.max());return x[E]/x.sum()
    t=time.time();sc=[(ent(a,b),ent(b,a),g) for a,b,g in P+M];dt=(time.time()-t)/len(P+M)/2*1000
    for nm,fn in (('min',min),('moy',lambda x,y:(x+y)/2)):
        v=np.array([fn(a,b) for a,b,_ in sc]);g=np.array([z for *_,z in sc]);print(f,round(sz),'Mo',round(dt),'ms',nm,{th:round(float(((v>=th)==g).mean()),3) for th in (.3,.4,.5,.6,.7)},names,[o.name for o in s.get_outputs()],flush=True)
    for (a,b,g),(x,y,_) in zip(P+M,sc):
        if (min(x,y)>=.5)!=g or abs(min(x,y)-.5)<.15: print('   ',g,round(x,2),round(y,2),a,'|',b)
    for l,el,ans,g in L:print('  L',g,round(ent(l,ans),2),round(ent(ans,l),2),[round(ent(ans,e),2) for e in el],l,'|',ans)
if len(sys.argv)>1:
    d='out';os.makedirs(d,exist_ok=True);shutil.copy(sys.argv[1],d+'/nli.onnx')
    v=J['model']['vocab'];open(d+'/nli.vocab','w',encoding='utf-8',newline='\n').write('\n'.join(p.replace('\n','\\n')+'\t'+repr(s) for p,s in v)+'\n')
    T=[x for a,b,_ in P+M for x in (a,b)]+["  L’été : 12 h 30 — ça va ?  ","№ ½ … ﬁn","ÇA ALORS !!!"];T=list(dict.fromkeys(T))
    json.dump([[t,tok.encode(t,add_special_tokens=False).ids] for t in T],open(d+'/tokens.json','w'),ensure_ascii=False)
    print({f:os.path.getsize(d+'/'+f) for f in os.listdir(d)})
