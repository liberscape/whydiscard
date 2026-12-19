import sys,itertools,math,collections
from cxq import *
def load(n):
    cs=json.load(open(f'cx/{n}.json'));js=[json.loads(l) for l in open(f'cx/{n}.mj')];Q,R,b=scan(js);print('引擎拒绝',len(b),'/',len(js));out=[]
    for c in cs:
        g=lambda x:V(Q[x],c) if x is not None else np.nan
        c['V']=[g(x) for x in c['all']];c['A']=[g(x) for x in c['alt']]
        if np.isfinite(c['V']).all():out.append(c)
    json.dump(out,open(f'cx/{n}_v.json','w'));return out
def shap(c):
    k=len(c['F']);V_=c['V'];full=(1<<k)-1;r=[]   # 掩码=被剥离的要素
    for i in range(k):
        s=0
        for b in range(1<<k):
            if b>>i&1:continue
            m=bin(b).count('1');s+=math.factorial(m)*math.factorial(k-1-m)/math.factorial(k)*(V_[b]-V_[b|1<<i])
        r.append(s)
    return r
if __name__=='__main__':
    cs=load(sys.argv[1]);print('有效局面',len(cs),'平均要素数',np.mean([len(c['F']) for c in cs]))
    E=collections.defaultdict(list);A=collections.defaultdict(list);S=collections.defaultdict(list)
    for c in cs:
        s=shap(c)
        for i,f in enumerate(c['F']):E[f].append(c['V'][0]-c['V'][1<<i]);A[f].append(c['V'][0]-c['A'][i]);S[f].append(s[i])
    print('\n要素 | n | 平均影响(正=促使推进) | 中位绝对值 | 超过噪声(0.5) | 剥离后推守翻转 | 换手法相关/同向')
    for f in E:
        e,a=np.array(E[f]),np.array(A[f]);o=np.isfinite(a);big=o&(abs(e)>.5);fl=np.mean([(c['V'][0]>0)!=(c['V'][1<<c['F'].index(f)]>0) for c in cs if f in c['F']])
        print(f"{f} | {len(e)} | {e.mean():+.2f} | {np.median(abs(e)):.2f} | {np.mean(abs(e)>.5):.0%} | {fl:.0%} | {np.corrcoef(e[o],a[o])[0,1]:.2f} / {np.mean(np.sign(e[big])==np.sign(a[big])) if big.any() else float('nan'):.0%}")
    avg={f:np.mean(E[f]) for f in E};T=[];P1=[];P0=[];PG=[];ns=[]
    for c in cs:
        k=len(c['F']);e=[c['V'][0]-c['V'][1<<i] for i in range(k)]
        for b in range(1<<k):
            n=bin(b).count('1')
            if n<2:continue
            T.append(c['V'][b]);P0.append(c['V'][0]);P1.append(c['V'][0]-sum(e[i] for i in range(k) if b>>i&1));PG.append(c['V'][0]-sum(avg[c['F'][i]] for i in range(k) if b>>i&1));ns.append((b&1,n))
    T,P0,P1,PG=map(np.array,(T,P0,P1,PG));L=np.array([x[0]==1 for x in ns])
    for nm,m in(('全部组合',slice(None)),('不含剥离立直的组合',~L)):
        print('\n预测没单独跑过的组合 —',nm,len(T[m]))
        for n,p in(('当作不变',P0),('用常识(该要素平均影响)',PG),('用本局单项重跑结果相加',P1)):t=T[m];q=p[m];print(f'  {n}: 推/守判断对 {np.mean((q>0)==(t>0)):.0%}  平均误差 {np.mean(abs(q-t)):.2f}  R² {1-np.sum((q-t)**2)/np.sum((t-t.mean())**2):.2f}')
    print('\n点数要素按当前顺位:')
    for rk in range(4):
        x=[c['V'][0]-c['V'][1<<c['F'].index('点数')] for c in cs if '点数' in c['F'] and sorted(c['defen'],reverse=True).index(c['defen'][c['l']])==rk]
        y=[c['V'][0]-c['V'][1<<c['F'].index('点数')] for c in cs if '点数' in c['F'] and c['zf']>=1 and c['ju']>=2 and sorted(c['defen'],reverse=True).index(c['defen'][c['l']])==rk]
        print(f'  {rk+1}位 n={len(x)} 平均{np.mean(x):+.2f} 标准差{np.std(x):.2f} | 南3以后 n={len(y)} 平均{np.mean(y) if y else 0:+.2f}')
    top=collections.Counter(max(((abs(s),f) for s,f in zip(shap(c)[1:],c['F'][1:])))[1] for c in cs);print('除立直外占比最大的要素',top)
