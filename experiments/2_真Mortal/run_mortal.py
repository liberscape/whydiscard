import json,sys,time
from mortal_jax import *
W=weights();err={}
def scan(js,bs=64):  # 返回 q(46) 与立直后的牌张选择
    n=len(js);Q=np.full((n,46),-np.inf,np.float32);R=np.full((n,34),-np.inf,np.float32);bad=[]
    def batch(items):
        x=np.zeros((bs,1012,34),np.float32);m=np.ones((bs,46),bool)
        for t,(a,b) in enumerate(items):x[t]=a;m[t]=b
        return np.asarray(fwd(W,jnp.asarray(x.transpose(0,2,1)),jnp.asarray(m)))[:len(items)]
    buf=[];ix=[]
    def flush(dst,f=lambda z:z):
        if buf:dst[ix]=f(batch(buf))
        buf.clear();ix.clear()
    for i,j in enumerate(js):
        try:buf.append(obs(j));ix.append(i)
        except Exception as e:bad.append(i);k=str(e).split('\n')[0][:60];err[k]=err.get(k,0)+1
        if len(buf)==bs:flush(Q)
    flush(Q)
    for i in np.where((Q.argmax(1)==37)&np.isfinite(Q).any(1))[0]:
        j=js[i];buf.append(obs({'id':j['id'],'ev':j['ev']+[{'type':'reach','actor':j['id']}]}));ix.append(i)
        if len(buf)==bs:flush(R,tile_q)
    flush(R,tile_q);return Q,R,bad
def tops(Q,R):
    t=tile_q(Q);r=Q.argmax(1)==37;return np.where(r,R.argmax(1),t.argmax(1)),t
SW={'mp':{'m':'p','p':'m'},'ms':{'m':'s','s':'m'},'ps':{'p':'s','s':'p'},'cyc1':{'m':'p','p':'s','s':'m'},'cyc2':{'m':'s','s':'p','p':'m'}}
def swap(j,mp):
    g=lambda p:p if p=='?' or p in 'ESWNPFC' else p[0]+mp.get(p[1],p[1])+p[2:]
    def f(e):
        e=dict(e)
        for k in('pai','dora_marker'):
            if k in e:e[k]=g(e[k])
        if 'consumed' in e:e['consumed']=[g(p) for p in e['consumed']]
        if 'tehais' in e:e['tehais']=[[g(p) for p in h] for h in e['tehais']]
        return e
    return {'id':j['id'],'ev':[f(e) for e in j['ev']]}
def unswap(t,mp):  # 换花色后的牌 -> 原牌
    inv={v:k for k,v in mp.items()};s=TILE[t];return t if len(s)==1 else TILE.index(s[0]+inv.get(s[1],s[1]))
if __name__=='__main__':
    for a in sys.argv[1:]:
        t=time.time();js=[json.loads(l) for l in open(f'test/{a}.mj')];Q,R,bad=scan(js);out={'Q':Q,'R':R,'bad':np.array(bad)}
        d=json.load(open(f'test/{a}.json'));o=[s['v'][0]['x'] for s in d['sig']];out['orig']=np.array(o)
        for k,mp in SW.items():
            q,r,_=scan([swap(js[x],mp) for x in o]);tp,_=tops(q,r);out['sw_'+k]=np.array([unswap(x,mp) for x in tp])
        np.savez(f'test/{a}_mortal.npz',**out);print(a,len(js),'引擎拒绝',len(bad),err,'%.0fs'%(time.time()-t),flush=True)
