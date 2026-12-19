import json,numpy as np,collections,sys
from value import *
def L(i,ms):
    z=np.load(f'test/t{i}.npz');P={m:z[m].astype(np.float32) for m in z.files if m in ms};d=json.load(open(f'test/t{i}.json'));return d,P
def main(ms):
    out={}
    D=[L(i,ms) for i in (1,2)]
    for m in ms+(['vote'] if len(ms)>1 else []):
        for mode in ('raw','sym'):
            def pr(P):
                q=[P[k][0] if mode=='raw' else P[k].mean(0) for k in (ms if m=='vote' else [m])];return np.mean(q,0)
            T=[pr(P) for _,P in D];top=[t.argmax(1) for t in T]
            sig=[(s,top[k]) for k,(d,_) in enumerate(D) for s in d['sig']]
            g=lambda f,S:np.mean([f(s,t) for s,t in S])
            R=[x for x in sig if x[0]['rz']];N=[x for x in sig if not x[0]['rz']]
            print(f'\n### {m} {mode}: 与引擎一致 立直中{g(lambda s,t:t[s["v"][0]["x"]]==s["lab"],R):.3f} 无立直{g(lambda s,t:t[s["v"][0]["x"]]==s["lab"],N):.3f}')
            for nm,S in(('立直中',R),('无立直',N)):
                line=[]
                for e in ('del_riichi','del_riichi_clean','no_dora','flat_points','my_last','tedashi_flip'):
                    a=[(t[v['x']]!=t[s['v'][0]['x']],t[v['x']]==v['k']) for s,t in S for v in s['v'] if v['n']==e]
                    if a:line.append(f'{e}: 变{np.mean([x[0] for x in a]):.3f} 保真{np.mean([x[1] for x in a]):.3f}')
                print(' ',nm,' | '.join(line))
                if mode=='raw' and m!='vote':
                    fl=[];
                    for k,(d,P) in enumerate(D):
                        for s in d['sig']:
                            if s['rz']==(nm=='立直中'):
                                x=s['v'][0]['x'];fl+=[P[m][0][x].argmax()!=P[m][q][x].argmax() for q in range(1,6)]
                    print('   花色对调改变首选(噪声):%.3f'%np.mean(fl))
            # 归因
            cs=[]
            for k,(d,_) in enumerate(D):
                for c in d['cases']:
                    x=c['v'][0]['x'];t=T[k]
                    if top[k][x]==c['tj'] and t[x,c['ts']]<.1 and t[x,c['tj']]>.5:
                        cs.append({**c,'v':[{'n':v['n'],'k':int(top[k][v['x']])} for v in c['v']]})
            print('  被认出是明显失误:',len(cs),'/2000')
            table('  规则基线',cs,rule);out[m,mode]=table('  严格重跑',cs,lambda c:rerun(c,lambda x:x['k']))
            table('  宽松重跑',cs,lambda c:(lambda ch:HY[ch[0]] if ch else None)([h for h in HY if any(x['k']!=c['tj'] for x in c['v'][1:] if x['n'].split(':')[0]==h)]))
    return out
if __name__=='__main__':main(sys.argv[1:])
