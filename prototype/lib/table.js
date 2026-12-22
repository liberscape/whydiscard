"use strict";
// 把某个时点的牌桌整理成界面能直接画的结构。牌名用 mjai 写法（3m 5pr E S W N P F C）。
const C = require('./core'), { M } = C, { T } = require('./mjai'), { factors } = require('./edits');
const REL = ['自家', '下家', '对面', '上家'], WIND = '东南西北';

// 副露字符串 -> [{t:牌, rot:横放, back:背面}]。方向符跟在被叫的牌后面；加杠的牌写在最后，也横放
function meld(m) {
  const s = m[0], out = [];
  const concealed = !/[\+\=\-]/.test(m);
  for (const x of m.slice(1).match(/\d[\+\=\-]?/g)) out.push({ t: T(s + x[0]), rot: x.length == 2 });
  if (concealed) out[0].back = out[3].back = true;
  if (/[\+\=\-]\d$/.test(m) && out.length == 4) out[3].rot = true;
  return out;
}

function table(view, l, opts) {
  const p = C.seatPlayer(M.Player, view, l), m = p.model, q = view[0].qipai, last = view[view.length - 1], { F, strip } = factors(view, l, opts);
  const zimo = p.shoupai._zimo && p.shoupai._zimo.length == 2 ? p.shoupai._zimo : null;
  const hand = [];
  for (const g of p.shoupai.toString().split(',')[0].match(/[mpsz]\d+/g) || []) for (const n of g.slice(1)) hand.push(T(g[0] + n));
  if (zimo) hand.pop();                                           // toString 把刚摸的牌放在最后
  const seats = REL.map((rel, r) => {
    const k = (l + r) % 4, river = m.he[k]._pai;
    return {
      rel, wind: WIND[k], dealer: k == 0, score: m.defen[m.player_id[k]], riichi: river.some(x => /\*/.test(x)),
      melds: (r ? m.shoupai[k] : p.shoupai)._fulou.map(meld),
      river: river.map(x => ({ t: T(x), tsumogiri: /_/.test(x), riichi: /\*/.test(x), called: /[\+\=\-]/.test(x) })),
    };
  });
  return {
    round: WIND[m.zhuangfeng] + (m.jushu + 1) + '局', honba: m.changbang, kyotaku: m.lizhibang, left: m.shan.paishu,
    indicators: m.shan.baopai.map(T), dora: m.shan.baopai.map(b => T(M.Shan.zhenbaopai(b))),
    strippable: F.filter(f => strip([f])),                          // 这一手能剥离的标准要素
    hand, drawn: zimo ? T(zimo) : null, seats, startScores: REL.map((_, r) => q.defen[(l + r) % 4]),
    asked:
      last.dapai && last.dapai.l != l
        ? { who: REL[(last.dapai.l - l + 4) % 4], t: T(last.dapai.p) }
        : last.gang && last.gang.l != l
          ? { who: REL[(last.gang.l - l + 4) % 4], t: T(last.gang.m[0] + last.gang.m.slice(-1)), by: /[\+\=\-]/.test(last.gang.m) ? 'kakan' : 'ankan' }
          : null,
  };
}
module.exports = { table, meld };
