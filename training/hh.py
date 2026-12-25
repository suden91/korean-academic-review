"""학습과 평가 공통 부분"""
import os; PAPERFLOW=os.environ.get('PAPERFLOW','../../paperflow')   # paperflow 저장소 위치
import json,re,sys,itertools,time
from collections import Counter,defaultdict
import numpy as np
from scipy.special import logsumexp
sys.path[:0]=[PAPERFLOW,'../plugins/korean-academic-review/skills/korean-academic-review/scripts']
import paperflow.model as M
from paperflow.corpus import Section,SECTION_TYPES
from paperflow.score import permutations
import text_check as tc
CONN=re.compile(r'^(또한|더불어|나아가|아울러|그러나|하지만|따라서|그러므로|이에|이는|이를|이로|이러한|이런|이와|이때|이처럼|그 결과|그런데|반면|한편|즉|다만|특히|예를 들|첫째|둘째|셋째|넷째|마지막으로|다음으로|그리고|여기서|이후|결과적으로|최근|현재|일반적으로|먼저|우선)')
def tok_ko(s):
    o=set(); t=re.sub(r'\([^()]*(?:19|20)\d\d[a-z]?[^()]*\)|\[\d[\d,\s\-–~]*\]|등\s*\((?:19|20)\d\d[a-z]?\)|[A-Z][A-Za-z]+\s*(?:et al\.?|등|and [A-Z][a-z]+)\s*\(?(?:19|20)\d\d[a-z]?\)?',' CITE ',s)
    if 'CITE' in t:o.add('_cite_')
    if re.search(r'(?:Fig|Figure|Table|그림|표|사진|Photo)\s*\.?\s*\d',t):o.add('_figure_')
    if re.search(r'(?:식|Eq|수식)\s*\.?\s*\(?\d',t):o.add('_equation_')
    if re.search(r'\d+\s*(?:장|절)(?:에|의|은|는|에서)',t):o.add('_section_')
    if re.search(r'\d\s*%',t):o.add('_percent_')
    if re.search(r'\d',re.sub(r'(?:Fig|Figure|Table|그림|표|식|Eq)\s*\.?\s*\(?\d+',' ',t)):o.add('_num_')
    h=re.sub(r'[^가-힣]','',re.sub(r'\([^()]*\)','',s))
    o.add('E:'+(h[-3:-1] if h.endswith('다') else h[-2:]))
    s=re.sub(r'[가-힣]+[^가-힣]*$','',s)      # 끝 어절은 어미 단서로 이미 셌다
    m=CONN.match(s)
    if m:o.add('C:'+m.group(1))
    for w in re.findall('[가-힣]+',s):
        if len(w)<=5:o.add('F:'+w)
    o.update('W:'+w for w in tc.content_words(s) if re.match('[가-힣]',w) and 'F:'+w not in o)
    return o
def coh_ko(units):
    B=[Counter(tc.content_words(u)) for u in units]; return cos(B)
def cos(B):
    ix={w:i for i,w in enumerate(sorted({w for b in B for w in b}))}; V=np.zeros((len(B),max(1,len(ix))))
    for i,b in enumerate(B):
        for w,c in b.items(): V[i,ix[w]]=1+np.log(c)
    V/=np.maximum(np.linalg.norm(V,axis=1,keepdims=True),1e-12); return V@V.T
def vocab(docs,tok,size,ban=()):
    """분야마다 고르게 나오는 단서만: 분야별 문서 빈도의 최솟값이 큰 순서"""
    F=defaultdict(Counter);n=Counter()
    for d in docs:
        b=set()
        for _,ps in d['secs']:
            for p in ps:
                for s in p:b|=tok(s)
        F[d['field']].update(b);n[d['field']]+=1
    fs=[f for f in F if n[f]>=60]; al=set().union(*F.values())
    sc={w:min(F[f][w]/n[f] for f in fs) for w in al if w not in ban}
    return [w for w,_ in sorted(sc.items(),key=lambda x:(-x[1],x[0]))[:size]]
