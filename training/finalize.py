import sys,pickle
from hh import *
import paperflow.score as SC, paperflow.diagnose as DG
from paperflow.diagnose import Diagnoser
def ends(m,docs,enc,coh,cap=500):
    """첫 문단과 끝 문단을 고정하고 가운데만 섞었을 때"""
    r=np.random.default_rng(3); M.encode=enc; ss=[s for s in sections(docs) if s.kind=='intro' and len(s.paragraphs)>=5]; ss=[ss[i] for i in r.permutation(len(ss))[:cap]]; v=[]
    for s in ss:
        X,off,_,_=m.pack([s]); L=m.paragraph_logliks(m.emission(X),off); n=len(L); V=coh([' '.join(p) for p in s.paragraphs])
        g=lambda o:m._paragraph_fb(L[o],1)[0]+4*V[o[:-1],o[1:]].sum(); a=g(np.arange(n)); q=[]
        for _ in range(40):
            o=np.r_[0,1+r.permutation(n-2),n-1]
            if (o!=np.arange(n)).any(): q.append(g(o))
        v.append((a>np.array(q)+1e-9).mean())
    return len(v),round(float(np.mean(v)),3)
def rates(d,docs,cap=400):
    r=np.random.default_rng(7); by=defaultdict(list)
    for s in sections(docs):
        if s.kind!='body': by[s.kind].append(s)
    for k,ss in by.items():
        ss=[ss[i] for i in r.permutation(len(ss))[:cap]]; o=Counter();n=Counter()
        for s in ss:
            f=d(s).findings; n['섹션']+=1; o['하나 이상']+=bool(f); 
            for t in('missing','overuse'): o[t]+=any(x.kind==t for x in f)
            if len(s.paragraphs)>=3:
                n['문단']+=1; o['문단순서 원래']+=any(x.level=='section' and x.kind=='order' for x in f)
                p=r.permutation(len(s.paragraphs)); 
                while (p==np.arange(len(p))).all(): p=r.permutation(len(p))
                o['문단순서 섞음']+=any(x.level=='section' and x.kind=='order' for x in d(Section(s.doc,k,[s.paragraphs[i] for i in p])).findings)
            js=[j for j,p in enumerate(s.paragraphs) if len(p)>=4]
            if js:
                n['문장']+=len(js); o['문장순서 원래']+=sum(x.level=='paragraph' for x in f)
                q=[list(p) for p in s.paragraphs]
                for j in js: q[j]=[q[j][i] for i in r.permutation(len(q[j]))]
                o['문장순서 섞음']+=sum(x.level=='paragraph' for x in d(Section(s.doc,k,q)).findings)
        g=lambda a,b:f"{o[a]/max(1,n[b]):.0%}"
        print(f"  {k} 섹션 {n['섹션']}: 하나이상 {g('하나 이상','섹션')} 없음 {g('missing','섹션')} 지나침 {g('overuse','섹션')} | 문단순서(n={n['문단']}) 원래 {g('문단순서 원래','문단')} 섞음 {g('문단순서 섞음','문단')} | 문장순서(n={n['문장']}) 원래 {g('문장순서 원래','문장')} 섞음 {g('문장순서 섞음','문장')}",flush=True)
NAMES={'ko':{'lang':'ko','noise':[],'vague':[0,3,10,11],'sentence':{0:'확인한 사실',1:'수치 결과',2:'그림·표 안내',3:'사실 서술',4:'시사점·향후 과제',5:'배경·동향',6:'실험·분석 절차',7:'목적·제안',8:'문제·필요성',9:'결과 해석',10:'영향 관계',11:'기존 방법·선행연구'}}}
if __name__=='__main__':
    lang,path=sys.argv[1:3]
    if lang=='ko':
        tr,va,te=pickle.load(open('data/ko_docs.pkl','rb')); e=Enc(tok_ko); coh=coh_ko; nm=NAMES['ko']
    else:
        import en_train; from paperflow.features import cohesion as coh
        tr,va,te=pickle.load(open('data/en_split.pkl','rb')); e=Enc(en_train.tok_en); nm=json.load(open('en_names.json'))
    M.encode=e; SC.cohesion=coh; m=M.HierHMM.load(path)
    nm['sentence']={str(k):([v,v] if isinstance(v,str) else v) for k,v in nm['sentence'].items()}
    print('시험용 논문',len(te)); 
    G=[('',lambda d:True)] if lang=='ko' else [('저널',lambda d:not d['id'].startswith('PR:')),('전산(기존 자료)',lambda d:d['id'].startswith('PR:'))]
    for g,f in G: print('#',g); show(order_eval(m,[d for d in te if f(d)],e,coh,[None,0,4],cap=500,kinds=('intro','related','conclusion')+(('discussion',) if lang=='en' else ())))
    print('가운데 문단만 섞은 서론',ends(m,te,e,coh))
    d=Diagnoser(m,nm).fit_reference(sections(va),per_kind=800); d.save(f'data/flow_{lang}.npz'); rates(d,te if lang=='ko' else [x for x in te if not x['id'].startswith('PR:')])
