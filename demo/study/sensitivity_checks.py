# python sensitivity_checks.py participants.csv events.csv per_participant.csv [nickname,nickname,...]
# The optional last argument lists nicknames to leave out in the 'no six' check (one shared computer).
import pandas as pd,numpy as np,sys
P=pd.read_csv(sys.argv[1]);E=pd.read_csv(sys.argv[2]);pp=pd.read_csv(sys.argv[3])
rng=np.random.default_rng(42)
def cmp(d,c):
    a,b=[d[d.grp==g][c].dropna().to_numpy() for g in('on','off')]
    bs=rng.choice(a,(20000,len(a))).mean(1)-rng.choice(b,(20000,len(b))).mean(1)
    z=np.r_[a,b];o=abs(a.mean()-b.mean());pm=np.array([(lambda q:abs(q[:len(a)].mean()-q[len(a):].mean()))(rng.permutation(z)) for _ in range(20000)])
    return f"{len(a)}/{len(b)} {a.mean():.3f} {b.mean():.3f} d={a.mean()-b.mean():+.3f} [{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}] p={(pm>=o-1e-12).mean():.2f}"
F=E[E.kind=='feedback'];h=F.assign(l=F.art_index>=6).groupby(['pid','l']).size().unstack(fill_value=0)
I=pp[pp.included].set_index('pid');I['e']=h[False];I['l']=h[True]
six=sys.argv[4].split(',') if len(sys.argv)>4 else []
sets={'main':I,'no six':I[~I.nickname.isin(six)],'no fast<=1504':I[I.ms_median>1504],'min5 each half (for did)':I[(I.e>=5)&(I.l>=5)],'finished':I[I.finished_at.notna()],'full50ish skips0 finished':I[I.finished_at.notna()&(I.skips==0)]}
for k,d in sets.items():
    print(k,len(d));[print('  ',c,cmp(d,c)) for c in('pos','change_pos','change_mis','usefulness')]
fast=I[I.ms_median<=1504];print(fast[['nickname','grp','ms_median','pos']])
print('usable did',I[I.change_pos.notna()][['nickname','grp','swipes','e','l','change_pos','finished_at']].to_string())
print(I.pos.describe(),(I.pos>.5).groupby(I.grp).sum(),I.groupby('grp').pos.agg(['median','min','max']))
print('u0',I.groupby('grp').u0.mean(),P.groupby('grp').size(), P[P.finished_at.notna()].groupby('grp').size())
print('usefulness',P.groupby('grp').usefulness.value_counts())
dur=(P.finished_at-P.created_at)/60;print('dur min',dur.describe(),dur.groupby(P.grp).median())
print('mobile',P.user_agent.str.contains('Mobile').groupby(P.grp).sum())
print(E.kind.value_counts());print(F.groupby('grp').event.value_counts())
R=E[(E.kind=='ranked')&E.pid.isin(I.index)].copy();R['late']=R.art_index>=6
print(R.groupby(['grp','late'])[['taste','motif','repeat_pen','lam','u_eff','layer']].agg(['mean']).round(3))
S=E[(E.kind=='feedback')&E.pid.isin(I.index)].copy();S['late']=S.art_index>=6
print(S.groupby(['grp','late']).layer.value_counts(normalize=True).unstack().round(3))
print(F.duplicated(['pid','art_index','row_id']).sum(), F[F.pid.isin(I.index)].shape)
