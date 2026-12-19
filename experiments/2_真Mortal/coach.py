from big_an import *
# calc: [向听,真实进张,不看场进张,宝牌,最后一张赤5,靠近宝牌,已见枚数,字牌]x(玩家,AI) + 立直,余牌,危险(玩家),危险(AI)
def coach(c):
    t,a=c['calc'][:8],c['calc'][8:16];rz,_,dt,da=c['calc'][16:20]
    eff=(t[0]<a[0]) or (t[0]==a[0] and t[1]>=a[1]-1)      # 玩家那张牌效不差
    worse=(t[0]>a[0]) or (t[0]==a[0] and t[1]<a[1]-1)
    if rz:
        if dt>da+1 and eff:return HY['def']                # 牌效不亏，但明显更危险
        if dt<=min(da,1) and worse:return HY['over']       # 更安全，但明显亏牌效
    lost=(t[3] or t[4]) and not(a[3] or a[4])
    if lost and t[0]<=a[0] and not(rz and dt<da):return HY['dora']   # 牌效不亏，却切了宝牌/赤牌
    if t[0]==a[0] and t[1]<a[1] and t[2]>=a[2]:return HY['vis']      # 只有在不看场时才说得通
    return None
if __name__=='__main__':
    dev,te=ld(('d1','d2')),ld(('e1','e2'))
    rep('教练规则 定标准集',dev,coach);rep('教练规则 检验集',te,coach);rep('教练规则 检验集(有人立直)',[c for c in te if c['rz']],coach);rep('教练规则 检验集(无人立直)',[c for c in te if not c['rz']],coach);rep('严格重跑 检验集',te,strict)
    rep('两者都用:规则优先,没结论再看重跑',te,lambda c:coach(c) or strict(c))
    # 重跑当复核：规则给出结论后，重跑支持 vs 不支持，正确率差多少
    inv={v:k for k,v in HY.items()}
    for h in HY:
        s=[c for c in te if coach(c)==HY[h] and h in c['H']];cl=[np.mean(c['H'][h])-c['g0'] for c in s];ok=[c['cause']==HY[h] for c in s]
        if len(s)<20:print('  复核',HY[h],'样本太少',len(s));continue
        q=np.median(cl);hi=[o for o,x in zip(ok,cl) if x>q];lo=[o for o,x in zip(ok,cl) if x<=q];print(f'  复核 {HY[h]}: 重跑支持强的一半 对{np.mean(hi):.0%}，支持弱的一半 对{np.mean(lo):.0%} (n={len(s)})')
    # AI 侧问题：没有立直时，AI 还会不会反对玩家这张
    s=[c for c in te if coach(c)==HY['def']];d=[next(v for v in c['v'] if v['n']=='def:del') for c in s if any(v['n']=='def:del' for v in c['v'])];print('规则判“不看立直”的牌里：删立直后差距缩小到原来一半以内',f"{np.mean([v['gap']>=.5*c['g0'] for v,c in zip(d,s)]):.0%}",'AI直接改选玩家那张',f"{np.mean([v['k']==c['ts'] for v,c in zip(d,s)]):.0%}",len(d))
