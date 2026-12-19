"use strict";
// 内部格式的一局 → 雀魂记号（lib/majsoul.js 的逆变换），只供测试和生成示例牌谱
const T=p=>p[1]+p[0];
const enc=rd=>{const q=rd[0].qipai,J=q.jushu,A=l=>(l+J)%4,sc=[];q.defen.forEach((x,l)=>sc[A(l)]=x);const H=[];q.shoupai.forEach((s,l)=>H[A(l)]=s.match(/[mpsz]\d+/g).flatMap(g=>[...g.slice(1)].map(n=>n+g[0])));H[J].push(T(rd[1].zimo.p));const D=[T(q.baopai)];const o=['N'+[q.zhuangfeng,J,q.changbang,q.lizhibang,sc.join(),D[0],...H.map(h=>h.join(''))].join('|')];
 let last;for(let i=2;i<rd.length;i++){const e=rd[i];if(e.zimo||e.gangzimo){const z=e.zimo||e.gangzimo;o.push('T'+A(z.l)+T(z.p))}else if(e.dapai){last=e.dapai.l;o.push('D'+A(last)+T(e.dapai.p)+(/_/.test(e.dapai.p)?'_':'')+(/\*/.test(e.dapai.p)?'*':''))}
 else if(e.fulou){const m=e.fulou.m,l=e.fulou.l,s=m[0];const ds=m.slice(1).match(/\d[\+\=\-]?/g);const ty=ds.length==4?2:new Set(ds.map(d=>d[0].replace('0','5'))).size==1?1:0;const own=ds.filter(d=>d.length==1),c=ds.find(d=>d.length==2);o.push('C'+A(l)+':'+ty+':'+[...own,c].map(d=>d[0]+s).join('')+':'+[...own.map(()=>A(l)),A(last)].join(''))}
 else if(e.gang){const m=e.gang.m,l=e.gang.l;o.push(/^[mpsz]\d{4}$/.test(m)?'G'+A(l)+':3:'+(m.includes('0')?'0':m[1])+m[0]:'G'+A(l)+':2:'+m.slice(-1)+m[0])}else if(e.kaigang){D.push(T(e.kaigang.baopai));const k=o.length-1;o[k]=o[k].replace(/d(?:\d[mpsz])+$/,'')+'d'+D.join('')}}return o.join(' ')};
module.exports={enc};
