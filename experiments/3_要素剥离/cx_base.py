from cxq import *
from sklearn.ensemble import HistGradientBoostingRegressor as GB
tr=json.load(open('cx/t.json'));Q,_,_=scan([json.loads(l) for l in open('cx/t.mj')]);te=json.load(open('cx/b_x.json'));FS=['立直','点数','场次','宝牌','自己是亲','立直家是亲'];M={}
for f in FS:
    X,y=[],[]
    for c in tr:
        if f in c['F']:
            a,b=V(Q[c['all'][0]],c),V(Q[c['all'][1+c['F'].index(f)]],c)
            if np.isfinite(a+b):X.append(c['x']+[a]);y.append(a-b)
    M[f]=[GB(max_iter=300,learning_rate=.05,max_leaf_nodes=15,min_samples_leaf=15,random_state=s,max_features=.6).fit(X,y) for s in range(3)]
    I=[(c,c['F'].index(f)) for c in te if f in c['F']];P=np.mean([m.predict([c['x']+[c['V'][0]] for c,_ in I]) for m in M[f]],0);T=np.array([c['V'][0]-c['V'][1<<i] for c,i in I])
    for (c,i),p in zip(I,P):c.setdefault('pe',{})[f]=p
    print(f"{f}: 训练{len(y)} 经验模型估单项影响 R²={1-np.sum((P-T)**2)/np.sum((T-T.mean())**2):.2f} 平均误差{np.mean(abs(P-T)):.2f} (噪声约0.2) 方向对(|影响|>0.5) {np.mean(np.sign(P)==np.sign(T),where=abs(T)>.5):.0%}")
T,E,S=[],[],[];top=[]
for c in te:
    k=len(c['F']);e=[c['V'][0]-c['V'][1<<i] for i in range(k)];p=[c['pe'][f] for f in c['F']]
    top.append(np.argmax(np.abs(e[1:]))==np.argmax(np.abs(p[1:])))
    for b in range(1<<k):
        if bin(b).count('1')>=2 and not b&1:T.append(c['V'][b]);E.append(c['V'][0]-sum(p[i] for i in range(k) if b>>i&1));S.append(c['V'][0]-sum(e[i] for i in range(k) if b>>i&1))
T,E,S=map(np.array,(T,E,S))
for n,p in(('经验模型',E),('本局重跑',S)):print(n,f'组合推守判断对 {np.mean((p>0)==(T>0)):.1%} 误差 {np.mean(abs(p-T)):.2f} R² {1-np.sum((p-T)**2)/np.sum((T-T.mean())**2):.2f}')
print('经验模型猜中“除立直外最大要素”',f'{np.mean(top):.0%}')
G=collections.defaultdict(list) if 'collections' in globals() else __import__('collections').defaultdict(list)
for c in te:
    k=len(c['F']);e=[c['V'][0]-c['V'][1<<i] for i in range(k)];p=[c['pe'][f] for f in c['F']]
    for b in range(1<<k):
        if bin(b).count('1')>=2 and not b&1:
            t=c['V'][b]>0;G[(c['gf'],c['g'])].append((((c['V'][0]-sum(e[i] for i in range(k) if b>>i&1))>0)==t,((c['V'][0]-sum(p[i] for i in range(k) if b>>i&1))>0)==t))
ks=list(G);r=np.random.default_rng(0);B=[]
for _ in range(2000):
    z=np.concatenate([G[ks[i]] for i in r.integers(len(ks),size=len(ks))]);B.append((*z.mean(0),z[:,0].mean()-z[:,1].mean()))
print('按对局重抽样95%区间 重跑/经验/差',np.percentile(B,[2.5,97.5],axis=0).T.round(3).tolist())
