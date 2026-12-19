# 重跑到底有没有用：规则基线 vs 重跑 vs 规则+重跑；错因均衡的测试集
import json,collections,numpy as np,sys
HY={'def':'不看立直','dora':'不算宝牌','vis':'不看场上已见牌','over':'过度弃和'};X='随机手滑';CA=list(HY.values())+[X]
dora_of=None
def sup(c,top,need=None):
    v=collections.defaultdict(list)
    for x in c['v'][1:]:v[x['n'].split(':')[0]].append(top(x)==c['ts'])
    dg=c['dg']
    if not dg or dg[0]<=dg[1]:v.pop('def',None)
    if not dg or dg[0]>=dg[1]:v.pop('over',None)
    return [h for h in HY if len(v.get(h,[]))>=2 and all(v[h])]
def rule(c):
    dg=c['dg']
    if dg and dg[0]>dg[1]:return HY['def']
    if dg and dg[0]<dg[1]:return HY['over']
    return HY['dora'] if c.get('isdora') else HY['vis']
def rerun(c,top):
    s=sup(c,top)
    if not s:return None
    for h in ('def','dora','vis','over'):   # 改动小的优先
        if h in s:return HY[h]
def table(name,cases,f):
    a=collections.Counter();n=collections.Counter()
    for c in cases:
        r=f(c);n[c['cause']]+=1;a[c['cause'],'给']+=r is not None;a[c['cause'],'对']+=r==c['cause']
    G=sum(a[k,'给'] for k in CA);R=sum(a[k,'对'] for k in CA);N=sum(n.values())
    print(f"{name}: 给结论 {G/N:.0%}，其中对 {R/max(G,1):.0%} | 各错因召回 "+' '.join(f"{k}{a[k,'对']/max(n[k],1):.0%}" for k in HY.values())+f" | 把手滑说成有原因 {a[X,'给']/max(n[X],1):.0%}  (n={N})");return G/N,R/max(G,1)
if __name__=='__main__':
    for i in (1,2):pass
    cs=sum([json.load(open(f'test/t{i}.json'))['cases'] for i in (1,2)],[])
    table('规则基线(不重跑)',cs,rule);table('只重跑',cs,lambda c:rerun(c,lambda x:x['k']))
    table('宽松重跑(首选一变就算)',cs,lambda c:(lambda ch:HY[ch[0]] if ch else None)([h for h in HY if any(x['k']!=c['tj'] for x in c['v'][1:] if x['n'].split(':')[0]==h)]))
