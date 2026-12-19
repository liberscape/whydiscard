"use strict";
const {fast}=require('./fast');
const M=require('@kobalab/majiang-core');const K=require('@kobalab/majiang-ai');
const RULE=M.rule();const SU=['m','p','s','z'];
const idx=p=>({m:0,p:9,s:18,z:27}[p[0]])+(+p[1]||5)-1;
const tile=i=>i<27?SU[(i/9)|0]+(i%9+1):'z'+(i-26);
const clone=x=>JSON.parse(JSON.stringify(x));
// ---- 座位视角 ----
function view(round,l,upto){ // round: 完整事件; 只保留 l 家看得见的信息
  const out=[];for(let i=0;i<=upto;i++){const e=clone(round[i]);
    if(e.qipai)e.qipai.shoupai=e.qipai.shoupai.map((s,k)=>k==l?s:'');
    if(e.zimo&&e.zimo.l!=l)e.zimo.p='';if(e.gangzimo&&e.gangzimo.l!=l)e.gangzimo.p='';out.push(e)}
  return out}
const kaijuMsg=id=>({kaiju:{id,rule:RULE,title:'',player:['','','',''],qijia:0}});
// qijia=0 时 l = (id - jushu + 4)%4 => id=(l+jushu)%4
function seatPlayer(Cls,msgs,l){const q=msgs[0].qipai;const id=(l+q.jushu)%4;const p=new Cls();p.action(kaijuMsg(id));for(const m of msgs)p.action(m);return p}
// ---- 引擎（電脳麻将 v0602 思考部）----
function askK(msgs,l,Cls=K){const p=seatPlayer(Cls,msgs,l);return p.select_dapai().slice(0,2).replace(/0/,'5')}
function infoK(msgs,l){const p=seatPlayer(K,msgs,l);const info=[];const c=p.select_dapai(info);return{c:c.slice(0,2).replace(/0/,'5'),lizhi:c.slice(-1)=='*',info}}
// ---- 合法性检查：从该视角能发现的一切矛盾 ----
function validate(msgs,l){
  const seen={};const red={};const wit=p=>{const k=p[0]+(+p[1]||5);seen[k]=(seen[k]||0)+1;if(seen[k]>4)throw `第5张${k}`;if(p[1]=='0'){red[k]=(red[k]||0)+1;if(red[k]>1)throw `第2张赤${k}`}};
  const lizhi=[0,0,0,0];let last=null,draw=[null,null,null,null],turn=-1;const p=new M.Player();
  const q=msgs[0].qipai;p.action(kaijuMsg((l+q.jushu)%4));
  q.baopai&&wit(q.baopai);for(const s of q.shoupai[l].match(/[mpsz]\d+/g))for(const n of s.slice(1))wit(s[0]+n);
  if(q.defen.reduce((a,b)=>a+b)+1000*q.lizhibang!=100000)throw '点数合计不对';
  for(const m of msgs){
    if(m.zimo||m.gangzimo){const z=m.zimo||m.gangzimo;if(z.l==l)wit(z.p);draw[z.l]=z.p||'?';turn=z.l}
    if(m.dapai){const d=m.dapai;if(d.l!=turn)throw '轮次不对';
      if(d.l==l){const opt=p.get_dapai(p.shoupai)||[];if(!opt.some(o=>o.slice(0,2)==d.p.slice(0,2)))throw `手里没有${d.p}`;
        if(/_/.test(d.p)&&draw[l]!=d.p.slice(0,2))throw '摸切标记不对'}
      else wit(d.p);
      if(lizhi[d.l]&&!/_/.test(d.p))throw '立直后手切';if(/\*/.test(d.p)){if(lizhi[d.l])throw '重复立直';if(p.model.defen[p.model.player_id[d.l]]<1000)throw '点数不足1000立直';if(p.model.shoupai[d.l]._fulou.some(f=>!/^[mpsz]\d{4}$/.test(f)))throw '副露后立直';lizhi[d.l]=1}
      last=d;draw[d.l]=null}
    if(m.fulou){const f=m.fulou;if(lizhi[f.l])throw '立直后副露';const c=f.m[0]+f.m.match(/\d(?=[\+\=\-])/)[0];const dir={'+':1,'=':2,'-':3}[f.m.match(/[\+\=\-]/)[0]];
      if(!last||last.p.slice(0,2)!=c||(f.l+dir)%4!=last.l)throw '副露对不上弃牌';if(f.l!=l)for(const n of f.m.match(/\d(?![\+\=\-])/g))wit(f.m[0]+n);turn=f.l;last=null}
    if(m.gang){const g=m.gang;if(g.l!=l){if(/^[mpsz]\d{4}$/.test(g.m))for(const n of g.m.slice(1))wit(g.m[0]+n);else wit(g.m[0]+g.m.slice(-1))}}
    if(m.kaigang)wit(m.kaigang.baopai);
    p.action(m)}
  return true}
