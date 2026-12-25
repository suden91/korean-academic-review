from en_train import *
D=pickle.load(open('data/en_docs.pkl','rb'))
if __name__=='__main__':
    P=[]; by={}
    from paperflow.corpus import load_peerread
    for s in load_peerread('data/pr/data/arxiv.cs.*/*/parsed_pdfs/*.json'):
        by.setdefault(s.doc,[]).append([s.kind,s.paragraphs])
    r=np.random.default_rng(5); ks=sorted(by); ks=[ks[i] for i in r.permutation(len(ks))[:2400]]
    P=[dict(id='PR:'+k.split('/')[-1],field='전산(arXiv)',journal='arXiv cs.CL/cs.LG',year=None,cited=None,secs=by[k]) for k in ks if sum(len(p) for _,q in by[k] for p in q)>=30]
    for d in D: d['field']={'통계·계산생물':'통계·계산생물'}.get(d['field'],d['field'])
    tr,va,te=split(D+P); pickle.dump((tr,va,te),open('data/en_split.pkl','wb'))
    print('학습',Counter(d['field'] for d in tr),len(tr),len(va),len(te),flush=True)
    e=Enc(tok_en); M.encode=e
    ss=sections(tr,np.random.default_rng(1),9000); print('섹션',Counter(x.kind for x in ss),'문장',sum(len(p) for s in ss for p in s.paragraphs))
    V=vocab(tr,tok_en,800,TOP); print(V[250:420]); pickle.dump((V,ss),open('data/en_fit.pkl','wb'))
