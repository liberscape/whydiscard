'use strict';
require('./fast'); // 换上等价但更快的向听计算
const M = require('@kobalab/majiang-core');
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
  if (q.defen.reduce((a, b) => a + b) + 1000 * q.lizhibang != 100000) throw '点数合计不对';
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
// 宝牌清零：换指示牌，让宝牌不在自己手里；自己的赤5换成普通5。找不到合适的指示牌时返回 null
function noDora(msgs, l, rnd = Math.random) {
  const p = seatPlayer(M.Player, msgs, l);
  const own = Array(34).fill(0);
  for (const s of SU) for (let n = 1; n < p.shoupai._bingpai[s].length; n++) own[idx(s + n)] += p.shoupai._bingpai[s][n];
  for (const f of p.shoupai._fulou) for (const n of f.match(/\d/g)) own[idx(f[0] + n)]++;
  const cnt = seenCount(msgs, l);
  const o = clone(msgs);
  const pick = old => {
    const c = [];
    for (let i = 0; i < 34; i++) {
      const ind = tile(i);
      const d = idx(M.Shan.zhenbaopai(ind));
      const near = d < 27 ? [-2, -1, 0, 1, 2].some(k => (d % 9) + k >= 0 && (d % 9) + k < 9 && own[d + k]) : own[d];
      if (!near && cnt[i] < 4 && ind != old) c.push(ind);
    }
    if (!c.length) return null;
    const x = c[(rnd() * c.length) | 0];
    cnt[idx(x)]++;
    return x;
  };
  const b = pick(o[0].qipai.baopai);
  if (!b) return null;
  o[0].qipai.baopai = b;
  for (const m of o)
    if (m.kaigang) {
      const k = pick();
      if (!k) return null;
      m.kaigang.baopai = k;
    }
  o[0].qipai.shoupai[l] = o[0].qipai.shoupai[l].replace(/[mpsz]\d+/g, s => s[0] + s.slice(1).replace(/0/g, '5').split('').sort().join(''));
  const fix = s => s.replace(/0/g, '5');
  for (const m of o) {
    if (m.zimo && m.zimo.l == l) m.zimo.p = fix(m.zimo.p);
    if (m.gangzimo && m.gangzimo.l == l) m.gangzimo.p = fix(m.gangzimo.p);
    if (m.dapai && m.dapai.l == l) m.dapai.p = fix(m.dapai.p);
    if (m.fulou && m.fulou.l == l) m.fulou.m = fix(m.fulou.m);
    if (m.gang && m.gang.l == l) m.gang.m = fix(m.gang.m);
  }
  // 自己被别人副露走/副露别人的赤5：对方弃牌也同步
  for (let i = 0; i < o.length; i++)
    if (o[i].fulou) {
      const f = o[i].fulou;
      const c = f.m.match(/\d(?=[\+\=\-])/)[0];
      let j = i - 1;
      while (j >= 0 && !o[j].dapai) j--;
      if (j >= 0 && o[j].dapai.p[1] != c) {
        if (f.l == l) o[j].dapai.p = o[j].dapai.p[0] + c + o[j].dapai.p.slice(2);
        else f.m = f.m.replace(/\d(?=[\+\=\-])/, o[j].dapai.p[1]);
      }
    }
  // 碰之后又加杠的，加杠里写的碰也要一致
  for (const { gang: g } of o) {
    const at = g ? g.m.search(/[\+\=\-]/) : -1;
    if (at < 0) continue;
    const five = x => x.replace(/0/g, '5'),
      pon = o.find(x => x.fulou && x.fulou.l == g.l && five(x.fulou.m) == five(g.m.slice(0, at + 1)));
    if (pon) g.m = pon.fulou.m + g.m.slice(at + 1);
  }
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
module.exports = { M, SU, Seat, view, validate, ok, seatPlayer, idx, tile, clone, riichiSeats, seenCount, called, noDora };
