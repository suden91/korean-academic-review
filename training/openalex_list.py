"""OpenAlex에서 인용 수를 받는다 (키 없이 쓰는 하루 한도 안에서)
  data/en_arxiv.json    학술지마다 arXiv 판이 있는 논문의 인용 상위 200편
  data/ko_openalex.json 국문 후보 DOI(data/ks_doi.json)의 인용 수, 학술지, 분야"""
import json,re,subprocess,time,urllib.parse
def call(p):
    u='https://api.openalex.org/works?'+urllib.parse.urlencode(p)
    for _ in range(3):
        try: d=json.loads(subprocess.run(['curl','-sS','-m','60',u],capture_output=True).stdout); d['results']; return d
        except Exception: time.sleep(3)
ISSN={'통계':['0090-5364','0162-1459','1369-7412','0006-3444','1932-6157','0883-4237','1532-4435','1061-8600','1350-7265'],'수학·정보':['0018-9448','1053-587X','1052-6234','0018-9286','0091-1798','0025-5610'],'전산':['0162-8828','2162-237X','0004-5411'],'물리·천문':['0031-9007','2160-3308','1745-2473','0004-637X','2469-9950']}
A=[]
for f,js in ISSN.items():
    for i in js:
        d=call({'filter':f'primary_location.source.issn:{i},locations.source.id:S4306400194,type:article,publication_year:2000-2025','sort':'cited_by_count:desc','per_page':200,'select':'id,doi,title,cited_by_count,publication_year,primary_location,locations'})
        for x in d['results'] if d else []:
            l=[y.get('landing_page_url') or '' for y in x['locations'] if 'arxiv.org' in (y.get('landing_page_url') or '')]
            if l: A.append(dict(field=f,journal=(x['primary_location'].get('source') or {}).get('display_name'),doi=x['doi'],title=x['title'],cited=x['cited_by_count'],year=x['publication_year'],arxiv=l[0]))
json.dump(A,open('data/en_arxiv.json','w'),ensure_ascii=False)
L=[x for x in sorted(set(json.load(open('data/ks_doi.json')).values())) if re.fullmatch(r'10\.\d{4,5}/[a-z0-9._()/;:-]+',x)]; R={'_asked':L}
for i in range(0,len(L),80):
    d=call({'filter':'doi:'+'|'.join(L[i:i+80]),'per_page':100,'select':'doi,cited_by_count,publication_year,language,primary_location,primary_topic,type'})
    for x in d['results'] if d else []:
        t=x.get('primary_topic') or {}
        R[x['doi'].replace('https://doi.org/','')]=dict(cited=x['cited_by_count'],year=x['publication_year'],lang=x['language'],journal=((x['primary_location'] or {}).get('source') or {}).get('display_name'),field=(t.get('field') or {}).get('display_name'),domain=(t.get('domain') or {}).get('display_name'),type=x['type'])
json.dump(R,open('data/ko_openalex.json','w'),ensure_ascii=False)
