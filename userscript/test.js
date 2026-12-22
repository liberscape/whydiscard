// 往返测试：把已核对过的真实牌局编码成雀魂的 protobuf，再让插件在模拟网页里还原
const fs=require('fs');const te=new TextEncoder();
const vi=n=>{let v=BigInt.asUintN(64,BigInt(n));const o=[];do{let c=Number(v&127n);v>>=7n;if(v)c|=128;o.push(c)}while(v);return o};
const F=(f,v)=>typeof v=='number'?[...vi(f<<3),...vi(v)]:(b=>[...vi(f<<3|2),...vi(b.length),...b])(typeof v=='string'?te.encode(v):v);
const pack=a=>a.flatMap(vi),tl=s=>s.match(/\d[mpsz]/g)||[];
const enc=k=>{const o=k[0];const W=(n,b)=>[...F(1,'.lq.Record'+n),...F(2,b)];const dp=k.match(/d((?:\d[mpsz])+)$/);const D=(f)=>dp?tl(dp[1]).flatMap(x=>F(f,x)):[];const core=dp?k.slice(0,dp.index):k;
 if(o=='N'){const a=k.slice(1).split('|');return W('NewRound',[...F(1,+a[0]),...F(2,+a[1]),...F(3,+a[2]),...F(5,pack(a[4].split(',').map(Number))),...F(6,+a[3]),...a.slice(6).flatMap((h,i)=>tl(h).flatMap(x=>F(7+i,x))),...tl(a[5]).flatMap(x=>F(16,x))])}
 if(o=='T')return W('DealTile',[...F(1,+k[1]),...F(2,k.slice(2,4)),...D(6)]);if(o=='D')return W('DiscardTile',[...F(1,+k[1]),...F(2,k.slice(2,4)),...F(3,/\*/.test(k)?1:0),...F(5,/_/.test(k)?1:0),...D(8)]);
 if(o=='C'){const[s,t,x,f]=k.slice(1).split(':');return W('ChiPengGang',[...F(1,+s),...F(2,+t),...tl(x).flatMap(y=>F(3,y)),...F(4,pack([...f].map(Number)))])}
 if(o=='G'){const[s,t,x]=core.slice(1).split(':');return W('AnGangAddGang',[...F(1,+s),...F(2,+t),...F(3,x),...D(6)])}
 if(o=='B')return W('BaBei',[...F(1,+k[1]),...D(6),...F(8,/_/.test(core)?1:0)]);
 if(o=='W')return W('NoTile',k.length>1?F(3,F(3,pack(k.slice(1).split(',').map(Number)))):[]);
 if(o=='H'){const[d,x]=k.slice(1).split('>'),[fi,w]=x.split('=');return W('Hule',[...w.split('&').flatMap(q=>F(1,[...F(3,q.slice(3)),...F(4,+q[1]),...F(5,q[2]=='z'?1:0),...F(8,'9p'),...F(9,'3s'),...F(9,'7z'),...F(11,4),...F(12,[...F(2,1),...F(3,31)]),...F(12,[...F(2,3),...F(3,2)]),...F(13,30)])),...F(3,pack(d.split(',').map(Number))),...F(5,pack(fi.split(',').map(Number)))])}
 if(o=='L')return W('LiuJu',[...F(1,+k[1]),...F(3,+k[3])])};
