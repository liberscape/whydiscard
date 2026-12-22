"use strict";
// 整局逐步回放：四家的信息全部可见，每条事件之后的牌桌各一份，界面据此一步一步地走。
// 座位一律按“相对你”排：0 自家、1 下家、2 对面、3 上家。牌名用 mjai 写法。
const { Board } = require('@kobalab/majiang-core'), { T } = require('./mjai'), { meld } = require('./table'), { scores } = require('./score');
const WIND = '东南西北';

function seat(b, k) {
  const sp = b.shoupai[k], river = b.he[k]._pai;
  const zimo = sp._zimo && sp._zimo.length == 2 ? sp._zimo : null;   // 副露之后 _zimo 是副露本身，不算摸到的牌
  const hand = [];
  for (const g of sp.toString().split(',')[0].match(/[mpsz]\d+/g) || []) for (const n of g.slice(1)) hand.push(T(g[0] + n));
  if (zimo) hand.pop();                                           // toString 把刚摸的牌放在最后
  return {
    score: b.defen[b.player_id[k]], riichi: river.some(x => /\*/.test(x)), hand, drawn: zimo ? T(zimo) : null,
    melds: sp._fulou.map(meld), river: river.map(x => ({ t: T(x), tsumogiri: /_/.test(x), riichi: /\*/.test(x), called: /[\+\=\-]/.test(x) })),
  };
}

// 这一步发生了什么。who 是相对座位
function what(m, rel) {
  if (m.qipai) return { type: 'qipai' };
  if (m.zimo || m.gangzimo) { const z = m.zimo || m.gangzimo; return { type: m.zimo ? 'zimo' : 'gangzimo', who: rel(z.l), t: T(z.p) }; }
  if (m.dapai) return { type: 'dapai', who: rel(m.dapai.l), t: T(m.dapai.p), tsumogiri: /_/.test(m.dapai.p), riichi: /\*/.test(m.dapai.p) };
  if (m.fulou) {
    const f = m.fulou.m, n = f.match(/\d/g).map(x => x == '0' ? '5' : x);
    return { type: n.length == 4 ? 'minkan' : n.every(x => x == n[0]) ? 'pon' : 'chi', who: rel(m.fulou.l), t: T(f[0] + f.match(/\d(?=[\+\=\-])/)[0]) };
  }
  if (m.gang) { const g = m.gang.m; return { type: /[\+\=\-]/.test(g) ? 'kakan' : 'ankan', who: rel(m.gang.l), t: T(g[0] + g.slice(-1)) }; }
  if (m.kaigang) return { type: 'kaigang', t: T(m.kaigang.baopai) };
  return { type: 'other' };
}

function replay(round, l) {
  const q = round.ev[0].qipai, J = round.J, rel = k => (k - l + 4) % 4, abs = r => (J + (l + r) % 4) % 4;   // 雀魂座位 = (本局座位 + 局数) % 4
  const b = new Board({ title: '', player: ['', '', '', ''], qijia: 0 });
  const steps = round.ev.map(m => {
    for (const k of ['qipai', 'zimo', 'gangzimo', 'dapai', 'fulou', 'gang', 'kaigang']) if (m[k]) { b[k == 'gangzimo' ? 'zimo' : k](m[k]); break; }
    return { what: what(m, rel), seats: [0, 1, 2, 3].map(r => seat(b, (l + r) % 4)), left: b.shan.paishu, indicators: b.shan.baopai.map(T), kyotaku: b.lizhibang };
  });
  const res = round.res || { type: '途中流局' }, start = [0, 1, 2, 3].map(r => q.defen[(l + r) % 4]);
  const end = { type: res.type, delta: [0, 0, 0, 0] };
  if (res.type == '和') {
    end.delta = [0, 1, 2, 3].map(r => res.delta[abs(r)]);
    const got = scores(b, round);
    end.win = res.win.map((w, i) => ({ who: rel((w.seat - J + 4) % 4), tsumo: w.tsumo, t: T(w.pai[1] + w.pai[0]), score: got[i] }));
    if (end.win.some(w => !w.tsumo)) {                            // 荣和：最后一次打牌（或被抢的加杠）的那家放铳
      let j = round.ev.length - 1;
      while (j > 0 && !round.ev[j].dapai && !round.ev[j].gang) j--;
      end.dealin = rel((round.ev[j].dapai || round.ev[j].gang).l);
      end.dealinStep = j;
    }
  } else if (res.type == '荒牌流局' && res.delta && res.delta.length == 4) end.delta = [0, 1, 2, 3].map(r => res.delta[abs(r)]);
  if (!res.fin && res.why != 5) b.lizhi();                         // 流局时最后一家的立直也成立（如四家立直）；三家和了时宣言牌被荣和，不成立
  end.scores = res.fin ? [0, 1, 2, 3].map(r => res.fin[abs(r)]) : [0, 1, 2, 3].map(r => b.defen[b.player_id[(l + r) % 4]] + end.delta[r]);
  return {
    name: round.name, round: WIND[q.zhuangfeng] + (q.jushu + 1) + '局', honba: q.changbang,
    seats: [0, 1, 2, 3].map(r => ({ wind: WIND[(l + r) % 4], dealer: (l + r) % 4 == 0 })), start, steps, end,
  };
}
module.exports = { replay };
