// 用 AI 自我对局的牌谱(含杠、赤宝牌)做往返测试：内部格式 → 雀魂记号 → 内部格式
const fs=require('fs'),C=require('../lib/core'),{parseRound}=require('../lib/majsoul'),{toMjai}=require('../lib/mjai'),{enc}=require('./encode');
let n=0,kan=0,bad=0,inv=0,why={};const files=process.argv.length>2?process.argv.slice(2):[require('path').join(__dirname,'data','selfplay.jsonl')];for(const f of files)for(const ln of fs.readFileSync(f,'utf8').split('\n').filter(x=>x).slice(0,200))for(const rd of JSON.parse(ln).log){const ev=rd.filter(e=>!e.hule&&!e.pingju);n++;const k=ev.some(e=>e.gang||(e.fulou&&/\d{4}/.test(e.fulou.m.replace(/[\+\=\-]/,''))));kan+=k;let r;try{r=parseRound(enc(ev))}catch(x){bad++;why[x.message]=(why[x.message]||0)+1;continue}
 const norm=E=>JSON.stringify(toMjai(E,0).ev.filter(e=>e.type!='dora'))+E.filter(e=>e.kaigang).map(e=>e.kaigang.baopai);const cn=s=>s.replace(/"consumed":\[[^\]]*\]/g,x=>x.match(/"[^"]*"/g).slice(1).sort().join());if(cn(norm(ev))!=cn(norm(r.ev)))bad++,why['事件不同']=(why['事件不同']||0)+1;else for(let l=0;l<4;l++){const w=C.ok(C.view(r.ev,l,r.ev.length-1),l);if(w){inv++;why[w]=(why[w]||0)+1}}}
console.log({局数:n,有杠的局:kan,还原不一致:bad,不合法视角:inv,why});
process.exit(bad||inv?1:0);
