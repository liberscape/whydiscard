'use strict';
require('./fast'); // 换上等价但更快的向听计算
const M = require('@kobalab/majiang-core'),
  { doraSwaps: swaps, odd } = require('./common');
const RULE = M.rule();
const SU = ['m', 'p', 's', 'z'];
const idx = p => ({ m: 0, p: 9, s: 18, z: 27 })[p[0]] + (+p[1] || 5) - 1;
const tile = i => (i < 27 ? SU[(i / 9) | 0] + ((i % 9) + 1) : 'z' + (i - 26));
const clone = x => JSON.parse(JSON.stringify(x));
// ---- 座位视角 ----
function view(round, l, upto) {
  // round: 完整事件; 只保留 l 家看得见的信息
  const out = [];
  for (let i = 0; i <= upto; i++) {
    const e = clone(round[i]);
    if (e.qipai) e.qipai.shoupai = e.qipai.shoupai.map((s, k) => (k == l ? s : ''));
    if (e.zimo && e.zimo.l != l) e.zimo.p = '';
    if (e.gangzimo && e.gangzimo.l != l) e.gangzimo.p = '';
    out.push(e);
  }
  return out;
}
const kaijuMsg = id => ({ kaiju: { id, rule: RULE, title: '', player: ['', '', '', ''], qijia: 0 } });
// qijia=0 时 l = (id - jushu + 4)%4 => id=(l+jushu)%4
function seatPlayer(Cls, msgs, l) {
  const q = msgs[0].qipai;
  const id = (l + q.jushu) % 4;
  const p = new Cls();
  p.action(kaijuMsg(id));
  for (const m of msgs) p.action(m);
  return p;
}
// ---- 合法性检查：从该视角能发现的一切矛盾 ----
function validate(msgs, l) {
  const seen = {};
  const red = {};
  const wit = p => {
    const k = p[0] + (+p[1] || 5);
    seen[k] = (seen[k] || 0) + 1;
    if (seen[k] > 4) throw `第5张${k}`;
    if (p[1] == '0') {
      red[k] = (red[k] || 0) + 1;
      if (red[k] > 1) throw `第2张赤${k}`;
    }
  };
  const lizhi = [0, 0, 0, 0];
  let last = null,
    draw = [null, null, null, null],
    turn = -1;
  const p = new M.Player();
  const q = msgs[0].qipai;
  p.action(kaijuMsg((l + q.jushu) % 4));
  q.baopai && wit(q.baopai);
  for (const s of q.shoupai[l].match(/[mpsz]\d+/g)) for (const n of s.slice(1)) wit(s[0] + n);
  const total = q.defen.reduce((a, b) => a + b) + 1000 * q.lizhibang;
  if (total != 100000) throw odd(total, 4);
  for (const m of msgs) {
    if (m.zimo || m.gangzimo) {
      const z = m.zimo || m.gangzimo;
      if (z.l == l) wit(z.p);
      draw[z.l] = z.p || '?';
      turn = z.l;
    }
    if (m.dapai) {
      const d = m.dapai;
      if (d.l != turn) throw '轮次不对';
      if (d.l == l) {
        const opt = p.get_dapai(p.shoupai) || [];
        if (!opt.some(o => o.slice(0, 2) == d.p.slice(0, 2))) throw `手里没有${d.p}`;
        if (/_/.test(d.p) && draw[l] != d.p.slice(0, 2)) throw '摸切标记不对';
      } else wit(d.p);
      if (lizhi[d.l] && !/_/.test(d.p)) throw '立直后手切';
      if (/\*/.test(d.p)) {
        if (lizhi[d.l]) throw '重复立直';
        if (p.model.defen[p.model.player_id[d.l]] < 1000) throw '点数不足1000立直';
        if (p.model.shoupai[d.l]._fulou.some(f => !/^[mpsz]\d{4}$/.test(f))) throw '副露后立直';
        lizhi[d.l] = 1;
      }
      last = d;
      draw[d.l] = null;
    }
    if (m.fulou) {
      const f = m.fulou;
      if (lizhi[f.l]) throw '立直后副露';
      const c = f.m[0] + f.m.match(/\d(?=[\+\=\-])/)[0];
      const dir = { '+': 1, '=': 2, '-': 3 }[f.m.match(/[\+\=\-]/)[0]];
      if (!last || last.p.slice(0, 2) != c || (f.l + dir) % 4 != last.l) throw '副露对不上弃牌';
      if (f.l != l) for (const n of f.m.match(/\d(?![\+\=\-])/g)) wit(f.m[0] + n);
      turn = f.l;
      last = null;
    }
    if (m.gang) {
      const g = m.gang;
      if (g.l != l) {
        if (/^[mpsz]\d{4}$/.test(g.m)) for (const n of g.m.slice(1)) wit(g.m[0] + n);
        else wit(g.m[0] + g.m.slice(-1));
      }
    }
    if (m.kaigang) wit(m.kaigang.baopai);
    p.action(m);
  }
  return true;
}
const ok = (msgs, l) => {
  try {
    validate(msgs, l);
    return null;
  } catch (e) {
    return String(e.message || e);
  }
};
// ---- 改牌谱 ----
const seenCount = (msgs, l) => {
  const c = Array(34).fill(0);
  const w = p => c[idx(p)]++;
  const q = msgs[0].qipai;
  w(q.baopai);
  for (const s of q.shoupai[l].match(/[mpsz]\d+/g)) for (const n of s.slice(1)) w(s[0] + n);
  for (const m of msgs) {
    if (m.zimo || m.gangzimo) {
      const z = m.zimo || m.gangzimo;
      if (z.l == l) w(z.p);
    }
    if (m.dapai && m.dapai.l != l) w(m.dapai.p);
    if (m.fulou && m.fulou.l != l) for (const n of m.fulou.m.match(/\d(?![\+\=\-])/g)) w(m.fulou.m[0] + n);
    if (m.gang && m.gang.l != l) {
      if (/^[mpsz]\d{4}$/.test(m.gang.m)) for (const n of m.gang.m.slice(1)) w(m.gang.m[0] + n);
      else w(m.gang.m[0] + m.gang.m.slice(-1));
    }
    if (m.kaigang) w(m.kaigang.baopai);
  }
  return c;
};
const called = (msgs, i) => !!(msgs[i + 1] && msgs[i + 1].fulou);
const riichiSeats = (msgs, l) => {
  const r = [];
  msgs.forEach((m, i) => {
    if (m.dapai && m.dapai.l != l && /\*/.test(m.dapai.p)) r.push([m.dapai.l, i]);
  });
  return r;
};
const kinds = Array.from({ length: 34 }, (_, i) => tile(i)),
  indicators = msgs => [msgs[0].qipai.baopai, ...msgs.flatMap(m => (m.kaigang ? [m.kaigang.baopai] : []))];
