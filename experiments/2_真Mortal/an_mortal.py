import json,numpy as np,collections
from value import *
from run_mortal import tops,SW
def load(a):
    d=json.load(open(f'test/{a}.json'));z=np.load(f'test/{a}_mortal.npz');tp,tq=tops(z['Q'],z['R']);return d,z,tp,tq
def soft(t):
    t=np.where(np.isfinite(t),t,-1e9);e=np.exp(t-t.max(1,keepdims=True));return e/e.sum(1,keepdims=True)
def signal():
    for nm,rz in(('有人立直',True),('无人立直',False)):
        c=collections.defaultdict(list);sw=collections.defaultdict(list);ag=[];hi=collections.defaultdict(list)
        for a in('m1','m2'):
            d,z,tp,tq=load(a);p=soft(tq)
            for i,s in enumerate(d['sig']):
                if s['rz']!=rz:continue
                x=s['v'][0]['x'];ag.append(tp[x]==s['lab']);conf=p[x].max()>.7
                for k in SW:
                    b=z['sw_'+k][i]!=tp[x];sw[k].append(b);conf and hi['swap'].append(b)
                for v in s['v'][1:]:b=tp[v['x']]!=tp[x];c[v['n']].append(b);conf and hi[v['n']].append(b)
        print(f'\n{nm} n={len(ag)} 与電脳麻将一致 {np.mean(ag):.3f}');print('  花色对调:',{k:round(float(np.mean(v)),3) for k,v in sw.items()},'平均 %.3f'%np.mean(sum(sw.values(),[])))
        print('  改动:',{k:round(float(np.mean(v)),3) for k,v in c.items()});print('  只看AI很有把握的局面:',{k:(round(float(np.mean(v)),3),len(v)) for k,v in hi.items()})
def cases(th=(.1,.5),names=('m1','m2')):
    out=[]
    for a in names:
        d,z,tp,tq=load(a);p=soft(tq)
        for c in d['cases']:
            x=c['v'][0]['x']
            if tp[x]==c['tj'] and p[x,c['ts']]<th[0] and p[x,c['tj']]>th[1]:out.append({**c,'f':a,'gap':float(tq[x,c['tj']]-tq[x,c['ts']]),'v':[{'n':v['n'],'k':int(tp[v['x']]),'x':v['x']} for v in c['v']]})
    return out
if __name__=='__main__':
    signal();cs=cases();print('\n被 Mortal 认出是明显失误',len(cs),'/2000',collections.Counter(c['cause'] for c in cs))
    table('规则基线',cs,rule);table('宽松重跑',cs,lambda c:(lambda ch:HY[ch[0]] if ch else None)([h for h in HY if any(x['k']!=c['tj'] for x in c['v'][1:] if x['n'].split(':')[0]==h)]))
    table('严格重跑',cs,lambda c:rerun(c,lambda x:x['k']))
    M=collections.defaultdict(collections.Counter)
    for c in cs:M[c['cause']][rerun(c,lambda x:x['k'])]+=1
    for k in M:print('  真因',k,dict(M[k]))
    for h in('def:del','def:clean','def:genbutsu'):
        q=[v['k']==c['ts'] for c in cs if c['cause']=='不看立直' for v in c['v'] if v['n']==h];print('  不看立直:',h,'变成玩家那张',round(np.mean(q),3),len(q))
