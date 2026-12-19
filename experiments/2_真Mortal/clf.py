from big_an import *
from sklearn.ensemble import HistGradientBoostingClassifier as GB
KS=('def','dora','vis','over','pts','ted')
def feat(c,use):
    b=list(c['calc'])+[c['g0'],c['ptop']]
    if use:
        A=collections.defaultdict(list)
        for v in c['v']:A[v['n']].append(v['gap']);A[v['n'].split(':')[0]].append(v['gap'])
        for k in KS:v=A.get(k);b+=[np.mean(v),min(v),max(v),np.mean(v)-c['g0']] if v else [np.nan]*4
        for k in('def:del','def:genbutsu'):b.append(A[k][0] if k in A else np.nan)
        b+=[float(c['chg'][h]) for h in HY]+[float(h in c['S']) for h in HY]
    return b
def fit(dev,te,use):
    P=0
    for s in range(5):
        m=GB(max_iter=250,learning_rate=.04,max_leaf_nodes=12,min_samples_leaf=15,l2_regularization=1.,random_state=s,max_features=.5).fit([feat(c,use) for c in dev],[c['cause'] for c in dev]);P=P+m.predict_proba([feat(c,use) for c in te])
    return P/5,list(m.classes_)
if __name__=='__main__':
    dev,te=ld(('d1','d2')),ld(('e1','e2'));y=np.array([c['cause'] for c in te]);print('定',len(dev),'检',len(te))
    for use,n in((0,'只用计算器'),(1,'计算器+重跑')):
        P,cl=fit(dev,te,use);pr=np.array(cl)[P.argmax(1)];print(f'\n== {n}: 强制作答正确率 {np.mean(pr==y):.1%}')
        # 给结论=最高概率类不是手滑且概率>阈值
        for th in(.4,.5,.6,.7,.8,.9):
            g=(pr!=X)&(P.max(1)>th);sl=y==X;print(f'  阈值{th}: 给结论 {g.mean():.0%} 对 {np.mean(pr[g]==y[g]):.0%} 手滑误报 {g[sl].mean():.1%} 召回',{h:f'{np.mean(g[y==h]&(pr[y==h]==h)):.0%}' for h in HY.values()})
        np.savez(f'big/clf{use}.npz',P=P,y=y,cl=np.array(cl))
