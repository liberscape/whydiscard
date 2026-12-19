# 分级标准：改完之后，玩家那张“变得可以接受”（与首选差距 ≤ a，且差距缩小 ≥ b）。阈值只在 m1 上定，m2 只用一次
import itertools
from an_mortal import *
def prep(names):
    cs=cases(names=names);T={a:load(a)[3] for a in names}
    for c in cs:
        t=T[c['f']];ts=c['ts'];g=lambda x:float(max(-30,t[x,ts]-t[x].max()));g0=g(c['v'][0]['x']);H=collections.defaultdict(list)
        for v in c['v'][1:]:
            h=v['n'].split(':')[0]
            if h in HY:H[h].append(g(v['x']))
        dg=c['dg']
        if not dg or dg[0]<=dg[1]:H.pop('def',None)
        if not dg or dg[0]>=dg[1]:H.pop('over',None)
        c['g0']=g0;c['H']={h:v for h,v in H.items() if len(v)>=2}
    return cs
def graded(c,a,b,m,pen=0.):
    best=None
    for h,v in c['H'].items():
        x=np.mean(v) if m=='mean' else min(v)
        if x>=-a and x-c['g0']>=b:
            s=x-c['g0']-(pen if h=='over' else 0)
            if best is None or s>best[0]:best=(s,h)
    return HY[best[1]] if best else None
def met(cs,f):
    g=r=n=s=0
    for c in cs:
        o=f(c)
        if c['cause']==X:n+=1;s+=o is not None
        g+=o is not None;r+=o==c['cause']
    return g/len(cs),r/max(g,1),s/n
if __name__=='__main__':
    dev,te=prep(('m1',)),prep(('m2',));print('定标准用',len(dev),'检验用',len(te));res=[]
    for a,b,m,pen in itertools.product((.25,.5,1,1.5,2,3),(1,2,3,4),('min','mean'),(0,2,30)):
        g,r,s=met(dev,lambda c:graded(c,a,b,m,pen))
        if s<=.05 and r>=.75:res.append((g,r,s,a,b,m,pen))
    res.sort(reverse=True);print(*res[:4],sep='\n');g,r,s,a,b,m,pen=res[0]
    json.dump([a,b,m,pen],open('test/graded_param.json','w'))
    table('检验集 首选标准',te,lambda c:rerun(c,lambda x:x['k']));table('检验集 分级标准',te,lambda c:graded(c,a,b,m,pen));table('检验集 规则基线',te,rule)
    table('全部 分级标准(参考)',dev+te,lambda c:graded(c,a,b,m,pen))
    d1=[(v[1]['k'],v[2]['k']) for c in dev+te for v in [c['v']] if len(v)>2 and v[1]['n']=='def:del' and v[2]['n']=='def:clean'];print('抹不抹摸切痕迹，首选不同的比例',np.mean([x!=y for x,y in d1]),len(d1))
