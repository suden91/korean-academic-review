import json,re,zipfile,sys,os
from collections import defaultdict,Counter
from multiprocessing import Pool
import numpy as np
from kspdf import parse,NUM
D=json.load(open('data/ks_doi.json')); R=json.load(open('data/ko_openalex.json')); R.pop('_asked')
SCI={'Engineering','Computer Science','Environmental Science','Agricultural and Biological Sciences','Earth and Planetary Sciences','Materials Science','Energy','Physics and Astronomy','Chemical Engineering','Chemistry','Mathematics','Biochemistry, Genetics and Molecular Biology','Decision Sciences'}
STATJ=re.compile('statist|통계|data and information science|데이터정보',re.I)
C=[]
for i,d in D.items():
    r=R.get(d)
    if i.startswith('JAKO') and r and r['journal'] and (r['field'] in SCI or STATJ.search(r['journal'])) and r['type']=='article': C.append(dict(id=i,doi=d,**r))
G={'Engineering':'공학','Computer Science':'전산·수학','Mathematics':'전산·수학','Decision Sciences':'전산·수학','Environmental Science':'지구·환경','Earth and Planetary Sciences':'지구·환경','Agricultural and Biological Sciences':'생명·농업','Biochemistry, Genetics and Molecular Biology':'생명·농업','Materials Science':'재료·화학·물리','Energy':'재료·화학·물리','Physics and Astronomy':'재료·화학·물리','Chemical Engineering':'재료·화학·물리','Chemistry':'재료·화학·물리'}
for x in C: x['group']='통계' if STATJ.search(x['journal']) else G[x['field']]
JG={}
JC=defaultdict(Counter)
for x in C: JC[x['journal']][x['group']]+=1
# 분야와 발행 연도 안에서의 인용 백분위, 학술지는 그 평균으로 분야 안에서 견준다
Y=defaultdict(list)
for x in C: Y[(x['group'],x['year'])].append(x['cited'])
for x in C:
    v=np.array(Y[(x['group'],x['year'])]); x['pct']=float(((v<x['cited']).mean()+(v<=x['cited']).mean())/2)
J=defaultdict(list)
for x in C: J[(x['group'],JC[x['journal']].most_common(1)[0][0]==x['group'],x['journal'])].append(x['pct'])
jm={(g,j):np.mean(v) for (g,m,j),v in J.items() if len(v)>=20}
S=[]
for g in sorted(set(G.values())|{'통계'}):
    c=[x for x in C if x['group']==g]; w=[jm[(g,x['journal'])] for x in c if (g,x['journal']) in jm]; cut=np.quantile(w,.4)
    s=[x for x in c if jm.get((g,x['journal']),0)>=cut and x['pct']>=.4]; S+=s
    print(g,'후보',len(c),'고름',len(s),'학술지',len({x['journal'] for x in s}),'인용 중앙값',np.median([x['cited'] for x in s]),'(후보',np.median([x['cited'] for x in c]),')',Counter(x['journal'] for x in s).most_common(6))
print('합계',len(S),'학술지',len({x['journal'] for x in S}))
json.dump(S,open('data/ks_sel.json','w'),ensure_ascii=False)
Z=None
def load(x):
    global Z
    if Z is None:
        Z={}
        for f in('train','val','test'):
            z=zipfile.ZipFile(f'data/ks_{f}.zip')
            for n in z.namelist():
                if n.endswith('.txt'): Z[n.split('/')[-1][:-4]]=(z,n)
    z,n=Z[x['id']]
    try: t=z.read(n).decode('utf-8','ignore'); r=parse(t)
    except Exception as e: return None
    return dict(**x,secs=r) if r else None
if __name__=='__main__' and len(sys.argv)>1:
    done={json.loads(l)['id'] for l in open('data/ks_parsed.jsonl')}; S=[x for x in S if x['id'] not in done]; print('추가',len(S))
    with Pool(2) as p, open('data/ks_parsed.jsonl','a') as h:
        n=0
        for r in p.imap_unordered(load,S,chunksize=20):
            if r: h.write(json.dumps(r,ensure_ascii=False)+'\n'); n+=1
        print('해석',n)
