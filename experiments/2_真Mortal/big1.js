// 第一阶段：只出原始局面
const C=require('./core'),{M}=C,S=require('./students'),{toMjai}=require('./mjai'),fs=require('fs');const[,,inp,a,b,seed,out,CAP]=process.argv;
let s=+seed;const R=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296};
const rl=fs.readFileSync(inp,'utf8').split('\n').filter(x=>x).slice(+a,+b);const cases=[],cnt={};const fx=fs.openSync(out+'.mj','w');
for(let gi=0;gi<rl.length;gi++){const g=JSON.parse(rl[gi]);let lp=0;g.log.forEach((rd,ri)=>{const q=rd[0].qipai;const ps=[0,1,2,3].map(l=>{const p=new M.Player();p.action(C.kaijuMsg((l+q.jushu)%4));return p});
 for(let i=0;i<rd.length;i++){const e=rd[i];if(e.dapai){const l=e.dapai.l,p=ps[l];if(!p.shoupai.lizhi&&p.get_dapai(p.shoupai).length>1){const lab=C.idx(g.labels[lp++][1]);const rz=p.model.he.some((h,k)=>k!=l&&h._pai.some(x=>/\*/.test(x)));
   if(R()<(rz?.16:.05)){const v=C.view(rd,l,i-1);const opts=[...new Set(p.get_dapai(p.shoupai).map(C.idx))].filter(t=>t!=lab);const cand=[];for(const[n,Cls]of Object.entries(S.LIST)){if((cnt[n]||0)>=+CAP)continue;if(!rz&&(n=='不看立直'||n=='过度弃和'))continue;const t=S.ask(Cls,v,l);if(t!=lab)cand.push([n,t])}
    if((cnt['随机手滑']||0)<+CAP&&R()<.12&&opts.length)cand.push(['随机手滑',opts[R()*opts.length|0]]);
    if(cand.length){const kp=C.seatPlayer(C.K,v,l),wx=kp._suanpai.suan_weixian_all(kp.shoupai._bingpai);for(const[n,t]of cand){cnt[n]=(cnt[n]||0)+1;cases.push({cause:n,ts:t,tj:lab,rz,g:gi+ +a,r:ri,i,l,dg:wx?[wx(C.tile(t)),wx(C.tile(lab))]:null});fs.writeSync(fx,JSON.stringify(toMjai(v,l))+'\n')}}}}}
  for(let l=0;l<4;l++){const m=C.clone(e);if(m.qipai)m.qipai.shoupai=m.qipai.shoupai.map((s,k)=>k==l?s:'');if(m.zimo&&m.zimo.l!=l)m.zimo.p='';if(m.gangzimo&&m.gangzimo.l!=l)m.gangzimo.p='';if(!m.hule&&!m.pingju)ps[l].action(m)}}})}
fs.writeFileSync(out+'.json',JSON.stringify(cases));console.log(out,cnt);
