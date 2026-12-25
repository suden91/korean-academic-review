"""영문 전문을 paperflow 형식(섹션 > 문단)으로. JATS XML과 arXiv LaTeX"""
import os; PAPERFLOW=os.environ.get('PAPERFLOW','../../paperflow')   # paperflow 저장소 위치
import gzip,json,os,re,sys,glob,tarfile,io
from multiprocessing import Pool
from lxml import etree
sys.path.insert(0,PAPERFLOW)
SKIP=re.compile(r'acknowledg|funding|author contribution|competing|conflict|supplement|data availab|code availab|abbreviat|appendix|reference|ethic|reporting summary|additional information|declaration|availability',re.I)
def txt(p):
    for e in list(p.iter()):
        if not isinstance(e.tag,str): continue
        t=etree.QName(e).localname
        if t=='xref' and e.get('ref-type')=='bibr':
            for c in list(e): e.remove(c)
            e.text='@@C@@'
        elif t in('inline-formula','disp-formula','math','tex-math'):
            for c in list(e): e.remove(c)
            e.text=' \u2208 '
        elif t in('fig','table-wrap','fn','list','boxed-text','supplementary-material','graphic','media','disp-formula-group'):
            for c in list(e): e.remove(c)
            e.text=' '
    s=''.join(p.itertext())
    s=re.sub(r'[\[(]?\s*@@C@@(?:[\s,;\u2013\-–and]*@@C@@)*\s*[\])]?',' [1]',s)
    s=re.sub(r'\s+',' ',s).strip(); return re.sub(r'(?<=[a-z0-9%)])\.\s*\[1\]\s*(?=[A-Z]|$)',' [1]. ',s).replace(' [1] .',' [1].').replace(' [1] ,',' [1],').strip()
def jats(x):
    p=f"data/epmc/{x['id']}.xml.gz"
    if not os.path.exists(p): return None
    try: r=etree.fromstring(re.sub(rb'<!DOCTYPE[^>]*>',b'',gzip.open(p).read()).strip(),etree.XMLParser(recover=True,huge_tree=True,resolve_entities=False,no_network=True,load_dtd=False))
    except Exception: return None
    if r is None: return None
    if (r.get('article-type') or '') not in('research-article','brief-report','rapid-communication','methods-article','case-report'): return None
    out=[]
    for a in r.iterfind('.//front//abstract'):
        if a.get('abstract-type'): continue
        ps=[txt(p) for p in a.iter('p')]
        if ps: out.append(dict(h='Abstract',p=[' '.join(ps)])); break
    b=r.find('.//body')
    if b is None: return None
    lead=[txt(p) for p in b if p.tag=='p']
    if len(lead)>=2: out.append(dict(h='Introduction',p=lead))
    for s in b:
        if s.tag!='sec': continue
        h=''.join((s.find('title') if s.find('title') is not None else etree.Element('x')).itertext()).strip()
        if SKIP.search(h): out.append(dict(h='body',p=[])); continue
        ps=[txt(p) for p in s if p.tag=='p']
        sub=[(''.join((q.find('title') if q.find('title') is not None else etree.Element('x')).itertext()).strip(),[txt(p) for p in q if p.tag=='p']) for q in s.iter('sec') if q is not s]
        out.append(dict(h=h,p=ps))
        for hh,pp in sub:
            if pp and not SKIP.search(hh): out.append(dict(h=hh or 'body',p=pp,sub=1))
    return dict(id=x['id'],field=x['field'],journal=x['journal'],year=x['year'],cited=x['cited'],title=x['title'],secs=out)
