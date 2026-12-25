import json,subprocess,os,time,re
from collections import defaultdict
A=json.load(open('data/en_arxiv.json'))
g=defaultdict(list); seen=set()
for x in sorted(A,key=lambda x:-x['cited']):
    m=re.search(r'arxiv\.org/abs/([\w.\-/]+?)(v\d+)?$',x['arxiv'])
    if m and m.group(1) not in seen: seen.add(m.group(1)); x['id']=m.group(1); g[(x['field'],x['journal'])].append(x)
S=[]
for k in range(60):
    for (f,j),v in g.items():
        if k<len(v) and k<(60 if f=='통계' else 35): S.append(v[k])
json.dump(S,open('data/arx_sel.json','w'),ensure_ascii=False); print(len(S),{k:len(v) for k,v in g.items()},flush=True)
for n,x in enumerate(S):
    p='data/arx/'+x['id'].replace('/','_')
    if os.path.exists(p): continue
    t=time.time(); subprocess.run(['curl','-sSL','-m','60','-o',p,f"https://export.arxiv.org/e-print/{x['id']}"],capture_output=True)
    if n%50==0: print(n,flush=True)
    time.sleep(max(0,3-(time.time()-t)))
print('끝')
