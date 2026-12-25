import json,subprocess,os,time,gzip
from concurrent.futures import ThreadPoolExecutor
L=json.load(open('data/epmc_list.json'))
def f(x):
    i=x['id']; p=f"data/epmc/{i}.xml.gz"
    if os.path.exists(p): return 1
    for v in (1,2,3):
        b=subprocess.run(['curl','-sS','-m','60',f"https://pmc-oa-opendata.s3.amazonaws.com/{i}.{v}/{i}.{v}.xml"],capture_output=True).stdout
        if b'<body' in b:
            with gzip.open(p,'wb',5) as h:h.write(b)
            return 1
    return 0
t=time.time();n=k=0
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(f,L):
        n+=1;k+=r
        if n%1000==0: print(n,k,round(time.time()-t),flush=True)
print('끝',n,k)
