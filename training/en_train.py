import os; PAPERFLOW=os.environ.get('PAPERFLOW','../../paperflow')   # paperflow 저장소 위치
from hh import *
import pickle,sys
import paperflow.features as F0
from paperflow.features import cohesion
if 'discussion' not in SECTION_TYPES: SECTION_TYPES.append('discussion')
TOP=F0._TOPICAL
def tok_en(s):
    t=[w for w in F0.tokenize(s) if len(w)>1 or w in 'ai?:']; o=set(t); a=[w for w in t if w not in '?:']
    if a:o.add('S1:'+a[0])
    if len(a)>1:o.add('S2:'+a[0]+' '+a[1])
    return o
def split(D):
    r=np.random.default_rng(0); ix=r.permutation(len(D)); n=len(D); a,b=int(.15*n),int(.3*n)
    return [D[i] for i in ix[b:]],[D[i] for i in ix[a:b]],[D[i] for i in ix[:a]]
if __name__=='__main__':
    D=pickle.load(open('data/en_docs.pkl','rb')); tr,va,te=split(D)
    rr=np.random.default_rng(1); ss=sections(tr,rr,8000); print('학습 논문',len(tr),'섹션',len(ss),'문장',sum(len(p) for s in ss for p in s.paragraphs),flush=True)
    old=M.HierHMM.load(PAPERFLOW+'/paperflow/cs_papers.npz'); e0=Enc(lambda s:set(F0.tokenize(s)))
    print('## 기존 모형(전산 논문)'); show(order_eval(old,va,e0,cohesion,[None,0,4]))
    e=Enc(tok_en); M.encode=e
    f1=lambda s:{w for w in tok_en(s) if w[:2] not in('S1','S2')}
    for nm,tk,size,z,k in eval(sys.argv[1]):
        tk={'plain':f1,'start':tok_en}[tk]; e=Enc(tk); M.encode=e; V=vocab(tr,tk,size,TOP)
        t=time.time(); m=M.HierHMM(V,z,k,seed=0).fit(ss,iters=40); print('##',nm,size,z,k,round(time.time()-t),'초',flush=True)
        show(order_eval(m,va,e,cohesion,[0,2,4])); m.save(f'data/en_{nm}.npz')
