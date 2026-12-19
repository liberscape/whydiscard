const C=require('./core');const {E}=C;const R=require('./tenhou').load('/path/to/src_reviewer/convlog/tests/testdata');
// 1) 检查器负面测试
const r0=R.find(r=>!r.err&&r.ev.some(e=>e.dapai&&/\*/.test(e.dapai.p)));const l=0;const base=C.view(r0.ev,l,r0.ev.length-1);console.log('基准:',C.ok(base,l));
const br={'第5张':m=>{let k=0;for(const e of m)if(e.dapai&&e.dapai.l!=l&&!/\*/.test(e.dapai.p)&&k<5&&!m[m.indexOf(e)+1]?.fulou){e.dapai.p='z1'+e.dapai.p.slice(2);k++}},'手里没有':m=>{const e=m.find(e=>e.dapai&&e.dapai.l==l);e.dapai.p='z'+(e.dapai.p[1]%7+1)},'立直后手切':m=>{let s=-1;for(const e of m)if(e.dapai){if(s==e.dapai.l){e.dapai.p=e.dapai.p.replace('_','');break}if(/\*/.test(e.dapai.p))s=e.dapai.l}},'点数':m=>{m[0].qipai.defen[0]+=100},'副露不符':m=>{const i=m.findIndex(e=>e.fulou);if(i<0)return;m[i-1].dapai.p=m[i-1].dapai.p[0]=='z'?'m1':'z1'}};
for(const[k,f]of Object.entries(br)){const m=C.clone(base);f(m);console.log('  故意弄坏',k,'=>',C.ok(m,l))}
// 2) 真实牌谱
let st={rounds:R.length,conv_fail:R.filter(r=>r.err).map(r=>r.f+':'+r.err),pos:0,orig_bad:0},ed={};let agree=0,ag=0,same=0;
for(const r of R){if(r.err)continue;for(let i=1;i<r.ev.length;i++){const e=r.ev[i];if(!e.dapai)continue;const l=e.dapai.l;const v=C.view(r.ev,l,i-1);const w=C.ok(v,l);if(w){st.orig_bad++;console.log('  原谱不合法',r.f,w);break}
  const p=C.seatPlayer(C.M.Player,v,l);if(p.shoupai.lizhi||p.get_dapai(p.shoupai).length<2)continue;st.pos++;
  const t=C.idx(e.dapai.p);if(C.idx(C.askK(v,l))==t)agree++;
  for(const[k,f]of Object.entries({删立直:()=>E.del_riichi(v,l),删立直并抹痕迹:()=>E.del_riichi_clean(v,l),清空宝牌:()=>E.no_dora(v,l),改成没人切过:()=>E.unsee(v,l,new Set([t,(t+1)%27])),改成现物:()=>E.genbutsu(v,l,t),去掉安全依据:()=>E.unsafe(v,l,t),点数拉平:()=>E.flat_points(v,l),手切摸切翻转:()=>E.tedashi_flip(v,l),花色对调:()=>E.perm(v,l,C.PERMS[2])})){let o;try{o=f()}catch(x){console.log(k,r.f,x);continue}const q=ed[k]=ed[k]||{可用:0,不合法:0,原因:{}};if(o){q.可用++;const w=C.ok(o,l);if(w){q.不合法++;q.原因[w]=(q.原因[w]||0)+1}else{C.askK(o,l)}}}}}
console.log(st,'引擎与真人一致率',(agree/st.pos).toFixed(3));console.log(ed);
