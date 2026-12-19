"use strict";const fs=require('fs');
const T=c=>{c=+c;if(c>50)return{51:'m0',52:'p0',53:'s0'}[c];return'mpsz'[((c/10)|0)-1]+(c%10)};
const norm=p=>p[0]+(p[1]=='0'?'5':p[1]);
function hand(cs){const g={m:'',p:'',s:'',z:''};for(const c of cs){const t=T(c);g[t[0]]+=t[1]}let s='';for(const k of'mpsz')if(g[k])s+=k+g[k].split('').sort((a,b)=>(a=='0'?5:+a)-(b=='0'?5:+b)).join('');return s}
function conv(r){const[k,h,ky]=r[0],ev=[];const ja=k%4;const L=seat=>(seat-ja+4)%4;
 ev.push({qipai:{zhuangfeng:(k/4)|0,jushu:ja,changbang:h,lizhibang:ky,defen:[0,1,2,3].map(l=>r[1][(l+ja)%4]),baopai:T(r[2][0]),shoupai:[0,1,2,3].map(l=>hand(r[4+3*((l+ja)%4)]))}});
 const D=[0,1,2,3].map(s=>r[5+3*s].slice()),O=[0,1,2,3].map(s=>r[6+3*s].slice());let dora=1,cur=ja,pend=0,need='draw';const DIR=['','+','=','-'];
 const parse=s=>{const i=s.search(/[a-z]/);const ty=s[i];const ts=s.replace(/[a-z]/,'').match(/\d\d/g).map(T);return{i:i/2,ty,ts}};
 const mz=(ts,ci,dir,ty)=>{const c=ts[ci];const s=c[0];const rest=ts.filter((_,j)=>j!=ci).map(t=>t[1]);const v=x=>x=='0'?5:+x;
   if(ty=='c'){const all=[...rest.map(x=>({x})),{x:c[1],c:1}].sort((a,b)=>v(a.x)-v(b.x));return s+all.map(a=>a.x+(a.c?dir:'')).join('')}
   rest.sort((a,b)=>v(a)-v(b)||(a=='0'?-1:1));return s+rest.join('')+c[1]+dir};
 const kai=()=>{if(dora<r[2].length)ev.push({kaigang:{baopai:T(r[2][dora++])}})};
 let gang=false;for(let guard=0;guard<400;guard++){
   if(need=='draw'){if(!D[cur].length)break;const d=D[cur].shift();if(typeof d=='string')return{ev,err:'draw is call '+d};ev.push({[gang?'gangzimo':'zimo']:{l:L(cur),p:T(d)}});if(gang){kai();gang=false}need='dis'}
   const z=ev[ev.length-1].zimo||ev[ev.length-1].gangzimo||(ev[ev.length-1].kaigang&&ev[ev.length-2].gangzimo);
   if(!O[cur].length)break;let o=O[cur].shift();
   if(typeof o=='string'&&!/^r/.test(o)){const q=parse(o);if(q.ty=='a'){const v=q.ts.map(t=>t[1]).sort();ev.push({gang:{l:L(cur),m:q.ts[0][0]+v.join('')}})}
     else if(q.ty=='k'){ // 加杠
       const add=q.ts[q.i];let j=ev.length-1;const n=norm(add);while(j>=0&&!(ev[j].fulou&&ev[j].fulou.l==L(cur)&&norm(ev[j].fulou.m[0]+ev[j].fulou.m[1])==n&&/\d{3}[\+\=\-]$/.test(ev[j].fulou.m)))j--;if(j<0)return{ev,err:'kakan'};ev.push({gang:{l:L(cur),m:ev[j].fulou.m+add[1]}})}else return{ev,err:'kan type '+o};
     gang=true;need='draw';continue}
   let rz=false;if(typeof o=='string'){rz=true;o=+o.slice(1)}
   if(o==0){gang=true;need='draw';continue}
   const tg=o==60;const p=tg?z.p:T(o);ev.push({dapai:{l:L(cur),p:p+(tg?'_':'')+(rz?'*':'')}});
   let hit=null;for(const s of[1,2,3]){const x=(cur+s)%4;const n=D[x][0];if(typeof n!='string')continue;const q=parse(n);const from=q.ty=='c'?(x+3)%4:(q.i==0?(x+3)%4:q.i==1?(x+2)%4:(x+1)%4);if(from==cur&&norm(q.ts[q.ty=='m'&&q.i==3?3:q.i])==norm(p)&&(!hit||hit.q.ty=='c'))hit={x,q}}
   if(hit){D[hit.x].shift();const{x,q}=hit;const dir=DIR[(cur-x+4)%4];ev.push({fulou:{l:L(x),m:mz(q.ts,q.i,dir,q.ty)}});cur=x;if(q.ty=='m'){O[x].shift();gang=true;need='draw'}else need='dis';continue}
   cur=(cur+1)%4;need='draw'}
 const left=D.flat().length+O.flat().length;return{ev,err:left?'剩余'+left:null}}
module.exports={conv,load(dir){const o=[];for(const f of fs.readdirSync(dir).filter(x=>/json$/.test(x)).sort()){const j=JSON.parse(fs.readFileSync(dir+'/'+f));j.log.forEach((r,i)=>o.push({f,i,disp:(j.rule||{}).disp,...conv(r)}))}return o}};
