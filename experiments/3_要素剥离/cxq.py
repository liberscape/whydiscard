from run_mortal import *
def V(q,c):  # 推进侧最高 - 安全侧最高；立直动作算推进
    t=tile_q(q[None])[0];return float(max(max(t[c['push']]),q[37]))-float(max(t[c['safe']]))
def mapc(c,mp):
    f=lambda t:t if t>=27 else TILE.index(TILE[t][0]+mp.get(TILE[t][1],TILE[t][1]));return {'push':[f(t) for t in c['push']],'safe':[f(t) for t in c['safe']]}
