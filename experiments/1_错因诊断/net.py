import jax,jax.numpy as jnp,numpy as np,pickle
W,B=72,4
def init(key,C):
    ks=iter(jax.random.split(key,200));P={}
    def conv(i,o,k,s=1.):return {'w':jax.random.normal(next(ks),(k,i,o))*np.sqrt(2/(k*i))*s,'b':jnp.zeros(o)}
    P['stem']=conv(C,W,3)
    for b in range(B):P[f'a{b}']=conv(W,W,3);P[f'b{b}']=conv(W,W,3,.3);P[f's{b}']={'w1':jax.random.normal(next(ks),(2*W,W//2))*.1,'b1':jnp.zeros(W//2),'w2':jnp.zeros((W//2,2*W)),'b2':jnp.zeros(2*W)}
    P['h']=conv(W,W,1);P['o']=conv(W,1,1,.1);return P
def cv(p,x):
    if p['w'].shape[0]==3:
        z=jnp.zeros_like(x[:,:1]);x=jnp.concatenate([jnp.concatenate([z,x[:,:-1]],1),x,jnp.concatenate([x[:,1:],z],1)],-1)
    n=x.shape;return (x.reshape(-1,n[-1])@p['w'].reshape(-1,p['w'].shape[-1])).reshape(n[0],n[1],-1)+p['b']
def apply(P,x,leg):
    h=cv(P['stem'],x)
    for b in range(B):
        r=cv(P[f'b{b}'],jax.nn.relu(cv(P[f'a{b}'],jax.nn.relu(h))));s=P[f's{b}']
        g=jnp.concatenate([r.mean(1),r.max(1)],-1);g=jax.nn.relu(g@s['w1']+s['b1'])@s['w2']+s['b2'];m,a=jnp.split(g,2,-1)
        h=h+r*jax.nn.sigmoid(m+1)[:,None]+a[:,None]
    l=cv(P['o'],jax.nn.relu(cv(P['h'],jax.nn.relu(h))))[...,0];return jnp.where(leg,l,-1e9)
def load(f):return pickle.load(open(f,'rb'))
PERM=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]]
def colperm(p):  # 新列 j 取自旧列
    return np.concatenate([np.arange(9)+9*s for s in p]+[np.arange(27,34)])
