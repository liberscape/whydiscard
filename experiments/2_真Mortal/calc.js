// 不重跑就能算出来的信息：向听、进张(看场/不看场)、宝牌、危险度
const C=require('./core'),{M}=C,fs=require('fs');
for(const[t,inp]of[['d1','g101'],['d2','g102'],['e1','g101'],['e2','g102']]){const rl=fs.readFileSync(`data/${inp}.jsonl`,'utf8').split('\n');const cs=JSON.parse(fs.readFileSync(`big/${t}_done.json`));let cg=-1,G;
 for(const c of cs){if(c.g!=cg){G=JSON.parse(rl[c.g]);cg=c.g}const v=C.view(G.log[c.r],c.l,c.i-1);const p=C.seatPlayer(M.Player,v,c.l);const cnt=C.seenCount(v,c.l);const B=p.shoupai._bingpai;const dora=new Set(p.shan.baopai.map(b=>C.idx(M.Shan.zhenbaopai(b))));
  const f=t=>{const s=p.shoupai.clone().dapai(p.get_dapai(p.shoupai).find(x=>C.idx(x)==t).slice(0,2));const x=M.Util.xiangting(s);let a=0,n=0;for(const q of M.Util.tingpai(s)||[]){const i=C.idx(q);a+=Math.max(0,4-cnt[i]);n+=4-(B[q[0]][q[1]]||0)}const red=t<27&&t%9==4&&B['mps'[(t/9)|0]][0]>0&&B['mps'[(t/9)|0]][5]==1;return[x,a,n,dora.has(t)?1:0,red?1:0,[...dora].some(d=>d<27&&t<27&&((d/9)|0)==((t/9)|0)&&Math.abs(d-t)<=2)?1:0,cnt[t],t>=27?1:0]};
  c.calc=[...f(c.ts),...f(c.tj),c.rz?1:0,p.shan.paishu,...(c.dg||[-1,-1])]}
 fs.writeFileSync(`big/${t}_done.json`,JSON.stringify(cs));console.log(t,cs.length)}
