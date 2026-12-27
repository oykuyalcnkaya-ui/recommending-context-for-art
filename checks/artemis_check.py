import sys,os
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','')
sys.path[:0]=[P+x for x in('final','ablation','feedback','artemis_eval','clickstream')]
import pandas as pd,numpy as np,ablation_study as ab
from final_model_v2 import FINAL_V2,final_prior_v2,recommend
df=ab.load_cards(P+'demo/backend/data/phase1_phase2_clean_1200artworks.csv')
pr=final_prior_v2(df,FINAL_V2);ix=ab.Index(df)
def nd(g,k=5):
    d=1/np.log2(np.arange(2,k+2));i=np.sort(g_all)[::-1][:k];t=g[:k]
    return (t*d[:len(t)]).sum()/(i*d[:len(i)]).sum()
rng=np.random.default_rng(0)
for name,f in(('current labels','results'),):
    l=pd.read_csv(P+f'artemis_eval/{f}/artemis_labels.csv')
    m={(a,c):n for a,c,n in zip(l.artwork_qid,l.context_qid,l.n_mention) if n>0}
    A=[];R=[]
    for q,ix_rows in df.groupby('artwork_qid').indices.items():
        if len(ix_rows)<3: continue
        G=np.array([np.log2(1+m.get((q,c),0)) for c in df.context_qid.values[ix_rows]])
        if G.max()<=0: continue
        g_all=G;pos=dict(zip(ix_rows,G))
        A.append(nd(np.array([pos[int(i)] for i in recommend(ix,q,pr)])))
        R.append(np.mean([nd(rng.permutation(G)) for _ in range(300)]))
    print(name,len(A),'v2',round(np.mean(A),3),'random',round(np.mean(R),3))
