import sys,subprocess,json,numpy as np
from run_mortal import *
from an_mortal import soft
rd=lambda f:[json.loads(l) for l in open(f)]
def run(tag):
    src=json.load(open(f'big/{tag}.json'));Q,R,b=scan(rd(f'big/{tag}.mj'));tp,tq=tops(Q,R);p=soft(tq);keep=[]
    for x,c in enumerate(src):
        if tp[x]==c['tj'] and p[x,c['ts']]<.1 and p[x,c['tj']]>.5:
            c['g0']=float(max(-30,tq[x,c['ts']]-tq[x].max()));c['ptop']=float(p[x].max());keep.append(c)
    json.dump(keep,open(f'big/{tag}_k.json','w'));inp='data/g101.jsonl' if tag[1]=='1' else 'data/g102.jsonl'
    print(subprocess.run(['node','big2.js',inp,f'big/{tag}_k.json','77',f'big/{tag}_v'],capture_output=True,text=True).stdout.strip(),'/',len(src),flush=True)
    cs=json.load(open(f'big/{tag}_v.json'));Q,R,b=scan(rd(f'big/{tag}_v.mj'));tp,tq=tops(Q,R);print('引擎拒绝',len(b))
    for c in cs:
        for v in c['v']:x=v['x'];v['k']=int(tp[x]);v['gap']=float(max(-30,tq[x,c['ts']]-tq[x].max()))
    json.dump(cs,open(f'big/{tag}_done.json','w'))
for t in sys.argv[1:]:run(t)
