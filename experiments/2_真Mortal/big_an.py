import itertools,math
from graded import *
def ld(ts):
    cs=[]
    for t in ts:cs+=json.load(open(f'big/{t}_done.json'))
    for c in cs:
        H=collections.defaultdict(list);K=collections.defaultdict(list)
        for v in c['v']:h=v['n'].split(':')[0];H[h].append(v['gap']);K[h].append(v['k']==c['ts'])
        c['ted']=H.get('ted');c['pts']=H.get('pts');c['chg']={h:any(v['k']!=c['tj'] for v in c['v'] if v['n'].startswith(h)) for h in HY}
        dg=c['dg']
        if not dg or dg[0]<=dg[1]:H.pop('def',None);K.pop('def',None)
        if not dg or dg[0]>=dg[1]:H.pop('over',None);K.pop('over',None)
        need=lambda h:1 if h=='def' else 2
        c['H']={h:H[h] for h in HY if len(H.get(h,[]))>=need(h)};c['S']=[h for h in HY if len(K.get(h,[]))>=need(h) and all(K[h])]
    return cs
strict=lambda c:HY[c['S'][0]] if c['S'] else None
loose=lambda c:(lambda s:HY[s[0]] if s else None)([h for h in HY if c['chg'][h]])
def ci(k,n):p=k/n;return f'{p:.1%}±{1.96*math.sqrt(p*(1-p)/n):.1%}'
def rep(n,cs,f):
    o=[(c['cause'],f(c)) for c in cs];g=[x for x in o if x[1]];s=[x for x in o if x[0]==X];print(f"{n}: 给结论 {ci(len(g),len(o))} 其中对 {ci(sum(a==b for a,b in g),len(g)) if g else '-'} 手滑误报 {ci(sum(x[1] is not None for x in s),len(s))} | 召回",{h:f"{sum(a==b for a,b in o if a==h)/max(1,sum(a==h for a,_ in o)):.0%}" for h in HY.values()},f'n={len(o)}')
if __name__=='__main__':
    dev,te=ld(('d1','d2')),ld(('e1','e2'));res=[]
    for a,b,m,pen in itertools.product((.25,.5,1,1.5,2,3),(1,2,3,4,5),('min','mean'),(0,1,2,30)):
        g,r,s=met(dev,lambda c:graded(c,a,b,m,pen));res.append((g,r,s,a,b,m,pen))
    ok=sorted([x for x in res if x[2]<=.05 and x[1]>=.75],reverse=True);print('候选',ok[:3]);g,r,s,a,b,m,pen=ok[0];json.dump([a,b,m,pen],open('test/graded_param.json','w'));G=lambda c:graded(c,a,b,m,pen)
    print('检验集各错因',collections.Counter(c['cause'] for c in te));rep('规则基线',te,rule);rep('宽松',te,loose);rep('严格(变首选)',te,strict);rep('分级',te,G)
    for q in(.7,.9):rep(f' 分级,AI把握>{q}',[c for c in te if c['ptop']>q],G)
    rep(' 分级,只看有人立直',[c for c in te if c['rz']],G);rep(' 分级,只看无人立直',[c for c in te if not c['rz']],G)
    M=collections.defaultdict(collections.Counter)
    for c in te:M[c['cause']][G(c) or '—']+=1
    for k in M:print('  真因',k,dict(M[k]))
    print(' 手切摸切翻转也满足分级标准的比例(无关改动):',ci(sum(c['ted'] is not None and c['ted'][0]>=-a and c['ted'][0]-c['g0']>=b for c in te),sum(c['ted'] is not None for c in te)))
    # 不同严格度的取舍
    print('取舍曲线(检验集)');
    for lim in(.01,.02,.03,.05,.08):
        k=sorted([x for x in res if x[2]<=lim],reverse=True)[0];y=met(te,lambda c:graded(c,*k[3:]));print('  定标准时误报上限',lim,'→ 检验: 覆盖 %.0f%% 正确 %.0f%% 误报 %.1f%%'%(100*y[0],100*y[1],100*y[2]),k[3:])
