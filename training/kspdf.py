"""KoreaScience 단어 좌표를 섹션 > 문단으로 되살린다"""
import re,statistics as st
from collections import Counter,defaultdict
HEAD=re.compile(r'^\s*(?:제?\s*\d{1,2}\s*[.장]?\s*|[ⅠⅡⅢⅣⅤⅥⅦⅧIVX]{1,4}\s*[.．]\s*|\d{1,2}(?:\.\d{1,2}){1,2}\.?\s*)?([가-힣A-Za-z][가-힣A-Za-z ,·()\-/및]{0,40})$')
NUM=re.compile(r'^\s*(?:제\s*\d+\s*장|\d{1,2}(?:\.\d{1,2}){0,2}\s*[.]?|[ⅠⅡⅢⅣⅤⅥⅦⅧ]\s*[.．]?|[IVX]{1,4}\s*[.．])\s*(?=[가-힣A-Za-z])')
CAP=re.compile(r'^\s*(Fig|Table|Photo|그림|표|사진|Figure|TABLE|FIG)\s*\.?\s*\d')
MAIN=re.compile(r'^(서론|머리말|들어가며|연구배경|연구의배경|연구배경및목적|연구의배경및목적|개요)$')
def lines_of(words):
    """같은 높이의 단어를 한 줄로 (한 단 안에서)"""
    words=sorted(words,key=lambda w:(w[2]+w[4],w[1])); out=[]
    for w in words:
        c=(w[2]+w[4])/2
        for L in out[-3:]:
            if abs(L['c']-c)<0.45*max(6,min(L['h'],w[4]-w[2])): L['w'].append(w);break
        else: out.append(dict(c=c,h=w[4]-w[2],w=[w]))
    r=[]
    for L in out:
        ws=sorted(L['w'],key=lambda w:w[1])
        r.append(dict(x0=ws[0][1],x1=max(w[3] for w in ws),y0=min(w[2] for w in ws),y1=max(w[4] for w in ws),h=st.median(w[4]-w[2] for w in ws),t=' '.join(w[0] for w in ws),
                      gap=max([b[1]-a[3] for a,b in zip(ws,ws[1:])] or [0])))
    return sorted(r,key=lambda L:L['y0'])
def parse(txt):
    pages=defaultdict(list); W=550
    for l in txt.split('\n'):
        p=l.split('\t')
        if len(p)<8: continue
        try: pages[int(p[7])].append((p[0],*map(int,p[1:5]))); W=int(p[5])
        except ValueError: continue
    hs=Counter()
    for ws in pages.values():
        for w in ws:
            if re.search('[가-힣]',w[0]): hs[w[4]-w[2]]+=len(w[0])
    if not hs: return None
    seq=[]     # (단 왼쪽, 단 오른쪽, 줄)
    for pg in sorted(pages):
        ws=pages[pg]; H=max(w[4] for w in ws)
        mid=W/2
        best=min(range(int(mid-25),int(mid+26),3),key=lambda x:sum(w[1]<x<w[3] for w in ws))
        cross=sum(w[1]<best<w[3] for w in ws); two=cross<0.02*len(ws)+3 and min(sum(w[3]<=best for w in ws),sum(w[1]>=best for w in ws))>0.2*len(ws)
        if two:
            # 줄이 가운데를 메우면(단 사이 간격이 좁으면) 통단 줄로 본다
            for col in (0,1):
                L=lines_of([w for w in ws if ((w[1]+w[3])/2<best)==(col==0)])
                if L: seq.append((pg,col,L))
        else: seq.append((pg,2,lines_of(ws)))
    body=st.median_high([L['h'] for _,_,Ls in seq for L in Ls for _ in range(len(re.findall('[가-힣]',L['t'])))] or [10])
    left=defaultdict(Counter); right=defaultdict(Counter)
    for pg,c,Ls in seq:
        for L in Ls:
            if abs(L['h']-body)<=.12*body+.6 and len(L['t'])>12: left[(c,pg%2)][L['x0']]+=1; right[(c,pg%2)][L['x1']]+=1
    def edge(cn,lo):
        if not cn: return None
        m=max(cn.values()); k=[x for x,v in cn.items() if v>=.25*m]; return min(k) if lo else max(k)
    key=lambda t:re.sub(r'[\d\W]','',t)
    rep=Counter(k for pg,c,Ls in seq for k in {key(L['t']) for L in Ls if len(L['t'])<90})
    npg=len(pages)
    secs=[dict(h='',p=[])]; cur=None; prev=None
    for pg,c,Ls in seq:
        lx,rx=edge(left[(c,pg%2)],1),edge(right[(c,pg%2)],0)
        if lx is None: continue
        prevy=None
        for L in Ls:
            t=L['t'].strip(); ko=len(re.findall('[가-힣]',t)); nb=abs(L['h']-body)<=.12*body+.6
            if len(t)<90 and (re.search(r'제\s*\d+\s*권|논문집\s*$|학회지\s*$|Vol\.|pp\.',t) or (len(key(t))>=4 and rep[key(t)]>=max(3,npg*.3))): continue
            hd=t if len(t)<=45 else ''
            isnum=NUM.match(hd) if hd else None
            bare=re.sub(r'[^가-힣A-Za-z]','',NUM.sub('',hd)) if hd else ''
            if hd and (isnum or L['h']>body*1.08 or bare in('서론','결론','참고문헌','요약','초록','감사의글','References','REFERENCES','고찰','결과')) and re.search('[가-힣A-Za-z]',hd) and not re.search(r'(다|요|음|함)\s*[.]?$|[=,]$|[.]$',hd) and not CAP.match(hd) and L['h']>=body*.9 and (HEAD.match(NUM.sub('',hd)) ) and (ko>=2 or bare.lower() in('references','reference')) and L['x1']<rx-15+ (0 if isnum else 0):
                if (isnum or bare in('서론','결론','참고문헌','고찰','결론및고찰','요약')):
                    secs.append(dict(h=hd,p=[],n=isnum.group(0).strip() if isnum else '')); cur=None; prev=None; continue
            if CAP.match(t): cur=None; prev='cap'; continue
            if not nb or ko<4 or ko<.35*len(re.sub(r'\s','',t)) or L['gap']>35:
                if not nb and cur is not None and ko<4: pass
                prev='skip' if not nb else prev
                continue
            ind=L['x0']-lx
            new=cur is None or (4<=ind<=30 and cur['last'].rstrip()[-1:] in '.?!:)]”"' ) or (cur['lastx1']<rx-25 and cur['last'].rstrip()[-1:] in '.?!')
            if ind>45: continue
            if new:
                cur=dict(t=[t],last=t,lastx1=L['x1'],ind=ind); secs[-1]['p'].append(cur)
            else: cur['t'].append(t); cur['last']=t; cur['lastx1']=L['x1']
            prev=None
    return [dict(h=s['h'],n=s.get('n',''),p=[p['t'] for p in s['p']]) for s in secs if s['p'] or s['h']]
if __name__=='__main__':
    import zipfile,random,sys
    z=zipfile.ZipFile('data/ks_test.zip'); N=[n for n in z.namelist() if n.endswith('.txt')]; random.Random(int(sys.argv[1])).shuffle(N)
    for n in N[:int(sys.argv[2])]:
        r=parse(z.read(n).decode()); print('#####',n)
        for s in r or []:
            print('##',s['h'],'|문단',len(s['p']))
            for p in s['p'][:int(sys.argv[3])]: x=' '.join(p); print('   -',len(p),x[:70],'...',x[-30:])
