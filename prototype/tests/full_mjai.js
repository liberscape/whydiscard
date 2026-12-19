"use strict";
// 测试用：把插件保存的雀魂牌谱导出成四家手牌都可见的 mjai（带和了的点数变化），给 riichilm_check.py 用。
// 用法：node tests/full_mjai.js <牌谱> <输出.jsonl>
const fs=require('fs'),{load}=require('../lib/majsoul'),{toMjai,T}=require('../lib/mjai');
const G=load(process.argv[2]),out=[{type:'start_game',names:['a','b','c','d']}],tile=c=>T(c[1]+c[0]);
for(const r of G.rounds){
  const ev=toMjai(r.ev,0).ev.slice(1),q=r.ev[0].qipai,id=k=>(k+q.jushu)%4;
  // 雀魂的明杠/加杠新宝牌在打牌后才翻，RiichiLM 自带的规则（天凤式）要求在打牌前翻：测试数据里挪到打牌前，两边用同一份事件
  for(let i=1;i<ev.length;i++)if(ev[i].type=='dora'&&ev[i-1].type=='dahai')[ev[i-1],ev[i]]=[ev[i],ev[i-1]];
  for(let k=0;k<4;k++){const h=[];for(const s of q.shoupai[k].match(/[mpsz]\d+/g))for(const n of s.slice(1))h.push(T(s[0]+n));ev[0].tehais[id(k)]=h}
  const res=r.res||{};
  if(res.type=='和'){const wins=new Set(res.win.map(w=>w.seat)),lose=[0,1,2,3].filter(s=>!wins.has(s)).sort((a,b)=>res.delta[a]-res.delta[b])[0];
    res.win.forEach((w,i)=>out.push(...(i?[]:ev),{type:'hora',actor:w.seat,target:w.tsumo?w.seat:lose,pai:tile(w.pai),deltas:i==res.win.length-1?res.delta:[0,0,0,0],scores:res.fin}))}
  else{const last=ev[ev.length-1],kyushu=res.type=='途中流局'&&last.type=='tsumo';
    out.push(...ev,{type:'ryukyoku',...(kyushu?{reason:'kyushu_kyuhai',actor:last.actor}:{}),deltas:res.delta&&res.delta.length?res.delta:[0,0,0,0]})}
  out.push({type:'end_kyoku'})}
out.push({type:'end_game'});
fs.writeFileSync(process.argv[3],out.map(e=>JSON.stringify(e)).join('\n')+'\n');