class Enc:
    def __init__(s,tok): s.tok=tok
    def __call__(s,sents,v):
        ix={w:i for i,w in enumerate(v)}; X=np.zeros((len(sents),len(v)),np.uint8)
        for i,x in enumerate(sents):
            for w in s.tok(x):
                j=ix.get(w)
                if j is not None:X[i,j]=1
        return X
def sections(docs,rng=None,nbody=None,maxp=20,maxs=25):
    S=[];B=[]
    for d in docs:
        for k,ps in d['secs']:
            ps=[p for p in ps if len(p)<=maxs]
            if ps and len(ps)<=maxp:(B if k=='body' else S).append(Section(d['id'],k,ps))
    if nbody is not None and len(B)>nbody: B=[B[i] for i in rng.permutation(len(B))[:nbody]]
    return S+B
def order_eval(m,docs,enc,coh,lams,kinds=('intro','related','conclusion'),cap=400,seed=1,null=False):
    """원래 순서를 무작위 순서보다 높게 본 비율. lams마다. 문서 단위 부트스트랩 구간"""
    M.encode=enc; r=np.random.default_rng(seed); out={}
    byk=defaultdict(list)
    for s in sections(docs): byk[s.kind].append(s)
    for k in kinds:
        ss=byk[k]; ss=[ss[i] for i in r.permutation(len(ss))[:cap]]; P=[];Q=[]
        for s in ss:
            X,off,_,_=m.pack([s]); lb=m.emission(X); L=m.paragraph_logliks(lb,off); c=SECTION_TYPES.index(k)
            if len(L)>=3:
                pm=permutations(len(L),40,r); V=coh([' '.join(p) for p in s.paragraphs]); lk=lambda o:V[o[:-1],o[1:]].sum()
                a=np.array([m._paragraph_fb(L,c)[0]]+[m._paragraph_fb(L[o],c)[0] for o in pm]); b=np.array([lk(np.arange(len(L)))]+[lk(o) for o in pm])
                P.append((s.doc,a,b))
            if any(len(p)>=4 for p in s.paragraphs):
                cnt={x:np.zeros(y) for x,y in dict(pi=(m.C,m.K),T=(m.C,m.K,m.K),pend=(m.C,m.K)).items()}; W=m._paragraph_fb(L,c,cnt)[1]
                for j,p in enumerate(s.paragraphs):
                    n=len(p)
                    if n<4: continue
                    O=[np.arange(n)]+permutations(n,40,r); B=lb[off[j]:off[j+1]]
                    a=logsumexp(m.paragraph_logliks(np.concatenate([B[o] for o in O]),np.arange(len(O)+1)*n)+np.log(W[j]+1e-12),axis=1); V=coh(p)
                    Q.append((s.doc,a,np.array([V[o[:-1],o[1:]].sum() for o in O])))
        for nm,D in(('문단',P),('문장',Q)):
            if len(D)<20: continue
            o={}
            for l in lams:
                f=(lambda a,b:b) if l is None else (lambda a,b:a+l*b)
                v=np.array([((x[0]>x[1:]+1e-9).mean()+.5*(abs(x[0]-x[1:])<=1e-9).mean()) for x in (f(a,b) for _,a,b in D)])
                g=defaultdict(list)
                for (d,_,_),y in zip(D,v): g[d].append(y)
                su=np.array([sum(y) for y in g.values()]);ct=np.array([len(y) for y in g.values()]); I=r.integers(len(su),size=(400,len(su))); bs=su[I].sum(1)/ct[I].sum(1)
                o[l]=(v.mean(),*np.quantile(bs,[.025,.975]))
            out[(k,nm)]=(len(D),o)
    return out
def show(o):
    for (k,nm),(n,d) in o.items(): print(f'  {k} {nm} n={n} '+'  '.join(f"{'겹침만' if l is None else 'λ='+str(l)} {a:.3f}[{b:.3f},{c:.3f}]" for l,(a,b,c) in d.items()),flush=True)
