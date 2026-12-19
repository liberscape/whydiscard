# python3 score.py cases_prefix model.pkl... -> prefix.npz: 每个样本的原始概率与六种花色排列平均概率
import sys,numpy as np,jax,jax.numpy as jnp
from net import *
pre=sys.argv[1];ms=sys.argv[2:]
x=np.fromfile(pre+'.x',np.uint8).reshape(-1,75,34);LEG=71
f=jax.jit(lambda P,x:jax.nn.softmax(apply(P,(y:=jnp.transpose(x,(0,2,1)).astype(jnp.float32)/200),y[...,LEG]>0)))
out={}
for m in ms:
    P=load(m);R=[]
    for p in PERM:
        cp=colperm(p);inv=np.argsort(cp);o=np.concatenate([np.asarray(f(P,jnp.asarray(x[i:i+512][:,:,cp]))) for i in range(0,len(x),512)]);R.append(o[:,inv])
    R=np.stack(R);out[m.split('/')[-1][:-4]]=R.astype(np.float16)
np.savez(pre+'.npz',**out);print('scored',len(x),list(out))
