const C=require('./core'),{M,E}=C,{toMjai}=require('./mjai');
const rng=sd=>{let s=sd>>>0;return()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296}};
// 朴素危险度 0现物 ... 9无筋456
function danger(v,l){const s=C.seatPlayer(C.Seat,v,l),cnt=C.seenCount(v,l);return x=>{let m=0;for(let k=0;k<4;k++){if(k==l||!s.lz[k])continue;const g=s.gen[k];let d;if(g.has(x))d=0;else if(x>=27)d=cnt[x]>=3?1:cnt[x]==2?2:4;else{const n=x%9+1,lo=n>=4?g.has(x-3):null,hi=n<=6?g.has(x+3):null;if(n<=3)d=hi?(n==1?1:n==2?2:3):(n==1?5:n==2?6:7);else if(n>=7)d=lo?(n==9?1:n==8?2:3):(n==9?5:n==8?6:7);else d=lo&&hi?2:lo||hi?7:9}m=Math.max(m,d)}return m}}
// mjai 层的改动
function shiftSeats(j,k){const f=a=>(a+k)%4;return{id:f(j.id),ev:j.ev.map(e=>{e={...e};if('actor'in e)e.actor=f(e.actor);if('target'in e)e.target=f(e.target);if(e.type=='start_kyoku'){const s=[],t=[];for(let i=0;i<4;i++){s[f(i)]=e.scores[i];t[f(i)]=e.tehais[i]}e.scores=s;e.tehais=t}return e})}}
const sk=(j,g)=>({id:j.id,ev:j.ev.map(e=>e.type=='start_kyoku'?g({...e}):e)});
// 某局面适用哪些要素；alt=1 换一种剥离手法
function factors(v,l){const q=v[0].qipai,r=C.riichiSeats(v,l).map(x=>x[0]);const f=['立直'];
  if(q.defen.some(x=>Math.abs(x-25000)>=3000))f.push('点数');if(q.zhuangfeng>=1)f.push('场次');if(l==0)f.push('自己是亲');else if(r.includes(0))f.push('立直家是亲');
  const p=C.seatPlayer(M.Player,v,l),B=p.shoupai._bingpai;const ds=p.shan.baopai.map(b=>C.idx(M.Shan.zhenbaopai(b)));const own=t=>B['mpsz'[(t/9)|0]][t%9+1]||p.shoupai._fulou.some(m=>C.idx(m)==t);if(ds.some(own)||B.m[0]||B.p[0]||B.s[0]||p.shoupai._fulou.some(m=>/0/.test(m)))f.push('宝牌');return f}
function strip(v,l,S,seed,alt=0){let m=v;const R=rng(seed+alt*9973);if(S.includes('宝牌')){m=E.no_dora(m,l,R);if(!m)return null}
  const rs=C.riichiSeats(v,l).map(x=>x[0]);if(S.includes('立直'))m=alt?E.del_riichi_clean(m,l,R):E.del_riichi(m,l);if(C.ok(m,l))return null;let j=toMjai(m,l);
  if(S.includes('点数'))j=sk(j,e=>{e.scores=alt?e.scores.map(x=>25000+Math.round((x-25000)/1000)*100):[25000,25000,25000,25000];return e});
  if(S.includes('场次'))j=sk(j,e=>{e.bakaze='E';return e});
  if(S.includes('自己是亲')||S.includes('立直家是亲')){const ks=[1,2,3].filter(k=>{const d=(4-k)%4;return d!=l&&!rs.includes(d)});const all=ks.length?ks:[1,2,3].filter(k=>(4-k)%4!=l);if(!all.length)return null;j=shiftSeats(j,all[alt%all.length])}
  return j}
module.exports={C,danger,factors,strip,rng,shiftSeats,sk,toMjai};
