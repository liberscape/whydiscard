import json,collections,sys,numpy as np
N={'R':'不看立直','D':'不算宝牌','V':'不看场上已见牌','O':'过度弃和','X':'随机手滑'};G={'R':'def','D':'dora','V':'vis','O':'over'}
K=json.load(open('test/blind_key.json'));P=[l.split() for l in open('test/blind_pred.txt')];D=[json.load(open(f'test/t{i}.json'))['cases'] for i in (1,2)]
def run(name,top):
    res=collections.Counter();out=[]
    for (i,a,b),q in zip(P,K):
        c=D[q['f']][q['j']];v=collections.defaultdict(list)
        for x in c['v'][1:]:v[x['n'].split(':')[0]].append(top(q['f'],x)==c['ts'])
        dg=c['dg'];
        if not dg or dg[0]<=dg[1]:v.pop('def',None)
        if not dg or dg[0]>=dg[1]:v.pop('over',None)
        sup=lambda h:len(v.get(h,[]))>=2 and all(v[h])
        ans=None
        for g in (a,b):
            if g!='X' and sup(G[g]):ans=g;break
        auto=[h for h in G.values() if sup(h)]
        if ans is None and not auto and a=='X':ans='X'
        res['重跑支持/不矛盾,给结论']+=ans is not None;res['其中正确']+=ans is not None and N[ans]==c['cause'];res['LLM猜对但重跑没支持']+=ans is None and N[a]==c['cause'];res['LLM猜错且被重跑拦下']+=ans is None and N[a]!=c['cause'];res['LLM猜错被重跑纠正']+=ans is not None and ans!=a and N[ans]==c['cause'];res['LLM猜错没拦住']+=ans is not None and N[ans]!=c['cause']
        out.append((i,N[a],c['cause'],ans and N[ans],dg and [round(x,1) for x in dg]))
    print('==',name,dict(res));return out
if __name__=='__main__':
    for o in run('引擎本身当裁判',lambda f,x:x['k']):print(*o)
