import json,subprocess,urllib.parse,sys,time
E='https://www.ebi.ac.uk/europepmc/webservices/rest/search'
def get(q,n):
    out=[];cur='*'
    while len(out)<n:
        u=E+'?'+urllib.parse.urlencode(dict(query=q,sort='CITED desc',format='json',pageSize=min(1000,n),cursorMark=cur,resultType='lite'))
        for _ in range(4):
            try: d=json.loads(subprocess.run(['curl','-sS','-m','90',u],capture_output=True).stdout);break
            except Exception: time.sleep(3)
        r=d['resultList']['result']; out+=r
        if not r or d.get('nextCursorMark') in(None,cur): break
        cur=d['nextCursorMark']
    return d['hitCount'],out[:n]
PHYS='(battery OR catalyst OR catalysis OR graphene OR perovskite OR superconductivity OR photonic OR quantum OR alloy OR semiconductor OR polymer OR nanoparticles)'
EARTH='(climate OR ocean OR atmospheric OR earthquake OR carbon OR soil OR glacier)'
ENG='(robot OR sensor OR "machine learning" OR "neural network" OR wearable OR additive OR device OR microfluidic)'
J=[ # 분야, 학술지, 추가 조건, 편수
('재료·화학·물리','Nature communications',PHYS,600),('지구·환경','Nature communications',EARTH,250),('공학','Nature communications',ENG,250),
('재료·화학·물리','Science advances',PHYS,300),('지구·환경','Science advances',EARTH,200),('공학','Science advances',ENG,200),
('재료·화학·물리','Nature',PHYS,200),('지구·환경','Nature',EARTH,150),('공학','Nature',ENG,150),
('재료·화학·물리','Advanced science',None,300),('재료·화학·물리','Nano-micro letters',None,200),('재료·화학·물리','Light, science & applications',None,200),
('재료·화학·물리','Chemical science',None,300),('재료·화학·물리','ACS central science',None,200),('재료·화학·물리','Communications chemistry',None,100),
('공학','Microsystems & nanoengineering',None,200),('공학','Sensors (Basel, Switzerland)',None,300),('공학','Materials (Basel, Switzerland)',None,250),('공학','Micromachines',None,150),('공학','Polymers',None,150),
('공학','Journal of the Royal Society, Interface',None,200),('공학','Scientific reports',ENG,250),('재료·화학·물리','Scientific reports',PHYS,250),('지구·환경','Scientific reports',EARTH,200),
('지구·환경','Global change biology',None,150),('지구·환경','Proceedings of the National Academy of Sciences of the United States of America',EARTH,200),
('생명','Nature communications','(gene OR cell OR protein)',250),('생명','Nucleic acids research',None,200),('생명','eLife',None,250),('생명','Genome biology',None,200),('생명','Proceedings of the National Academy of Sciences of the United States of America','(gene OR cell OR protein)',200),
('통계·계산','PLoS computational biology',None,300),('통계·계산','Bioinformatics (Oxford, England)',None,250),('통계·계산','Statistics in medicine',None,250),('통계·계산','Biostatistics (Oxford, England)',None,150),('통계·계산','Biometrics',None,150),('통계·계산','BMC bioinformatics',None,200),('통계·계산','BMC medical research methodology',None,200),('통계·계산','Journal of cheminformatics',None,150),
]
seen={};
for f,j,x,n in J:
    q=f'JOURNAL:"{j}" AND OPEN_ACCESS:Y AND IN_EPMC:Y AND LANG:eng AND NOT PUB_TYPE:"review" AND NOT PUB_TYPE:"review-article" AND FIRST_PDATE:[2005-01-01 TO 2025-12-31]'+(f' AND ABSTRACT:{x}' if x else '')
    h,r=get(q,n); k=0
    for p in r:
        if p.get('pmcid') and p['pmcid'] not in seen: seen[p['pmcid']]=dict(id=p['pmcid'],field=f,journal=p.get('journalTitle'),year=p.get('pubYear'),cited=p.get('citedByCount',0),title=p.get('title'),type=p.get('pubType'));k+=1
    c=[p.get('citedByCount',0) for p in r]
    print(f,j[:40],'전체',h,'추가',k,'인용 중앙값',c[len(c)//2] if c else None,'최소',c[-1] if c else None,flush=True)
json.dump(list(seen.values()),open('data/epmc_list.json','w'),ensure_ascii=False); print(len(seen))
