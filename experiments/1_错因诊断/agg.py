# 一个有主要弱点的玩家，攒多少个明显失误能认出弱点？ t1 校准召回率，t2 测试
import sys
from nn import *
def cs_of(i,ms,sym):
    d,P=L(i,ms);t=np.mean([P[m].mean(0) if sym else P[m][0] for m in ms],0);tp=t.argmax(1);r=[]
    for c in d['cases']:
        x=c['v'][0]['x']
        if tp[x]==c['tj'] and t[x,c['ts']]<.1 and t[x,c['tj']]>.5:
            cc={**c,'v':[{'n':v['n'],'k':int(tp[v['x']])} for v in c['v']]};r.append((c['cause'],rerun(cc,lambda x:x['k'])))
    return r
def main(ms,sym=True):
    cal,te=cs_of(1,ms,sym),cs_of(2,ms,sym);H=list(HY.values())
    M=np.array([[np.mean([o==h for k,o in cal if k==c]) for h in H] for c in CA])  # P(输出h|真因c)
    print('校准矩阵(行=真因)');[print('  ',c,M[i].round(2)) for i,c in enumerate(CA)]
    by={c:[o for k,o in te if k==c] for c in CA};rng=np.random.default_rng(0)
    for share in (.5,.35):
        for n in (10,20,40,80,160):
            acc={}
            for w in H:
                ok=0
                for _ in range(1000):
                    p=np.array([share if c==w else (1-share)/4 for c in CA]);ks=rng.choice(5,n,p=p);o=[by[CA[k]][rng.integers(len(by[CA[k]]))] for k in ks]
                    cnt=np.array([sum(x==h for x in o) for h in H],float)
                    # 极大似然：哪个弱点最能解释这些输出
                    ll=[]
                    for w2 in range(4):
                        q=np.array([share if i==w2 else (1-share)/4 for i in range(5)])@M;q=np.clip(q,1e-3,1);ll.append((cnt*np.log(q)).sum()+(n-cnt.sum())*np.log(1-q.sum()))
                    ok+=H[int(np.argmax(ll))]==w
                acc[w]=ok/1000
            print(f'主弱点占{share:.0%} 失误数{n}:',{k:f'{v:.0%}' for k,v in acc.items()},'平均 %.0f%%'%(100*np.mean(list(acc.values()))))
if __name__=='__main__':main(sys.argv[1:])
