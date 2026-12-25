"""길이별 기준 분포를 검증용 논문으로 다시 만든다"""
import sys; from ordstat import *
import numpy as np
lang,out=sys.argv[1:3]
path=f'{S}/../models/flow_{lang}.npz'; z=np.load(path,allow_pickle=False); D={k:z[k] for k in z.files if not k.startswith('ref|') or k.split('|')[2] in('share','present','n_med')}
f.Flow.order_ref=lambda *a:None
M=f.Flow(lang); va=pickle.load(open('data/en_split.pkl' if lang=='en' else 'data/ko_docs.pkl','rb'))[1]; r=np.random.default_rng(0); g=np.linspace(0,1,201)
def binned(X,low,need):
    """길이(n)가 같은 것끼리 묶되 need개가 안 되면 다음 길이와 합친다"""
    X=sorted(X); st=[low]; cur=[]; Q=[]; i=0
    ns=sorted({n for n,_ in X})
    for n in ns:
        cur+=[v for k,v in X if k==n]; rest=sum(k>n for k,_ in X)
        if len(cur)>=need and rest>=need: Q.append(np.quantile(cur,g)); cur=[]; st.append(n+1)
    Q.append(np.quantile(cur,g)); return np.array(st),np.stack(Q)
for kind in M.ref:
    U=[ps for d in va for k,ps in d['secs'] if k==kind and len(ps)<=20 and max(map(len,ps))<=25]; U=[U[i] for i in r.permutation(len(U))[:800]]; c=f.SECTIONS.index(kind); A=[];B=[]
    for ps in U:
        Bs=[M.emission(p) for p in ps]; L=np.concatenate([M.par_loglik(b[None]) for b in Bs]); W=M.section_fb(L,c)[1]
        if len(ps)>=3: A.append((len(ps),f.log_posterior(M.par_order(L,c,ps,f.orders(len(ps))))))
        for p,b,w in zip(ps,Bs,W):
            if len(p)>=4 and len(B)<6000: B.append((len(p),f.log_posterior(M.sent_order(b,w,p,f.orders(len(p))))))
    if len(A)>=50: D[f'ref|{kind}|par_n'],D[f'ref|{kind}|par']=binned(A,3,80)
    D[f'ref|{kind}|sent_n'],D[f'ref|{kind}|sent']=binned(B,4,80)
    print(lang,kind,len(U),len(A),len(B),'문단 구간',D.get(f'ref|{kind}|par_n'),'문장 구간',D[f'ref|{kind}|sent_n'],flush=True)
np.savez_compressed(out,**D)
