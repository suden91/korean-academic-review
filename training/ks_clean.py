import json,re,sys
from collections import Counter,defaultdict
sys.path.insert(0,'../plugins/korean-academic-review/skills/korean-academic-review/scripts')
import text_check as tc
S={x['id']:x for x in json.load(open('data/ks_sel.json'))}
R=[json.loads(l) for l in open('data/ks_parsed.jsonl')]; R=[r for r in R if r['id'] in S]
core=lambda w:re.sub(r'^\W+|\W+$','',w)
C=Counter()
for r in R:
    for s in r['secs']:
        for p in s['p']:
            for l in p:
                w=l.split(); C.update(map(core,w[1:-1]))
N=sum(C.values())
def join(ls):
    o=ls[0]
    for l in ls[1:]:
        a=o.rsplit(' ',1)[-1]; b=l.split(' ',1)[0]
        x,y=core(a),core(b)
        m=False
        if re.search(r'[가-힣]$',a) and re.match(r'[가-힣]',b):
            m=(C[x+y]+.02)*N>(C[x]+.02)*(C[y]+.02) and (C[x+y]>0 or C[x]==0 or C[y]==0)
        o+=('' if m else ' ')+l
    o=re.sub(r'\s+([.,)\]])',r'\1',re.sub(r'([(\[])\s+',r'\1',o)); return re.sub(r'\s+',' ',o)
INTRO=re.compile(r'서론|머리말|연구의?배경|연구목적|개요|introduction',re.I); CONC=re.compile(r'결론|맺음말|결언|요약및|토의및|conclusion|고찰및결론',re.I); REL=re.compile(r'선행연구|관련연구|이론적배경|문헌연구|연구동향|기존연구|relatedwork',re.I); END=re.compile(r'참고문헌|감사|사사|references|부록|후기|acknowledg',re.I)
def top(n): 
    m=re.match(r'\s*(?:제\s*)?(\d{1,2}|[ⅠⅡⅢⅣⅤⅥⅦⅧ]|[IVX]{1,4})',n or ''); return m.group(1) if m else ''
ROM={c:str(i+1) for i,c in enumerate('ⅠⅡⅢⅣⅤⅥⅦⅧ')}; ROM.update({'I':'1','II':'2','III':'3','IV':'4','V':'5','VI':'6','VII':'7','VIII':'8'})
out=[];why=Counter()
for r in R:
    secs=[];kind=None;last=None
    # 서론 제목을 못 읽었지만 다음 큰 제목이 2번이면 앞부분을 서론으로 본다
    tops=[ROM.get(top(s.get('n')),top(s.get('n'))) for s in r['secs']]
    first2=next((i for i,t in enumerate(tops) if t),None)
    for i,s in enumerate(r['secs']):
        h=re.sub(r'\s','',s['h']); big=not re.match(r'\s*\d+\.\d',s.get('n') or '')
        if END.search(h): break
        if INTRO.search(h) and i<=4: kind='intro'
        elif CONC.search(h): kind='conclusion'
        elif REL.search(h): kind='related'
        elif s['h']=='' : kind='intro' if first2 is not None and tops[first2]=='2' else 'front'
        elif '요약' in h or '초록' in h: kind='front'
        elif big or kind in(None,'front','conclusion'): kind='body'
        ps=[]
        for p in s['p']:
            t=join(p); ss=[x for x in tc.split_sents(t) if 4<=len(x.split())<=60]
            if ss and len(re.findall('[가-힣]',t))>=60 and re.search(r'다\s*(\([^()]*\))?\s*(\[[^\]]*\])?\s*\.',t): ps.append(ss)
        if not ps or kind=='front': continue
        if secs and secs[-1][0]==kind and kind!='body': secs[-1][1].extend(ps)
        else: secs.append([kind,ps])
    k={a for a,_ in secs}; n=sum(len(p) for _,q in secs for p in q)
    if n<30: why['문장 30개 미만']+=1; continue
    if 'intro' not in k and 'conclusion' not in k: why['서론과 결론 없음']+=1; continue
    out.append(dict(id=r['id'],doi=r['doi'],journal=r['journal'],field=r['group'] if 'group' in r else S[r['id']]['group'],year=r['year'],cited=r['cited'],secs=secs))
json.dump(out,open('data/ko_corpus.json','w'),ensure_ascii=False)
print('국문 말뭉치',len(out),dict(why)); print(Counter(x['field'] for x in out)); print(Counter(a for x in out for a,_ in x['secs']),'문장',sum(len(p) for x in out for _,q in x['secs'] for p in q))
import random; random.seed(2)
for x in random.sample(out,3):
    for a,q in x['secs'][:1]+x['secs'][-1:]:
        print('##',x['journal'][:30],a,len(q)); 
        for p in q[:3]: print('  -',' / '.join(p)[:260])
