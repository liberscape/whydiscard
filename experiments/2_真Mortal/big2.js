// 第二阶段：为被认出的失误生成改过的牌谱
const C=require('./core'),{E,M}=C,{toMjai}=require('./mjai'),fs=require('fs');const[,,inp,src,seed,out]=process.argv;let s=+seed;const R=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296};
const rl=fs.readFileSync(inp,'utf8').split('\n').filter(x=>x);const cs=JSON.parse(fs.readFileSync(src));const fx=fs.openSync(out+'.mj','w');let nx=0,bad=0;let cg=-1,G;
for(const c of cs){if(c.g!=cg){G=JSON.parse(rl[c.g]);cg=c.g}const v=C.view(G.log[c.r],c.l,c.i-1),l=c.l,t=c.ts,lab=c.tj;const pl=C.seatPlayer(M.Player,v,l);const sp=pl.shoupai.clone().dapai(pl.get_dapai(pl.shoupai).find(x=>C.idx(x)==t).slice(0,2));const acc=new Set((M.Util.tingpai(sp)||[]).map(C.idx));
 const V=(n,m)=>{if(!m)return null;if(C.ok(m,l)){bad++;return null}fs.writeSync(fx,JSON.stringify(toMjai(m,l))+'\n');return{n,x:nx++}};
 c.v=[V('def:del',E.del_riichi(v,l)),V('def:genbutsu',E.genbutsu(v,l,t)),V('dora:1',E.no_dora(v,l,R)),V('dora:2',E.no_dora(v,l,R)),V('dora:3',E.no_dora(v,l,R)),V('vis:1',E.unsee(v,l,acc,R)),V('vis:2',E.unsee(v,l,acc,R)),V('over:1',E.worse(v,l,t,R)),V('over:2',E.worse(v,l,t,R)),V('pts:flat',E.flat_points(v,l)),V('pts:last',E.my_last(v,l)),V('ted:1',E.tedashi_flip(v,l))].filter(x=>x)}
fs.writeFileSync(out+'.json',JSON.stringify(cs));console.log(out,cs.length,'改动',nx,'不合法',bad);
