const C=require('./core'),{render,nm}=require('./render'),fs=require('fs');
let s=20261216;const R=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296};
const src=[['test/t1.json','data/g101.jsonl',370],['test/t2.json','data/g102.jsonl',370]].map(([a,b,o])=>({d:JSON.parse(fs.readFileSync(a)),g:fs.readFileSync(b,'utf8').split('\n').filter(x=>x).slice(o)}));
const key=[];let out='';for(let k=0;k<40;k++){const f=R()*2|0;const cs=src[f].d.cases;const j=R()*cs.length|0;const c=cs[j];const rd=JSON.parse(src[f].g[c.g]).log[c.r];const v=C.view(rd,c.l,c.i-1);key.push({f,j,cause:c.cause});out+=`#${k+1} `+render(v,c.l)+`\n>> AI:${nm(C.tile(c.tj))} 玩家:${nm(C.tile(c.ts))}\n\n`}
fs.writeFileSync('test/blind_key.json',JSON.stringify(key));console.log(out);
