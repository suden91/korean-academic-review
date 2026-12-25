import os; PAPERFLOW=os.environ.get('PAPERFLOW','../../paperflow')   # paperflow 저장소 위치
import json,sys,re,glob,pickle
from collections import Counter,defaultdict
import numpy as np
sys.path[:0]=[PAPERFLOW]
from paperflow.corpus import split_sentences,load_peerread
INT=re.compile(r'^\W*[\dIVX.\s]*(introduction|background|main|overview)\b',re.I); CON=re.compile(r'conclusion|concluding|^\W*[\dIVX.\s]*(discussion|summary|outlook|future work)',re.I); REL=re.compile(r'related work|previous work|prior work|related literature|literature review',re.I); RES=re.compile(r'results? and discussion',re.I)
def build(R):
    out=[]
    for r in R:
        secs=[];kind='body';seen=False
        heads=[s for s in r['secs'] if not s.get('sub') and s['h']!='Abstract']
        if len(heads)<2: continue          # 제목 없이 이어지는 글은 어디까지가 서론인지 알 수 없다
        for i,s in enumerate(r['secs']):
            h=s['h'];sub=s.get('sub')
            if re.search(r'online content|authors?.? contributions?|key ?points|highlights',h,re.I): continue
            if h=='Abstract': k='abstract'
            elif not sub or kind=='body':
                if RES.search(h): k='body'
                elif REL.search(h): k='related'
                elif INT.search(h) and i<=2 and not seen: k='intro';seen=True
                elif CON.search(h): k='conclusion' if re.search('conclu|summary|outlook|future work',h,re.I) else 'discussion'
                else: k='body'
            else: k=kind if kind!='intro' or i<=6 else 'body'
            if not sub: kind=k
            ps=[re.sub(r'\[1\](?=[A-Za-z])','[1] ',p) for p in s['p']]; ps=[split_sentences(p) for p in ps]; ps=[p for p in ps if p]
            if k=='abstract': ps=ps[:1]
            if not ps: continue
            if k=='intro' and len(ps)>12: k='body'
            if secs and secs[-1][0]==k and k!='body' and k!='abstract': secs[-1][1].extend(ps)
            else: secs.append([k,ps])
        if sum(len(p) for _,q in secs for p in q)>=30: out.append(dict(id=r['id'],field=r['field'],journal=r['journal'],year=r['year'],cited=r['cited'],secs=secs))
    return out
if __name__=='__main__':
    R=[json.loads(l) for f in('epmc','arx') for l in open(f'data/{f}_parsed.jsonl')]
    F={'통계':'통계','통계·계산':'통계·계산생물','수학·정보':'수학·정보','전산':'전산','물리·천문':'물리·천문'}
    for r in R: r['field']=F.get(r['field'],r['field'])
    D=build(R); print(len(D),Counter(d['field'] for d in D),Counter(k for d in D for k,_ in d['secs']))
    pickle.dump(D,open('data/en_docs.pkl','wb'))
