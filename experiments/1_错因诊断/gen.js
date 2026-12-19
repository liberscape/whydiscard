require('./fast');const zlib=require('zlib'),fs=require('fs');
const M=require('@kobalab/majiang-core');const K=require('@kobalab/majiang-ai');
const seed=+process.argv[2],mins=+process.argv[3];
let s=seed>>>0;Math.random=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296};
let labels;
class C extends K{
  select_dapai(info){
    if(info)return super.select_dapai(info);
    const c=super.select_dapai();const opts=this.get_dapai(this.shoupai);
    if(opts.length<=1||this.shoupai.lizhi)return c;
    let play=c;
    if(this.mode=='nodef'){const f=this._suanpai.suan_weixian_all;this._suanpai.suan_weixian_all=()=>undefined;play=super.select_dapai();this._suanpai.suan_weixian_all=f}
    else if(this.mode=='eps'&&Math.random()<0.15)play=opts[Math.random()*opts.length|0];
    labels.push([this._id,c]);return play}
}
const ps=[0,1,2,3].map(()=>new C());const t0=Date.now();let n=0;
(function(){while(Date.now()-t0<mins*60000){labels=[];ps.forEach(p=>{const r=Math.random();p.mode=r<.6?'K':r<.8?'nodef':'eps'});
 const g=new M.Game(ps,()=>{},M.rule());g.do_sync();const pp=g._paipu;
 fs.appendFileSync(`data/g${seed}.jsonl`,JSON.stringify({qijia:pp.qijia,log:pp.log,labels})+'\n');n++}})();
console.log(seed,n,'games');
