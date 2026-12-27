# Share of top-3 places held by oil paint / canvas (slide 5): R_base = 28.9%, final model v2 (n=0, new user) = 0.3% (10 of 3,335).
import os,sys;os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'));sys.path[:0]=['final','ablation','feedback']
import pandas as pd,numpy as np,ablation_study as ab
from final_model_v2 import FINAL_V2,final_prior_v2
df=ab.load_cards('demo/backend/data/phase1_phase2_clean_1200artworks.csv')
df['prior']=final_prior_v2(df,FINAL_V2)
old=df.sort_values('R_base',ascending=False,kind='stable').groupby('artwork_qid').head(3)
print('Rbase top3 types',old.relation_type.value_counts(normalize=True).round(3).to_dict())
print('oil/canvas share',old.context_label.str.lower().isin(['oil paint','canvas']).mean(),'generic',old.generic_hub.astype(str).eq('True').mean(),len(old))
print(old.context_label.value_counts().head(5))
print('share artworks with oil or canvas in top3',old[old.context_label.str.lower().isin(['oil paint','canvas'])].artwork_qid.nunique()/df.artwork_qid.nunique())
print(df.context_label.value_counts().head(8))
import sys;sys.path[:0]=['final','ablation','feedback']
import ablation_study as ab, inspect
from final_model_v2 import *
df=ab.load_cards('demo/backend/data/phase1_phase2_clean_1200artworks.csv')
pr=final_prior_v2(df,FINAL_V2)
C=[n for n in dir(ab) if 'ndex' in n];print(C)
ix=getattr(ab,C[0])(df)
for q in ['Q18758802','Q167605','Q45585']: 
  r=recommend(ix,q,pr); print(q,[df.context_label[int(i)] for i in r])
import collections,numpy as np
top=collections.Counter();n=0
for q in df.artwork_qid.unique():
  for i in list(recommend(ix,q,pr))[:3]: top[df.context_label[int(i)].lower() in('oil paint','canvas')]+=1
print(top)
