import sys,time,glob,numpy as np,jax,jax.numpy as jnp,optax,pickle
from net import *
out,seed,aug,epochs,files=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),float(sys.argv[4]),sys.argv[5:]
Y=[];X=[]
for f in files:
    y=np.fromfile(f+'.y',np.uint8).reshape(-1,2);x=np.memmap(f+'.x',np.uint8,'r').reshape(len(y),-1,34);X.append(x);Y.append(y)
C=X[0].shape[1];n=[len(y) for y in Y];off=np.cumsum([0]+n);N=off[-1];Yc=np.concatenate(Y);print('N',N,'C',C,flush=True)
LEG=C-4
def get(ix):
    ix=np.sort(ix);o=np.empty((len(ix),C,34),np.uint8)
    for k in range(len(X)):
        m=(ix>=off[k])&(ix<off[k+1]);o[m]=X[k][ix[m]-off[k]]
    return o,Yc[ix,0].astype(np.int32)
rng=np.random.default_rng(seed);P=init(jax.random.PRNGKey(seed),C);BS=256;steps=int(N*epochs/BS)
opt=optax.chain(optax.clip_by_global_norm(1.),optax.adamw(optax.warmup_cosine_decay_schedule(1e-4,2.5e-3,200,steps,2e-5),weight_decay=1e-3));S=opt.init(P)
@jax.jit
def step(P,S,x,y):
    x=jnp.transpose(x,(0,2,1)).astype(jnp.float32)/200
    def L(P):
        l=apply(P,x,x[...,LEG]>0);return optax.softmax_cross_entropy_with_integer_labels(l,y).mean(),(l.argmax(-1)==y).mean()
    (a,b),g=jax.value_and_grad(L,has_aux=True)(P);u,S=opt.update(g,S,P);return optax.apply_updates(P,u),S,a,b
t=time.time();ls=[];order=rng.permutation(N);c=0
for i in range(steps):
    if c+BS>N:order=rng.permutation(N);c=0
    x,y=get(order[c:c+BS]);c+=BS
    if aug:
        p=PERM[rng.integers(6)];cp=colperm(p);x=x[:,:,cp];inv=np.argsort(cp);y=inv[y]
    P,S,a,b=step(P,S,x,y);ls.append((float(a),float(b)))
    if i%200==199:m=np.mean(ls[-200:],0);print(i+1,steps,'loss %.3f acc %.3f %.0fs'%(m[0],m[1],time.time()-t),flush=True)
pickle.dump(jax.tree.map(np.asarray,P),open(out,'wb'))
