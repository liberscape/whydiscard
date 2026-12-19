# 不依赖 torch、不执行代码地读取 .pth：只允许白名单里的几个类型
import zipfile,pickle,collections,numpy as np
DT={'FloatStorage':np.float32,'HalfStorage':np.float16,'DoubleStorage':np.float64,'LongStorage':np.int64,'IntStorage':np.int32,'BoolStorage':np.bool_,'ByteStorage':np.uint8}
class Sto:
    def __init__(s,n):s.n=n
def rebuild(st,off,size,stride,*a):
    d=st;n=int(np.prod(size)) if size else 1
    if not size:return d[off:off+1].reshape(())
    return np.lib.stride_tricks.as_strided(d[off:],size,[x*d.itemsize for x in stride]).copy()
def load(f):
    with zipfile.ZipFile(f) as z:return _load(z)          # 读完就关，免得占着文件、移动不了
def _load(z):
    root=[n for n in z.namelist() if n.endswith('data.pkl')][0];pre=root[:-8]
    class U(pickle.Unpickler):
        def find_class(s,m,n):
            if m=='torch._utils' and n in('_rebuild_tensor_v2','_rebuild_parameter'):return rebuild if n=='_rebuild_tensor_v2' else (lambda d,*a:d)
            if m=='collections' and n=='OrderedDict':return collections.OrderedDict
            if m=='torch' and n in DT:return Sto(n)
            if m=='torch' and n=='device':return lambda *a:a
            if m=='torch.serialization' and n=='_get_layout':return lambda *a:a
            raise pickle.UnpicklingError(f'不在白名单: {m}.{n}')
        def persistent_load(s,p):
            _,t,k,loc,n=p;return np.frombuffer(z.read(pre+'data/'+k),DT[t.n])[:n]
    return U(z.open(root)).load()
