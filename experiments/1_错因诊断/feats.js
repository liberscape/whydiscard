// 把对局变成训练样本: node feats.js in.jsonl out from to
const C=require('./core');const fs=require('fs');const [,,inp,out,a,b]=process.argv;
const rl=fs.readFileSync(inp,'utf8').split('\n').filter(x=>x).slice(+a,+b);const fx=fs.openSync(out+'.x','w'),fy=fs.openSync(out+'.y','w');let n=0,C0=0;
for(const ln of rl){let g;try{g=JSON.parse(ln)}catch(e){continue}let lp=0;const X=[],Y=[];
 for(const rd of g.log){const q=rd[0].qipai;const ps=[0,1,2,3].map(l=>{const p=new C.Seat();p.action(C.kaijuMsg((l+q.jushu)%4));return p});
  for(let i=0;i<rd.length;i++){const e=rd[i];
   if(e.dapai){const l=e.dapai.l,p=ps[l];if(!p.shoupai.lizhi&&p.get_dapai(p.shoupai).length>1){const lab=g.labels[lp++][1];const{A}=p.feat();C0=A.length;const u=new Uint8Array(A.length*34);A.forEach((r,k)=>{for(let j=0;j<34;j++)u[k*34+j]=Math.round(Math.min(1,r[j])*200)});X.push(u);Y.push(C.idx(lab),ps[l].lz.some((v,k)=>v&&k!=l)?1:0)}}
   for(let l=0;l<4;l++){const m=C.clone(e);if(m.qipai)m.qipai.shoupai=m.qipai.shoupai.map((s,k)=>k==l?s:'');if(m.zimo&&m.zimo.l!=l)m.zimo.p='';if(m.gangzimo&&m.gangzimo.l!=l)m.gangzimo.p='';if(!m.hule&&!m.pingju)ps[l].action(m)}}}
 if(lp!=g.labels.length)throw 'align';fs.writeSync(fx,Buffer.concat(X.map(x=>Buffer.from(x.buffer))));fs.writeSync(fy,Buffer.from(Y));n+=X.length}
console.log(out,'samples',n,'channels',C0);
