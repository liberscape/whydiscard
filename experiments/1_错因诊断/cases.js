// node cases.js in.jsonl from to seed out  -> out.json + out.x
const C=require('./core');const {E,M}=C;const S=require('./students');const fs=require('fs');const[,,inp,a,b,seed,out,CAP]=process.argv;
let s=+seed;const R=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296};
const rl=fs.readFileSync(inp,'utf8').split('\n').filter(x=>x).slice(+a,+b);const fx=fs.openSync(out+'.x','w');let nx=0;
const put=(v,l)=>{const{A}=C.featOf(v,l);const u=Buffer.alloc(A.length*34);A.forEach((r,k)=>{for(let j=0;j<34;j++)u[k*34+j]=Math.round(Math.min(1,r[j])*200)});fs.writeSync(fx,u);return nx++};
const cases=[],sig=[];const cnt={};let sc={r:0,n:0};let bad=0,tot=0;
const V=(name,m,l)=>{if(!m)return null;tot++;const w=C.ok(m,l);if(w){bad++;return null}return{n:name,k:C.idx(C.askK(m,l)),x:put(m,l)}};
for(let gi=0;gi<rl.length;gi++){const g=JSON.parse(rl[gi]);let lp=0;
 g.log.forEach((rd,ri)=>{const q=rd[0].qipai;const ps=[0,1,2,3].map(l=>{const p=new M.Player();p.action(C.kaijuMsg((l+q.jushu)%4));return p});
  for(let i=0;i<rd.length;i++){const e=rd[i];
   if(e.dapai){const l=e.dapai.l,p=ps[l];if(!p.shoupai.lizhi&&p.get_dapai(p.shoupai).length>1){const lab=C.idx(g.labels[lp++][1]);const v=C.view(rd,l,i-1);const rz=C.riichiSeats(v,l).length>0;
     // --- 信号/噪声样本
     const want=rz?R()<.35&&sc.r<1500:R()<.03&&sc.n<1000;
     if(want){rz?sc.r++:sc.n++;const vs=[V('orig',v,l),V('del_riichi',E.del_riichi(v,l),l),V('del_riichi_clean',E.del_riichi_clean(v,l,R),l),V('no_dora',E.no_dora(v,l,R),l),V('flat_points',E.flat_points(v,l),l),V('my_last',E.my_last(v,l),l),V('tedashi_flip',E.tedashi_flip(v,l),l)].filter(x=>x);sig.push({rz,lab,g:gi,r:ri,i,l,v:vs})}
     // --- 错因已知的失误
     if(R()<(rz?.5:.12)){const opts=[...new Set(p.get_dapai(p.shoupai).map(C.idx))].filter(t=>t!=lab);const cand=[];for(const[n,Cls]of Object.entries(S.LIST)){if((cnt[n]||0)>=+CAP)continue;if(!rz&&(n=='不看立直'||n=='过度弃和'))continue;const t=S.ask(Cls,v,l);if(t!=lab)cand.push([n,t])}
      if((cnt['随机手滑']||0)<+CAP&&R()<.12&&opts.length)cand.push(['随机手滑',opts[R()*opts.length|0]]);
      for(const[n,t]of cand){cnt[n]=(cnt[n]||0)+1;
       const pl=C.seatPlayer(M.Player,v,l);const sp=pl.shoupai.clone();const ds=pl.get_dapai(sp).find(x=>C.idx(x)==t);const after=sp.dapai(ds.slice(0,2));const acc=new Set((M.Util.tingpai(after)||[]).map(C.idx));
       const vs=[V('orig',v,l),V('def:del',E.del_riichi(v,l),l),V('def:clean',E.del_riichi_clean(v,l,R),l),V('def:genbutsu',E.genbutsu(v,l,t),l),
        V('dora:1',E.no_dora(v,l,R),l),V('dora:2',E.no_dora(v,l,R),l),V('dora:3',E.no_dora(v,l,R),l),V('vis:1',E.unsee(v,l,acc,R),l),V('vis:2',E.unsee(v,l,acc,R),l),
        V('over:1',E.worse(v,l,t,R),l),V('over:2',E.worse(v,l,t,R),l),V('ov0:1',E.unsafe(v,l,lab,R),l),V('ov0:2',E.unsafe(v,l,lab,R),l),V('pl:flat',E.flat_points(v,l),l),V('pl:last',E.my_last(v,l),l),V('pl:ted',E.tedashi_flip(v,l),l)].filter(x=>x);
       const kp=C.seatPlayer(C.K,v,l);const wx=kp._suanpai.suan_weixian_all(kp.shoupai._bingpai);const dg=wx?[wx(C.tile(t)),wx(C.tile(lab))]:null;cases.push({dg,cause:n,ts:t,tj:lab,rz,g:gi,r:ri,i,l,v:vs})}}}}
   for(let l=0;l<4;l++){const m=C.clone(e);if(m.qipai)m.qipai.shoupai=m.qipai.shoupai.map((s,k)=>k==l?s:'');if(m.zimo&&m.zimo.l!=l)m.zimo.p='';if(m.gangzimo&&m.gangzimo.l!=l)m.gangzimo.p='';if(!m.hule&&!m.pingju)ps[l].action(m)}}})}
fs.writeFileSync(out+'.json',JSON.stringify({sig,cases}));console.log(out,'sig',sc,'cases',cnt,'改后牌谱',tot,'不合法',bad,'x',nx);
