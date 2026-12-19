// 错因已知的玩家：在引擎“内部”关掉一个判断能力（不是改牌谱），所以和检验手段相互独立
const C=require('./core');const {K,M,SU}=C;
class NoDef extends K{select_dapai(i){this._suanpai.suan_weixian_all=()=>undefined;return super.select_dapai(i)}}
class NoDora extends K{select_dapai(i){this._suanpai._baopai=[];return super.select_dapai(i)}
  get_defen(sp,rp){let s=sp.toString();if(rp)s=s.replace(/^([^\*\,]*)(.*)$/,`$1${rp}$2`);if(this._defen_cache[s]!=null)return this._defen_cache[s];
    const t=M.Shoupai.fromString(sp.toString().replace(/0/g,'5'));const h=M.Util.hule(t,rp&&rp.replace(/0/,'5'),{rule:this._rule,zhuangfeng:this._model.zhuangfeng,menfeng:this._menfeng,hupai:{lizhi:sp.menqian},baopai:[],jicun:{changbang:0,lizhibang:0}});return this._defen_cache[s]=h.defen}}
class NoVis extends K{select_dapai(i){const P=this._suanpai._paishu;const B=this.shoupai._bingpai;for(const s of SU){P[s]=P[s].map((_,n)=>n==0?(s=='z'?0:1-(B[s][0]||0)):4-B[s][n]);}for(const f of this.shoupai._fulou)for(const n of f.match(/\d/g)){P[f[0]][+n||5]--;if(n=='0')P[f[0]][0]--}return super.select_dapai(i)}}
class Over extends K{select_dapai(i){const w=this._suanpai.suan_weixian_all(this.shoupai._bingpai);if(w){let b,m=Infinity;for(const p of this.get_dapai(this.shoupai))if(w(p)<m){m=w(p);b=p}return b}return super.select_dapai(i)}}
const ask=(Cls,v,l)=>C.idx(C.seatPlayer(Cls,v,l).select_dapai());
module.exports={ask,LIST:{不看立直:NoDef,不算宝牌:NoDora,不看场上已见牌:NoVis,过度弃和:Over}};
