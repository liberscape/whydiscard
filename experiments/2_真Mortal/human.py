import subprocess
from run_mortal import *
from an_mortal import soft
from coach import *
rd=lambda f:[json.loads(l) for l in open(f)]
src=json.load(open('test/human.json'));Q,R,b=scan(rd('test/human.mj'));tp,tq=tops(Q,R);p=soft(tq);keep=[]
ag=np.mean([tp[i]==c['ts'] for i,c in enumerate(src)])
for x,c in enumerate(src):
    if tp[x]!=c['ts'] and p[x,c['ts']]<.1 and p[x].max()>.5:keep.append({**c,'tj':int(tp[x]),'g0':float(max(-30,tq[x,c['ts']]-tq[x].max())),'ptop':float(p[x].max())})
json.dump(keep,open('test/human_k.json','w'));print('决策',len(src),'与Mortal一致 %.1f%%'%(100*ag),'明显失误',len(keep),'其中立直中',sum(c['rz'] for c in keep));print(subprocess.run(['node','human1.js','2'],capture_output=True,text=True))
s=open('calc.js').read()
a=s.index('const f=t=>');e=s.index(' fs.writeFileSync')
open('calc_h.js','w').write("const C=require('./core'),{M}=C,fs=require('fs');const R=require('./tenhou').load('/path/to/src_reviewer/convlog/tests/testdata').filter(r=>!r.err);const cs=JSON.parse(fs.readFileSync('test/human_v.json'));for(const c of cs){const v=C.view(R[c.ri].ev,c.l,c.i-1);const p=C.seatPlayer(M.Player,v,c.l);const cnt=C.seenCount(v,c.l);const B=p.shoupai._bingpai;const dora=new Set(p.shan.baopai.map(b=>C.idx(M.Shan.zhenbaopai(b))));"+s[a:e]+"fs.writeFileSync('test/human_v.json',JSON.stringify(cs));")
r=subprocess.run(['node','calc_h.js'],capture_output=True,text=True);print(r.stderr[:500])
cs=json.load(open('test/human_v.json'));Q,R,b=scan(rd('test/human_v.mj'));tp,tq=tops(Q,R);print('引擎拒绝',len(b),'/',len(tp))
for c in cs:
    for v in c['v']:x=v['x'];v['k']=int(tp[x]);v['gap']=float(max(-30,tq[x,c['ts']]-tq[x].max()))
import os;json.dump(cs,open('big/human_done.json','w'))
cs=ld(('human',));co=collections.Counter((c['rz'],coach(c) or '—',strict(c) or '—') for c in cs);[print(k,v) for k,v in co.most_common()]
print('规则给结论',np.mean([coach(c) is not None for c in cs]),'重跑给结论',np.mean([strict(c) is not None for c in cs]),'改点数后AI改选玩家那张',np.mean([any(v['k']==c['ts'] for v in c['v'] if v['n'].startswith('pts')) for c in cs]))
for c in cs:
    if strict(c) and c['rz']:print('\n',c['f'],c['disp'],'\n'+c['txt'],'\nMortal',TILE[c['tj']],'玩家',TILE[c['ts']],'差距',round(c['g0'],2),'把握',round(c['ptop'],2),'规则',coach(c),'重跑',c['S'],[(v['n'],TILE[v['k']],round(v['gap'],1)) for v in c['v']])