def tex(x):
    p='data/arx/'+x['id'].replace('/','_')
    if not os.path.exists(p): return None
    d=open(p,'rb').read()
    if d[:4]==b'%PDF': return None
    try: d=gzip.decompress(d)
    except Exception: pass
    F={}
    try:
        with tarfile.open(fileobj=io.BytesIO(d)) as t:
            for m in t.getmembers():
                if m.isfile() and m.name.lower().endswith(('.tex','.ltx')) and m.size<5e6: F[m.name]=t.extractfile(m).read().decode('utf-8','ignore')
    except Exception: F={'main.tex':d.decode('utf-8','ignore')}
    main=[n for n,s in F.items() if '\\begin{document}' in s or '\\documentstyle' in s]
    if not main: return None
    n=max(main,key=lambda n:len(F[n])); s=F[n]
    def inc(m):
        k=m.group(1).strip(); k=k if k.endswith('.tex') else k+'.tex'
        for q in F:
            if q==k or q.endswith('/'+k.lstrip('./')) : return F[q]
        return ' '
    for _ in range(3): s=re.sub(r'\\(?:input|include)\s*\{([^}]*)\}',inc,s)
    s=re.sub(r'(?<!\\)%.*','',s); i=s.find('\\begin{document}'); s=s[i+16:] if i>=0 else s
    for e in('\\begin{thebibliography}','\\bibliography{','\\appendix','\\end{document}','\\printbibliography'):
        j=s.find(e); s=s[:j] if j>0 else s
    if len(s)>1.5e6: return None
    ab=re.search(r'\\begin\{abstract\}(.*?)\\end\{abstract\}|\\abstract\{(.*?)\}\s*\n\s*\n',s,re.S)
    s=re.sub(r'\\begin\{abstract\}.*?\\end\{abstract\}','',s,flags=re.S)
    def cl(t):
        for e in('figure','table','algorithm','algorithmic','tabular','tikzpicture','lstlisting','verbatim','proof','theorem','lemma','proposition','corollary','definition','thebibliography','wrapfigure','assumption','remark','thm','lem','prop','cor','defn'):
            t=re.sub(r'\\begin\{'+e+r'\*?\}.*?\\end\{'+e+r'\*?\}','\n\n',t,flags=re.S)
        for e in('equation','align','eqnarray','gather','multline','displaymath','math','array','split','cases','flalign','alignat'):
            t=re.sub(r'\s*\\begin\{'+e+r'\*?\}.*?\\end\{'+e+r'\*?\}\s*',' \u2208 ',t,flags=re.S)
        t=re.sub(r'\s*\$\$.*?\$\$\s*|\s*\\\[.*?\\\]\s*',' \u2208 ',t,flags=re.S); t=re.sub(r'\$[^$]{1,400}\$|\\\(.*?\\\)',' \u2208 ',t,flags=re.S)
        t=re.sub(r'\\[cC]ite[a-zA-Z]*\*?(?:\s*\[[^\]]*\])*\s*\{[^}]*\}',' [1]',t)
        t=re.sub(r'(?:Fig(?:ure|\.)?|Table|Section|Sec\.|Eq\.|Equation)s?[~\s]*\(?\\(?:eq)?ref\{[^}]*\}\)?',lambda m:m.group(0).split('~')[0].split('\\')[0].split(' ')[0].rstrip('(')+' 1',t)
        t=re.sub(r'\\(?:label|vspace|hspace|footnote|thanks|includegraphics|index|bibliographystyle|setcounter|def|newcommand|renewcommand)\*?(?:\[[^\]]*\])?\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}',' ',t)
        t=re.sub(r'\\(?:eq|auto|c|C)?ref\{[^}]*\}','1',t)
        for _ in range(3): t=re.sub(r'\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}',r'\1',t)
        t=re.sub(r'\\(?:begin|end)\s*\w*','',t); t=re.sub(r'\\[a-zA-Z]+\*?',' ',t)
        t=t.replace('~',' ').replace('{','').replace('}','').replace("``",'"').replace("''",'"').replace('\\','')
        return [re.sub(r'\s+',' ',q).strip() for q in re.split(r'\n\s*\n',t) if q.strip()]
    out=[]
    if ab: out.append(dict(h='Abstract',p=[' '.join(cl(ab.group(1) or ab.group(2) or ''))]))
    P=re.split(r'\\(section|subsection|subsubsection)\*?\s*(?:\[[^\]]*\])?\s*\{((?:[^{}]|\{[^{}]*\})*)\}',s)
    lead=[q for q in cl(P[0]) if len(q)>250]
    if len(lead)>=2: out.append(dict(h='Introduction',p=lead))
    for k in range(1,len(P)-2,3):
        h=re.sub(r'[\\{}]','',P[k+1]).strip()
        if SKIP.search(h):
            if P[k]=='section': out.append(dict(h='body',p=[]))
            continue
        q=cl(P[k+2])
        out.append(dict(h=h,p=q,**({'sub':1} if P[k]!='section' else {})))
    return dict(id='arXiv:'+x['id'],field=x['field'],journal=x['journal'],year=x['year'],cited=x['cited'],title=x['title'],secs=out)
def prose(q):
    w=re.findall(r'[A-Za-z]{2,}',q)
    return len(w)>=20 and sum(c.isalpha() and c.isascii() or c.isspace() for c in q)/len(q)>.75 and bool(re.search(r'[.!?:]\W*$',q)) and q.count('\u2208')<.12*len(w)
if __name__=='__main__':
    which=sys.argv[1]
    L=json.load(open('data/epmc_list.json' if which=='epmc' else 'data/arx_sel.json')); n=m=0
    with Pool(2) as p,open(f'data/{which}_parsed.jsonl','w') as h:
        for r in p.imap_unordered(jats if which=='epmc' else tex,L,chunksize=20):
            if not r: continue
            for s in r['secs']: s['p']=[q for q in s['p'] if prose(q)]
            if sum(bool(s['p']) for s in r['secs'])>=3: h.write(json.dumps(r,ensure_ascii=False)+'\n'); n+=1
    print(which,'논문',n)
