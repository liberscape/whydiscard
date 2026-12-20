'use strict';
const C = require('./core');
const T = p => {
  const s = p[0],
    n = p[1];
  if (s == 'z') return 'ESWNPFC'[n - 1];
  return n == '0' ? '5' + s + 'r' : n + s;
};
const DIR = { '+': 1, '=': 2, '-': 3 };
// 内部格式(l=本局座位,0为亲) -> mjai 事件(某座位视角)
function toMjai(msgs, l) {
  const q = msgs[0].qipai,
    ja = q.jushu,
    id = k => (k + ja) % 4;
  const out = [{ type: 'start_game', names: ['a', 'b', 'c', 'd'] }];
  const te = [0, 1, 2, 3].map(() => Array(13).fill('?'));
  {
    const h = [];
    for (const s of q.shoupai[l].match(/[mpsz]\d+/g)) for (const n of s.slice(1)) h.push(T(s[0] + n));
    te[id(l)] = h;
  }
  const sc = [0, 0, 0, 0];
  for (let k = 0; k < 4; k++) sc[id(k)] = q.defen[k];
  out.push({
    type: 'start_kyoku',
    bakaze: 'ESWN'[q.zhuangfeng],
    dora_marker: T(q.baopai),
    kyoku: ja + 1,
    honba: q.changbang,
    kyotaku: q.lizhibang,
    oya: ja,
    scores: sc,
    tehais: te,
  });
  let last = null;
  for (const m of msgs.slice(1)) {
    if (m.zimo || m.gangzimo) {
      const z = m.zimo || m.gangzimo;
      out.push({ type: 'tsumo', actor: id(z.l), pai: z.p ? T(z.p) : '?' });
    } else if (m.dapai) {
      const d = m.dapai,
        r = /\*/.test(d.p);
      if (r) out.push({ type: 'reach', actor: id(d.l) });
      out.push({ type: 'dahai', actor: id(d.l), pai: T(d.p), tsumogiri: /_/.test(d.p) });
      if (r) out.push({ type: 'reach_accepted', actor: id(d.l) });
      last = d;
    } else if (m.fulou) {
      const f = m.fulou,
        s = f.m[0],
        i = f.m.search(/[\+\=\-]/),
        ds = f.m.slice(1, i),
        c = ds[ds.length - 1];
      let called = -1; // 被叫牌=方向符前一位
      const all = f.m.slice(1).replace(/[\+\=\-]/, '');
      const ci = i - 2;
      const cons = [...all].filter((_, j) => j != ci).map(n => T(s + n));
      const pai = T(s + all[ci]);
      const v = x => (x == '0' ? 5 : +x);
      const same = [...all].every(n => v(n) == v(all[0]));
      out.push({
        type: same ? (all.length == 4 ? 'daiminkan' : 'pon') : 'chi',
        actor: id(f.l),
        target: id((f.l + DIR[f.m[i]]) % 4),
        pai,
        consumed: cons,
      });
    } else if (m.gang) {
      const g = m.gang,
        s = g.m[0];
      if (/^[mpsz]\d{4}$/.test(g.m)) out.push({ type: 'ankan', actor: id(g.l), consumed: [...g.m.slice(1)].map(n => T(s + n)) });
      else
        out.push({
          type: 'kakan',
          actor: id(g.l),
          pai: T(s + g.m.slice(-1)),
          consumed: g.m
            .slice(1, -1)
            .replace(/[\+\=\-]/, '')
            .split('')
            .map(n => T(s + n)),
        });
    } else if (m.kaigang) out.push({ type: 'dora', dora_marker: T(m.kaigang.baopai) });
  }
  return { id: id(l), ev: out };
}
module.exports = { toMjai, T };
