from hh import *
D=json.load(open('data/ko_corpus.json')); S={x['id']:x for x in json.load(open('data/ks_sel.json'))}
AB={}
for f in('train','val','test'):
    for l in open(f'data/ks_{f}.txt'):
        x=json.loads(l); AB[x['id']]=x['abstract']
BAD=re.compile(r'핵심용어|주제어|교신저자|Corresponding|이 논문은|E-mail|접수|연구비|지원을 받아|지원으로 수행')
for d in D:
    d['field']=S[d['id']]['group']
    d['secs']=[[k,[q for q in ([s for s in p if not BAD.search(s)] for p in ps) if q]] for k,ps in d['secs']]
    d['secs']=[x for x in d['secs'] if x[1]]
    a=[s for s in tc.split_sents(re.sub(r'\s+',' ',AB.get(d['id'],''))) if len(s.split())>=4]
    if 3<=len(a)<=20: d['secs'].insert(0,['abstract',[a]])
r=np.random.default_rng(0); ix=r.permutation(len(D)); n=len(D); te=[D[i] for i in ix[:int(.15*n)]]; va=[D[i] for i in ix[int(.15*n):int(.3*n)]]; tr=[D[i] for i in ix[int(.3*n):]]
json.dump(dict(test=[d['id'] for d in te],val=[d['id'] for d in va],train=[d['id'] for d in tr]),open('data/ko_split.json','w'))
import pickle; pickle.dump((tr,va,te),open('data/ko_docs.pkl','wb'))
print(len(tr),len(va),len(te),Counter(k for d in D for k,_ in d['secs']))
if __name__=='__main__':
    import sys
    M.encode=Enc(tok_ko); ss=sections(tr,np.random.default_rng(1),6000); V=vocab(tr,tok_ko,1200)
    for size,z,k in eval(sys.argv[1]):
        t=time.time(); m=M.HierHMM(V[:size],z,k,seed=0).fit(ss,iters=40); print('##',size,z,k,'학습',round(time.time()-t),'초',flush=True)
        show(order_eval(m,va,M.encode,coh_ko,[None,0,2,4])); m.save(f'data/ko_{size}_{z}_{k}.npz')
