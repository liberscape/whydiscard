from cxq import *
tr=json.load(open('cx/t.json'));Q,_,_=scan([json.loads(l) for l in open('cx/t.mj')]);te=json.load(open('cx/b_x.json'));rows=[]
for c in tr:
    a=V(Q[c['all'][0]],c)
    for f,x in zip(c['F'],c['all'][1:]):
        b=V(Q[x],c)
        if np.isfinite(a+b):rows.append((f,c['x'],a,a-b))
for c in te:
    for i,f in enumerate(c['F']):rows.append((f,c['x'],c['V'][0],c['V'][0]-c['V'][1<<i]))
print('总行',len(rows))
def show(n,S):
    e=np.array([r[3] for r in S]);v=np.array([r[2] for r in S]);print(f"{n}: n={len(e)} 平均{e.mean():+.2f} | 明显支持推(>0.5) {np.mean(e>.5):.0%} 基本无影响(|.|<=0.5) {np.mean(abs(e)<=.5):.0%} 明显支持守(<-0.5) {np.mean(e<-.5):.0%} | 真正改变推/守结论 {np.mean((v>0)!=(v-e>0)):.0%}")
P=[r for r in rows if r[0]=='点数']
late=lambda r:r[1][6]>=1 and r[1][7]>=2
for k in range(4):
    show(f'{k+1}位 全部',[r for r in P if r[1][0]==k]);show(f'{k+1}位 南3以后',[r for r in P if r[1][0]==k and late(r)])
T=[r for r in P if r[1][0]==2 and late(r)]
for lo,hi in((0,4000),(4000,8000),(8000,12000),(12000,99999)):
    s=[r for r in T if lo<=r[1][2]<hi]
    if len(s)>15:show(f'  南3后三位, 离二位{lo}-{hi}',s)
for lo,hi in((0,4000),(4000,8000),(8000,16000),(16000,99999)):
    s=[r for r in T if lo<=r[1][3]<hi]
    if len(s)>15:show(f'  南3后三位, 领先四位{lo}-{hi}',s)
show('亲家“该多攻”',[r for r in rows if r[0]=='自己是亲']);show('有宝牌“该多攻”',[r for r in rows if r[0]=='宝牌'])
