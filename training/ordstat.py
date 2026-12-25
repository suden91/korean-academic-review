import sys,pickle,itertools,numpy as np,time
import os; S='../plugins/bilingual-paper-writing/skills/bilingual-paper-writing/scripts'; sys.path[:0]=[S,os.environ.get('PAPERFLOW','../../paperflow')]
import flow_check as f
def orders(n,m,r):
    if n<=6: return np.array(list(itertools.permutations(range(n))))[1:]
    return np.stack(f.permutations(n,m,r))
def sec_ll(M,L,c,O):
    m=L.max(1); E=np.exp(L-m[:,None])[O]; v=M.pi[c]*E[:,0]; ll=np.full(len(O),m.sum())
    for t in range(O.shape[1]):
        if t: v=(v@M.T[c])*E[:,t]
        s=v.sum(1); ll+=np.log(s); v=v/s[:,None]
    return ll+np.log(v@M.pend[c])
def stats(o,q,n):
    mx=max(o,q.max()); lse=mx+np.log((np.exp(o-mx)+np.exp(q-mx).mean()*len(q))/(len(q)+1))
    return dict(mean=(o-q.mean())/n, z=(o-q.mean())/(q.std()+1e-9), rank=(q<o).mean()+1e-6*(o-q.mean())/n, post=(o-lse), postn=(o-lse)/n, gap=(o-np.quantile(q,.9))/n)
def par(M,kind,P,m,r,lam=4.):
    L=np.concatenate([M.par_loglik(M.emission(p)[None]) for p in P]); V=f.cohesion([' '.join(p) for p in P],M.lang); c=f.SECTIONS.index(kind)
    O=np.r_[[np.arange(len(P))],orders(len(P),m,r)]; s=sec_ll(M,L,c,O)+lam*V[O[:,:-1],O[:,1:]].sum(1); return s[0],s[1:],L
def sent(M,p,w,m,r,lam=4.):
    B=M.emission(p); O=np.r_[[np.arange(len(p))],orders(len(p),m,r)]; x=M.par_loglik(B[O])+np.log(w+1e-12); a=x.max(1,keepdims=True); V=f.cohesion(p,M.lang)
    s=a[:,0]+np.log(np.exp(x-a).sum(1))+lam*V[O[:,:-1],O[:,1:]].sum(1); return s[0],s[1:]
def docs(lang,i): 
    d=pickle.load(open('data/en_split.pkl' if lang=='en' else 'data/ko_docs.pkl','rb'))[i]; return [x for x in d if not x['id'].startswith('PR:')]
if __name__=='__main__':
    for lang in('en','ko'):
        M=f.Flow(lang); va=docs(lang,1)
        for kind in ('intro','conclusion')+(('discussion',) if lang=='en' else ()):
            r=np.random.default_rng(4); U=[ps for d in va for k,ps in d['secs'] if k==kind and len(ps)<=20 and max(map(len,ps))<=25]; U=[U[i] for i in r.permutation(len(U))[:700]]
            for m in (60,400):
                A={k:([],[]) for k in stats(1.,np.array([0.,1]),2)}; B={k:([],[]) for k in A}; t=time.time()
                for ps in U:
                    if len(ps)>=3:
                        q=[ps[i] for i in f.permutations(len(ps),1,r)[0]] if len(ps)>5 else [ps[i] for i in f.permutations(len(ps),1,r)[0]]
                        for j,X in enumerate((ps,q)):
                            o,y,L=par(M,kind,X,m,r)
                            for k,v in stats(o,y,len(X)).items(): A[k][j].append(v)
                    if m==400: 
                        L=np.concatenate([M.par_loglik(M.emission(p)[None]) for p in ps]); W=M.section_fb(L,f.SECTIONS.index(kind))[1]
                        for p,w in list(zip(ps,W))[:4]:
                            if len(p)>=4:
                                h=[p[i] for i in f.permutations(len(p),1,r)[0]]
                                for j,X in enumerate((p,h)):
                                    o,y=sent(M,X,w,200,r)
                                    for k,v in stats(o,y,len(X)).items(): B[k][j].append(v)
                def rep(D,nm):
                    if len(D['z'][0])<40: return
                    print(lang,kind,nm,'순열',m,'n',len(D['z'][0]),' '.join(f"{k} {np.mean(np.array(b)<=np.quantile(a,.05)):.2f}" for k,(a,b) in D.items()),round(time.time()-t),'초',flush=True)
                rep(A,'문단'); m==400 and rep(B,'문장')