async function go(lines,label,viaUrl,mode,status=200){const three=lines[0].split(' ')[0].split('|').length==9;const acts=lines.flatMap(l=>l.split(' ')).flatMap(k=>F(3,[...F(1,1),...F(2,1),...F(3,enc(k))]));const detail=[...F(1,'.lq.GameDetailRecords'),...F(2,[...F(2,210715),...acts])];
 const head=[...F(1,'test-'+label),...['甲','乙','丙','丁'].slice(0,three?3:4).flatMap((x,i)=>F(11,[...F(1,100+i),...F(2,i),...F(3,x)])),...(mode?F(5,[...F(1,2),...F(2,F(1,mode)),...F(3,F(2,12))]):[]),...F(12,F(1,[...F(1,0),...F(2,-13900)]))];
 const res=[...F(3,head),...(viaUrl?F(5,'https://x/y'):F(4,detail))];const msg=new Uint8Array([3,7,0,...F(1,''),...F(2,res)]);
 let saved=null,sent=0,times=0;const tips=[];class WS{constructor(){this.h=[]}addEventListener(_,f){this.h.push(f)}send(){sent++}emit(d){this.h.forEach(f=>f({data:d}))}}
 const el=()=>({style:{},click(){},remove(){},set textContent(t){this.t=t},get textContent(){return this.t}});const doc={createElement:el,body:{appendChild(d){if(d.t)tips.push(d.t)}},documentElement:{}};
 const src=fs.readFileSync(__dirname+'/majsoul_record_saver.user.js','utf8');new Function('WebSocket','document','URL','Blob','fetch','setTimeout',src)(WS,doc,{createObjectURL:b=>{saved=b.p;times++;return'x'},revokeObjectURL(){}},class{constructor(p){this.p=p[0]}},async()=>({ok:status==200,status,arrayBuffer:async()=>new Uint8Array(detail).buffer}),()=>{});
 const ws=new WS();const req=(i,m)=>new Uint8Array([2,i,0,...F(1,m),...F(2,[1,2])]);ws.send(req(6,'.lq.Lobby.login').buffer);ws.emit(new Uint8Array([3,6,0,...F(1,''),...F(2,res)]).buffer);await new Promise(r=>setImmediate(r));const leak=saved!==null;
 ws.send(req(7,'.lq.Lobby.fetchGameRecord').buffer);ws.emit(msg.buffer);for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r));ws.send(req(8,'.lq.Lobby.fetchGameRecord').buffer);const again=msg.slice();again[1]=8;ws.emit(again.buffer);for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r));const j=saved&&JSON.parse(saved);
 if(status!=200){const ok=!saved&&tips.some(t=>t.includes('HTTP '+status));if(!ok)process.exitCode=1;console.log(label,'| 没有存下错误内容，并说明原因:',ok);return}
 if(leak||sent!==3||times!==2||!j||JSON.stringify(j.rounds)!=JSON.stringify(lines)||(j.mode||undefined)!==mode)process.exitCode=1;
 const wins=lines.filter(x=>/ H/.test(x)).length,extra=three?j&&j.format=='majsoul-compact-3p-1'&&j.names.length==3&&j.agari.filter(Boolean).length==wins&&j.agari.filter(Boolean).every(a=>a.every(w=>w.han==4&&w.fu==30&&w.fans.join('|')=='31,1|2,3')):j&&j.format=='majsoul-compact-1'&&!('agari' in j);if(!extra){process.exitCode=1;console.log(label,'格式名、名字或役番符不对')}
 console.log(label,'| 登录回复被误存:',leak,'| 额外请求:',sent-3,'| 打开两次存了',times,'次','| 局数',j&&j.rounds.length,'| 完全一致:',!!j&&JSON.stringify(j.rounds)==JSON.stringify(lines),j&&j.names.join(),j&&JSON.stringify(j.result),'| 对局类型',j&&j.mode,'| 里宝牌',j&&j.ura&&j.ura.filter(x=>x=='3s7z').length+'/'+lines.filter(x=>/ H/.test(x)).length);if(j&&JSON.stringify(j.rounds)!=JSON.stringify(lines))j.rounds.forEach((r,i)=>r!=lines[i]&&console.log(r.slice(0,200),'\n',lines[i].slice(0,200)))}
(async()=>{const own=__dirname+'/../private/sample/sample1.json',has=fs.existsSync(own);    // 真实牌谱不公开，没有时用示例牌谱
 const real=JSON.parse(fs.readFileSync(has?own:__dirname+'/../app/demo/demo.json','utf8')).rounds;await go(real,has?'真实牌局':'示例牌局');await go(real,'走网址下载',true,2);await go(real,'下载被拒绝',true,2,403);
await go(['N0|0|0|0|25000,25000,25000,25000|1z|1m1m1m2m3m4p5p6p7s8s9s2z2z1m|5z5z6m7m8m1p2p3p4s5s6s9p9p|2m3m4m5m6m7p8p9p1s2s3s3z3z|4m5m6m7m8m1p2p3p4s5s6s4z4z G0:3:1m T07zd1z3p D07z_ T15m D15z C2:2:5z5z5z5z:2221 T29sd1z3p D29s_d1z3p9s'],'合成杠局');
 await go(JSON.parse(fs.readFileSync(__dirname+'/../app/demo/sanma.json','utf8')).rounds,'三人牌局',false,12);
 // 截断的 packed varint 不能死循环卡死页面，必须报错并显示红色提示。三种语言都试，不看这台电脑是什么语言
 for(const [lang,said] of [['zh-CN','截断'],['en-US','cut off'],['ja','途中で切れ']]){const badDetail=[...F(1,'.lq.GameDetailRecords'),...F(2,[...F(2,210715),...F(3,[...F(1,1),...F(2,1),...F(3,[...F(1,'.lq.RecordNewRound'),...F(2,[...F(1,0),...F(5,[0x80])])])])])];
  const res=[...F(3,[...F(1,'trunc')]),...F(4,badDetail)],msg=new Uint8Array([3,9,0,...F(1,''),...F(2,res)]);
  const tips=[];class WS{constructor(){this.h=[]}addEventListener(_,f){this.h.push(f)}send(){}emit(d){this.h.forEach(f=>f({data:d}))}}
  const el=()=>({style:{},click(){},remove(){},set textContent(t){this.t=t},get textContent(){return this.t}});
  new Function('WebSocket','document','URL','Blob','fetch','setTimeout','navigator',fs.readFileSync(__dirname+'/majsoul_record_saver.user.js','utf8'))(WS,{createElement:el,body:{appendChild(d){if(d.t)tips.push(d.t)}},documentElement:{}},{createObjectURL:()=>'x',revokeObjectURL(){}},class{},async()=>({ok:false,status:500}),()=>{},{language:lang});
  const ws=new WS();ws.send(new Uint8Array([2,9,0,...F(1,'.lq.Lobby.fetchGameRecord'),...F(2,[1,2])]).buffer);ws.emit(msg.buffer);
  for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r));
  const ok=tips.some(t=>t.includes(said));if(!ok)process.exitCode=1;console.log('截断 packed varint 报错不死循环',lang,ok)}
})();