const ok=(msgs,l)=>{try{validate(msgs,l);return null}catch(e){return String(e.message||e)}};
// ---- 改牌谱 ----
const seenCount=(msgs,l)=>{const c=Array(34).fill(0);const w=p=>c[idx(p)]++;const q=msgs[0].qipai;w(q.baopai);for(const s of q.shoupai[l].match(/[mpsz]\d+/g))for(const n of s.slice(1))w(s[0]+n);
  for(const m of msgs){if((m.zimo||m.gangzimo)){const z=m.zimo||m.gangzimo;if(z.l==l)w(z.p)}if(m.dapai&&m.dapai.l!=l)w(m.dapai.p);if(m.fulou&&m.fulou.l!=l)for(const n of m.fulou.m.match(/\d(?![\+\=\-])/g))w(m.fulou.m[0]+n);if(m.gang&&m.gang.l!=l){if(/^[mpsz]\d{4}$/.test(m.gang.m))for(const n of m.gang.m.slice(1))w(m.gang.m[0]+n);else w(m.gang.m[0]+m.gang.m.slice(-1))}if(m.kaigang)w(m.kaigang.baopai)}return c};
const called=(msgs,i)=>!!(msgs[i+1]&&msgs[i+1].fulou);
const riichiSeats=(msgs,l)=>{const r=[];msgs.forEach((m,i)=>{if(m.dapai&&m.dapai.l!=l&&/\*/.test(m.dapai.p))r.push([m.dapai.l,i])});return r};
const E={
  // 删立直（只动立直本身）
  del_riichi(msgs,l){const r=riichiSeats(msgs,l);if(!r.length)return null;const o=clone(msgs);for(const[,i]of r)o[i].dapai.p=o[i].dapai.p.replace('*','');return o},
  // 删立直 + 把立直后一律摸切的痕迹改成自然的手切/摸切混合
  del_riichi_clean(msgs,l,rnd=Math.random){const r=riichiSeats(msgs,l);if(!r.length)return null;const o=E.del_riichi(msgs,l);for(const[t,i]of r)for(let j=i+1;j<o.length;j++)if(o[j].dapai&&o[j].dapai.l==t&&rnd()<0.5)o[j].dapai.p=o[j].dapai.p.replace('_','');return o},
  // 宝牌清零：换指示牌，让宝牌不在自己手里；自己的赤5换成普通5
  no_dora(msgs,l,rnd=Math.random){const p=seatPlayer(M.Player,msgs,l);const own=Array(34).fill(0);for(const s of SU)for(let n=1;n<p.shoupai._bingpai[s].length;n++)own[idx(s+n)]+=p.shoupai._bingpai[s][n];for(const f of p.shoupai._fulou)for(const n of f.match(/\d/g))own[idx(f[0]+n)]++;
    const cnt=seenCount(msgs,l);const o=clone(msgs);const pick=old=>{const c=[];for(let i=0;i<34;i++){const ind=tile(i);const d=idx(M.Shan.zhenbaopai(ind));const near=d<27?[-2,-1,0,1,2].some(k=>d%9+k>=0&&d%9+k<9&&own[d+k]):own[d];if(!near&&cnt[i]<4&&ind!=old)c.push(ind)}if(!c.length)return null;const x=c[rnd()*c.length|0];cnt[idx(x)]++;return x};
    const b=pick(o[0].qipai.baopai);if(!b)return null;o[0].qipai.baopai=b;for(const m of o)if(m.kaigang){const k=pick();if(!k)return null;m.kaigang.baopai=k}
    o[0].qipai.shoupai[l]=o[0].qipai.shoupai[l].replace(/[mpsz]\d+/g,s=>s[0]+s.slice(1).replace(/0/g,'5').split('').sort().join(''));
    const fix=s=>s.replace(/0/g,'5');for(const m of o){if(m.zimo&&m.zimo.l==l)m.zimo.p=fix(m.zimo.p);if(m.gangzimo&&m.gangzimo.l==l)m.gangzimo.p=fix(m.gangzimo.p);if(m.dapai&&m.dapai.l==l)m.dapai.p=fix(m.dapai.p);
      if(m.fulou&&m.fulou.l==l)m.fulou.m=fix(m.fulou.m);if(m.gang&&m.gang.l==l)m.gang.m=fix(m.gang.m)}
    // 自己被别人副露走/副露别人的赤5：对方弃牌也同步
    for(let i=0;i<o.length;i++)if(o[i].fulou){const f=o[i].fulou;const c=f.m.match(/\d(?=[\+\=\-])/)[0];let j=i-1;while(j>=0&&!o[j].dapai)j--;if(j>=0&&o[j].dapai.p[1]!=c){if(f.l==l)o[j].dapai.p=o[j].dapai.p[0]+c+o[j].dapai.p.slice(2);else f.m=f.m.replace(/\d(?=[\+\=\-])/,o[j].dapai.p[1])}}
    return o},
  // 让某张牌“没人切过”：把别家牌河里的 tiles 换成无关牌
  unsee(msgs,l,set,rnd=Math.random){const cnt=seenCount(msgs,l);const o=clone(msgs);let n=0;const p=seatPlayer(M.Player,msgs,l);const own=new Set();for(const s of SU)for(let k=1;k<p.shoupai._bingpai[s].length;k++)if(p.shoupai._bingpai[s][k])own.add(idx(s+k));
    for(let i=0;i<o.length;i++){const d=o[i].dapai;if(!d||d.l==l||called(o,i)||!set.has(idx(d.p)))continue;const c=[];for(let t=0;t<34;t++)if(!set.has(t)&&!own.has(t)&&cnt[t]<3)c.push(t);if(!c.length)continue;const t=c[rnd()*c.length|0];cnt[idx(d.p)]--;cnt[t]++;d.p=tile(t)+d.p.slice(2);n++}return n?o:null},
  // 让 tile 变成对所有立直家的现物（换掉立直家一张无关弃牌）
  genbutsu(msgs,l,t){const r=riichiSeats(msgs,l);if(!r.length)return null;const cnt=seenCount(msgs,l);const o=clone(msgs);for(const[s]of r){if(o.some(m=>m.dapai&&m.dapai.l==s&&idx(m.dapai.p)==t))continue;if(cnt[t]>=4)return null;let j=-1;for(let i=0;i<o.length;i++)if(o[i].dapai&&o[i].dapai.l==s&&!called(o,i)&&!/\*/.test(o[i].dapai.p)){j=i;break}if(j<0)return null;cnt[t]++;o[j].dapai.p=tile(t)+o[j].dapai.p.slice(2)}return o},
  // 去掉 tile 对立直家的安全依据（现物、筋）
  unsafe(msgs,l,t,rnd=Math.random){const r=riichiSeats(msgs,l);if(!r.length)return null;const bad=new Set([t]);if(t<27){if(t%9>=3)bad.add(t-3);if(t%9<=5)bad.add(t+3)}const cnt=seenCount(msgs,l);const o=clone(msgs);let n=0;for(const[s,ri]of r)for(let i=0;i<o.length;i++){const d=o[i].dapai;if(!d||!(d.l==s||i>ri)||!bad.has(idx(d.p))||called(o,i))continue;if(d.l==l)return null;const c=[];for(let k=0;k<34;k++)if(!bad.has(k)&&cnt[k]<3)c.push(k);const x=c[rnd()*c.length|0];cnt[idx(d.p)]--;cnt[x]++;d.p=tile(x)+d.p.slice(2);n++}return n?o:null},
  // 复合改法：除玩家那张外，手里其余牌都失去安全依据，且手牌没有宝牌 ——“要是更危险、手更便宜，弃和才对”
  worse(msgs,l,ts,rnd=Math.random){const r=riichiSeats(msgs,l);if(!r.length)return null;const p=seatPlayer(M.Player,msgs,l);const keep=new Set([ts]);if(ts<27){if(ts%9>=3)keep.add(ts-3);if(ts%9<=5)keep.add(ts+3)}const bad=new Set();for(const s of SU)for(let n=1;n<p.shoupai._bingpai[s].length;n++)if(p.shoupai._bingpai[s][n]){const t=idx(s+n);for(const x of t<27?[t,t%9>=3?t-3:t,t%9<=5?t+3:t]:[t])if(!keep.has(x))bad.add(x)}
    const cnt=seenCount(msgs,l);const o=clone(msgs);for(const[s,ri]of r)for(let i=0;i<o.length;i++){const d=o[i].dapai;if(!d||d.l==l||!(d.l==s||i>ri)||!bad.has(idx(d.p))||called(o,i))continue;const c=[];for(let k=0;k<34;k++)if(!bad.has(k)&&cnt[k]<3)c.push(k);if(!c.length)continue;const x=c[rnd()*c.length|0];cnt[idx(d.p)]--;cnt[x]++;d.p=tile(x)+d.p.slice(2)}
    return E.no_dora(o,l,rnd)},
  // --- 安慰剂：这个 AI 按源码不看的东西 ---
  flat_points(msgs){const o=clone(msgs);const q=o[0].qipai;if(q.defen.every(x=>x==25000))return null;q.defen=[25000,25000,25000,25000];q.lizhibang=0;return o},
  my_last(msgs,l){const o=clone(msgs);const q=o[0].qipai;q.lizhibang=0;q.defen=[0,1,2,3].map(k=>k==l?8000:k==(l+1)%4?32000:30000);return o},
  tedashi_flip(msgs,l){const o=clone(msgs);const lz={};let n=0;for(const m of o)if(m.dapai&&m.dapai.l!=l){const d=m.dapai;if(lz[d.l])continue;if(/\*/.test(d.p))lz[d.l]=1;d.p=/_/.test(d.p)?d.p.replace('_',''):d.p.slice(0,2)+'_'+d.p.slice(2);n++}return n?o:null},
  // 花色对调（含义不变）
  perm(msgs,l,mp){const o=JSON.parse(JSON.stringify(msgs),(k,v)=>typeof v=='string'&&(k=='p'||k=='m'||k=='baopai')?v.replace(/[mps]/g,c=>mp[c]):v);o[0].qipai.shoupai=o[0].qipai.shoupai.map(s=>{if(!s)return s;const g={};for(const x of s.replace(/[mps]/g,c=>mp[c]).match(/[mpsz]\d+/g))g[x[0]]=x;return SU.map(c=>g[c]||'').join('')});return o},
};
const permTile=(i,mp)=>i>=27?i:idx(mp[SU[(i/9)|0]]+(i%9+1));
const PERMS=['mps','mSP','PMs','PSM','SMP','SPM'].map(s=>({m:s[0].toLowerCase(),p:s[1].toLowerCase(),s:s[2].toLowerCase()}));
// ---- 特征（模仿 Mortal 的编码思路：手牌/牌河/手切/立直/点数/向听/进张）----
class Seat extends M.Player{
  qipai(q){this.gen=[new Set(),new Set(),new Set(),new Set()];this.lz=[0,0,0,0];super.qipai(q)}
  dapai(d){const i=idx(d.p);for(let k=0;k<4;k++)if(k==d.l||this.lz[k])this.gen[k].add(i);if(/\*/.test(d.p))this.lz[d.l]=1;super.dapai(d)}
  feat(){const l=this._menfeng,md=this._model,A=[];const pl=()=>{const a=new Float32Array(34);A.push(a);return a};const fill=v=>pl().fill(v);const B=this.shoupai._bingpai;
    const hand=Array(34).fill(0);for(const s of SU)for(let n=1;n<B[s].length;n++)hand[idx(s+n)]=B[s][n];
    for(let c=1;c<=4;c++){const a=pl();for(let i=0;i<34;i++)if(hand[i]>=c)a[i]=1}
    {const a=pl();for(const s of['m','p','s'])if(B[s][0])a[idx(s+5)]=1}
    {const a=pl();const z=this.shoupai._zimo;if(z&&z.length==2)a[idx(z)]=1}
    const vis=hand.slice();for(const p of md.shan.baopai)vis[idx(p)]++;
    for(let r=0;r<4;r++){const k=(l+r)%4;const he=md.he[k]._pai,n=he.length;const any=pl(),cnt=pl(),rec=pl(),ted=pl(),cal=pl(),lzt=pl(),ear=pl();
      he.forEach((p,j)=>{const i=idx(p);const w=Math.exp(-.2*(n-1-j));any[i]=1;cnt[i]+=.25;rec[i]=Math.max(rec[i],w);if(!/_/.test(p))ted[i]=Math.max(ted[i],w);if(/[\+\=\-]/.test(p))cal[i]=1;if(/\*/.test(p))lzt[i]=1;if(j<6)ear[i]=1;if(!/[\+\=\-]/.test(p))vis[i]++});
      const g=pl();for(const i of this.gen[k])g[i]=1;fill(this.lz[k]);const f=pl();for(const m of md.shoupai[k]._fulou)for(const c of m.match(/\d/g)){f[idx(m[0]+c)]+=.25;vis[idx(m[0]+c)]++}
      fill(md.shoupai[k]._fulou.length/4);const tg=he.slice(-6);fill(tg.length?tg.filter(p=>/_/.test(p)).length/tg.length:0);fill(Math.max(0,Math.min(1,md.defen[md.player_id[k]]/60000)))}
    {const a=pl();for(let i=0;i<34;i++)a[i]=Math.max(0,4-vis[i])/4}
    {const a=pl();for(const p of md.shan.baopai)a[idx(M.Shan.zhenbaopai(p))]+=.5}
    {const a=pl();a[27+md.zhuangfeng]=.5;a[27+l]+=.5;a[31]=a[32]=a[33]=.25}
    fill(l==0?1:0);fill(md.zhuangfeng/2);fill(md.jushu/3);fill(md.shan.paishu/70);fill(Math.min(1,md.lizhibang/4));
    const sh=M.Util.xiangting(this.shoupai);for(let c=0;c<5;c++)fill(sh==c?1:0);
    const leg=pl(),keep=pl(),acc=pl(),acc2=pl();for(const p of new Set(this.get_dapai(this.shoupai).map(p=>p.slice(0,2).replace('0','5')))){const i=idx(p);leg[i]=1;const s2=this.shoupai.clone().dapai(this.shoupai._bingpai[p[0]][p[1]]>(+p[1]==5&&p[0]!='z'?this.shoupai._bingpai[p[0]][0]:0)?p:p[0]+'0');const x=M.Util.xiangting(s2);if(x==sh){keep[i]=1;let a=0,dv=0;for(const t of M.Util.tingpai(s2)){const u=Math.max(0,4-vis[idx(t)]);a+=u}acc[i]=a/50;acc2[i]=Math.min(1,a/15)}}
    return{A,leg,hand}}
}
function featOf(msgs,l){return seatPlayer(Seat,msgs,l).feat()}
module.exports={M,K,E,PERMS,permTile,view,askK,infoK,validate,ok,seatPlayer,Seat,featOf,idx,tile,clone,riichiSeats,seenCount,RULE,SU,kaijuMsg};