/** 当作“手里没有宝牌”时的几套指示牌，规则见 common.js 的 doraSwaps。avoid：自己手里有的牌和进张 */
function doraSwaps(msgs, l, rnd = Math.random, avoid = []) {
  const p = seatPlayer(M.Player, msgs, l),
    count = fs => {
      const n = Array(34).fill(0);
      for (const f of fs) for (const x of f.match(/\d/g)) n[idx(f[0] + x)]++;
      return n;
    };
  const own = count(p.shoupai._fulou),
    cnt = seenCount(msgs, l),
    dora = t => idx(M.Shan.zhenbaopai(t));
  for (const s of SU) for (let n = 1; n < p.shoupai._bingpai[s].length; n++) own[idx(s + n)] += p.shoupai._bingpai[s][n];
  const near = d => (d < 27 ? [-2, -1, 0, 1, 2].some(k => (d % 9) + k >= 0 && (d % 9) + k < 9 && own[d + k]) : own[d]);
  return swaps(indicators(msgs), kinds, { dora, held: d => own[d], fit: t => !near(dora(t)) && cnt[idx(t)] < 4, open: [0, 1, 2, 3].filter(k => k != l).map(k => count(p.model.shoupai[k]._fulou)), avoid }, rnd);
}
/**
 * 宝牌清零：指示牌换成 marks（doraSwaps 给的一套），自己手里和副露里的赤5换成普通5。
 * 赤5 每种花色只有一张，所以经过里写到它的地方全部一起换。已经打出去的赤5 不动：它可能被别家鸣走，算别家的打点
 */
function noDora(msgs, l, marks) {
  const p = seatPlayer(M.Player, msgs, l).shoupai,
    reds = SU.filter(s => s != 'z' && (p._bingpai[s][0] || p._fulou.some(f => f[0] == s && /0/.test(f)))),
    plain = x => (reds.includes(x[0]) ? x.replace(/0/g, '5') : x);
  const o = clone(msgs);
  let nth = 0;
  for (const m of o)
    if (m.qipai) {
      m.qipai.baopai = marks[nth++];
      m.qipai.shoupai[l] = m.qipai.shoupai[l].replace(/[mpsz]\d+/g, s => s[0] + [...plain(s).slice(1)].sort().join(''));
    } else if (m.kaigang) m.kaigang.baopai = marks[nth++];
    else for (const e of Object.values(m)) for (const k of ['p', 'm']) if (e[k]) e[k] = plain(e[k]);
  return o;
}
// 多记两样东西的牌桌：gen 是对每家的现物（自己切过的，以及立直后全场切出的），lz 是有没有立直
class Seat extends M.Player {
  qipai(q) {
    this.gen = [new Set(), new Set(), new Set(), new Set()];
    this.lz = [0, 0, 0, 0];
    super.qipai(q);
  }
  dapai(d) {
    const i = idx(d.p);
    for (let k = 0; k < 4; k++) if (k == d.l || this.lz[k]) this.gen[k].add(i);
    if (/\*/.test(d.p)) this.lz[d.l] = 1;
    super.dapai(d);
  }
}
module.exports = { M, SU, Seat, view, validate, ok, seatPlayer, idx, tile, clone, riichiSeats, seenCount, called, doraSwaps, noDora };
