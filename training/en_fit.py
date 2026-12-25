from en_train import *
tr,va,te=pickle.load(open('data/en_split.pkl','rb')); V,ss=pickle.load(open('data/en_fit.pkl','rb')); seed=int(sys.argv[1])
size,z,k=map(int,sys.argv[2:5]); tg=f'{size}_{z}_{k}_s{seed}'; e=Enc(tok_en); M.encode=e; m=M.HierHMM(V[:size],z,k,seed=seed).fit(ss,iters=60); m.save(f'data/en6_{tg}.npz')
for nm,g in (('저널',lambda d:not d['id'].startswith('PR:')),('전산(기존 자료)',lambda d:d['id'].startswith('PR:'))): print('## 새 모형',tg,round(m.history[-1],3),nm); show(order_eval(m,[d for d in va if g(d)],e,cohesion,[0,4],kinds=('intro','related','conclusion','discussion')))
