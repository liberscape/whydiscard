import sys,json,numpy as np,collections
HY={'def':'不看立直','dora':'不算宝牌','vis':'不看场上已见牌','over':'过度弃和'}
def decide(votes,strict=True):
    """votes: {hyp:[bool,...]} 同一假设的所有改法都让玩家那张成为首选才算支持"""
    s=[h for h,v in votes.items() if len(v)>=2 and (all(v) if strict else sum(v)*2>len(v))]
    return s
def evaluate(cases,top,ok=lambda c:True,need=lambda c:True):
    T=collections.defaultdict(collections.Counter);L=collections.defaultdict(collections.Counter);rows=[]
    for c in cases:
        if not ok(c):T[c['cause']]['裁判没认出是失误']+=1;continue
        vt=collections.defaultdict(list);ch=collections.defaultdict(list)
        for v in c['v'][1:]:
            h=v['n'].split(':')[0]
            if h=='ov0':continue
            t=top(c,v);vt[h].append(t==c['ts']);ch[h].append(t!=c['tj'])
        pl=vt.pop('pl',[]);pc=ch.pop('pl',[])
        dg=c.get('dg')
        if not dg or dg[0]<=dg[1]:vt.pop('def',None)
        if not dg or dg[0]>=dg[1]:vt.pop('over',None)
        s=decide(vt);tr=c['cause']
        key='对' if len(s)==1 and HY[s[0]]==tr else '多个假设都成立' if len(s)>1 else '不下结论' if not s else '错'
        if len(s)>1 and tr in [HY[h] for h in s]:key='多个成立(含真因)'
        T[tr][key]+=1
        L[tr]['宽松:至少一个假设“成立”']+=any(any(x) for x in ch.values());L[tr]['n']+=1
        L[tr]['严格:至少一个']+=len(s)>0;L[tr]['安慰剂改变首选']+=any(pc);L[tr]['安慰剂正好变成玩家那张']+=any(pl)
        rows.append((tr,s))
    return T,L,rows
def show(name,T,L):
    print('==',name)
    for k in T:
        n=sum(T[k].values())-T[k]['裁判没认出是失误'];print('  %s n=%d'%(k,n),{a:(b,round(b/max(n,1),2)) for a,b in T[k].items() if a!='裁判没认出是失误'},'| 宽松 %.2f 严格 %.2f 安慰剂变 %.2f 中 %.2f'%tuple(L[k][x]/max(1,L[k]['n']) for x in ['宽松:至少一个假设“成立”','严格:至少一个','安慰剂改变首选','安慰剂正好变成玩家那张']))
if __name__=='__main__':
    d=json.load(open(sys.argv[1]+'.json'))
    for rz in (True,False):
        S=[s for s in d['sig'] if s['rz']==rz];c=collections.Counter();n=collections.Counter()
        for s in S:
            for v in s['v'][1:]:n[v['n']]+=1;c[v['n']]+=v['k']!=s['lab']
        print('立直中' if rz else '无立直','引擎自身首选改变率',{k:round(c[k]/n[k],3) for k in n},len(S))
    show('引擎本身当裁判',*evaluate(d['cases'],lambda c,v:v['k'])[:2])
