'use strict';
// 改牌谱。两层：内部事件层（牌、立直）和 mjai 层（点数、亲家、场次）。所有结果必须过 validate。
const C = require('./core'),
  { M } = C,
  { toMjai, T } = require('./mjai'),
  W = require('./flow'),
  { nm } = require('./render'),
  { rng, newest, pickDealerShift, numberMarks, setMarks, setScores } = require('./common');
const REL = ['自家', '下家', '对面', '上家'];
const IN = x => {
  const z = { E: 'z1', S: 'z2', W: 'z3', N: 'z4', P: 'z5', F: 'z6', C: 'z7' };
  return z[x] || (x.length == 3 ? x[1] + '0' : x[1] + x[0]);
}; // mjai 牌名 -> 内部
/** 在进攻的是哪几家：立直的；没有人立直时，是副露三组以上的（多半已经听牌） */
function threats(v, l) {
  const rs = C.riichiSeats(v, l).map(x => x[0]);
  return rs.length ? rs : [1, 2, 3].map(k => (l + k) % 4).filter(k => v.filter(m => m.fulou && m.fulou.l == k).length >= W.THREAT);
}
// 朴素危险度（对在进攻的各家取最大）：0 现物，1-3 较安全（字牌/筋），4-9 无筋，越大越危险
function danger(v, l) {
  const s = C.seatPlayer(C.Seat, v, l),
    cnt = C.seenCount(v, l),
    who = threats(v, l);
  return x => {
    let m = 0;
    for (const k of who) {
      const g = s.gen[k];
      let d;
      if (g.has(x)) d = 0;
      else if (x >= 27) d = cnt[x] >= 3 ? 1 : cnt[x] == 2 ? 2 : 4;
      else {
        const n = (x % 9) + 1,
          lo = n >= 4 ? g.has(x - 3) : null,
          hi = n <= 6 ? g.has(x + 3) : null;
        if (n <= 3) d = hi ? (n == 1 ? 1 : n == 2 ? 2 : 3) : n == 1 ? 5 : n == 2 ? 6 : 7;
        else if (n >= 7) d = lo ? (n == 9 ? 1 : n == 8 ? 2 : 3) : n == 9 ? 5 : n == 8 ? 6 : 7;
        else d = lo && hi ? 2 : lo || hi ? 7 : 9;
      }
      m = Math.max(m, d);
    }
    return m;
  };
}
const sk = (j, g) => ({ id: j.id, ev: j.ev.map(e => (e.type == 'start_kyoku' ? g({ ...e }) : e)) });
function shiftSeats(j, k) {
  const f = a => (a + k) % 4;
  return {
    id: f(j.id),
    ev: j.ev.map(e => {
      e = { ...e };
      if ('actor' in e) e.actor = f(e.actor);
      if ('target' in e) e.target = f(e.target);
      if (e.type == 'start_kyoku') {
        const s = [],
          t = [];
        for (let i = 0; i < 4; i++) {
          s[f(i)] = e.scores[i];
          t[f(i)] = e.tehais[i];
        }
        e.scores = s;
        e.tehais = t;
      }
      return e;
    }),
  };
}
const shiftRound = (j, k, wind) =>
  sk(shiftSeats(j, k), e => {
    e.oya = (e.oya + k) % 4;
    e.kyoku = e.oya + 1;
    if (wind) e.bakaze = wind;
    return e;
  }); // 亲家关系不变，只挪局数。wind：连场风也换（只有进了延长赛以后用）
const flat = j =>
  sk(j, e => {
    const a = (100000 - 1000 * e.kyotaku) / 4;
    e.scores = [a, a, a, a];
    return e;
  });
/** 自己手里有哪几种牌；切掉任何一张之后的全部进张（轮到别人时是现在的进张）。mjai 写法 */
function hold(p) {
  const own = C.SU.flatMap(s => p.shoupai._bingpai[s].flatMap((n, i) => (i && n ? [T(s + i)] : []))),
    ds = p.get_dapai(p.shoupai) || [],
    hands = ds.length ? ds.map(x => p.shoupai.clone().dapai(x.slice(0, 2))) : [p.shoupai];
  return [own, [...new Set(hands.flatMap(h => M.Util.tingpai(h) || []))].map(T)];
}
/** 在 mjai 事件上改：f(从 start_kyoku 起的事件) → 事件或 null */
const onEvents = (j, f) => (ev => ev && { id: j.id, ev: [j.ev[0], ...ev] })(f(j.ev.slice(1)));
// ---- 标准要素：自动判断这一手适用哪些，并返回“剥离任意子集”的函数 ----
// flow：要不要连“某家副露”和“巡目”一起算（设置里能关）。它们总是排在最后，所以不算它们的结果就是前面那几种组合
// threat：没有人立直时，副露三组以上的那家是亲家，要不要算（也跟着设置走）
// since6、since7：0.6.0、0.7.0 起才有的拆法。以前存下来的记录里没有它们，回看时关掉，要素和数值才对得上
// east：东风战，而且主 AI 知道（只有 Miai）。别的 AI 都当成半庄，东场对它们来说离终局还远，拆出来没有意义
function factors(v, l, { flow = true, threat = true, since6 = true, since7 = true, east = false } = {}) {
  const q = v[0].qipai,
    rs = C.riichiSeats(v, l).map(x => x[0]),
    who = since6 ? threats(v, l) : rs;
  const p = C.seatPlayer(M.Player, v, l),
    B = p.shoupai._bingpai;
  const F = rs.map(s => REL[(s - l + 4) % 4] + '立直');
  if (q.defen.some(x => Math.abs(x - 25000) >= 3000)) F.push('点数状况');
  // 西入（东风战是南入）以后每一局都可能是最后一局，挪到西 1 局等于没挪，要当作南 1 局（东风战是东 1 局）
  const last = east ? 0 : 1, // 正常打到哪个场风
    over = q.zhuangfeng > last;
  if (over ? since6 : q.zhuangfeng == last && q.jushu >= 1) F.push('接近终局');
  // 换亲家时，新亲家不能是自己或在进攻的家，且自己新旧自风都不能是手牌或副露里的对子/刻子/杠（否则凭空多/少役牌）
  const windCount = w =>
    B.z[w + 1] +
    p.shoupai._fulou.filter(f => f[0] == 'z' && f[1] == String(w + 1)).reduce((n, f) => n + (f.match(/\d/g) || []).length, 0);
  const k1 = pickDealerShift(4, l, who, 0, w => windCount(w) >= 2);
  if (k1) {
    if (l == 0) F.push('自己是亲家');
    else if (rs.includes(0)) F.push('立直家是亲家');
    else if (threat && who.includes(0)) F.push('副露家是亲家');
  }
  const ds = p.shan.baopai.map(b => C.idx(M.Shan.zhenbaopai(b)));
  const meldTiles = p.shoupai._fulou.flatMap(f => (f.match(/\d/g) || []).map(d => C.idx(f[0] + d)));
  const own = t => B['mpsz'[(t / 9) | 0]][(t % 9) + 1] || meldTiles.includes(t);
  const gold = ds.some(own) || B.m[0] || B.p[0] || B.s[0] || p.shoupai._fulou.some(m => /0/.test(m));
  if (gold) F.push('手里的宝牌');
  const [mine, need] = hold(p),
    j0 = flow && toMjai(v, l),
    extra = flow ? W.flow(j0.ev.slice(1), j0.id, 4, mine, need, s => REL[(s - j0.id + 4) % 4]) : { F: [], turn: null, adds: [] };
  F.push(...extra.F);
  const seen = C.seenCount(v, l),
    swaps = gold ? roomy(C.doraSwaps(v, l, rng(5), [...mine, ...need].map(IN)), t => seen[C.idx(t)] + extra.adds.filter(x => IN(x) == t).length) : [],
    bare = swaps.length ? C.noDora(v, l, swaps[0]) : null;
  // 换场风会让那两种风牌的役变样：自己手里有，或者有人亮出来了，就不能这样换
  const winds = [last, q.zhuangfeng],
    windy = over && (winds.some(w => windCount(w)) || p.model.shoupai.some(s => s._fulou.some(f => f[0] == 'z' && winds.includes(f[1] - 1))));
  const strip = S => {
    const plain = S.includes('手里的宝牌');
    if ((plain && !bare) || (windy && S.includes('接近终局'))) return null;
    const m = C.clone(plain ? bare : v);
    for (const s of rs)
      if (S.includes(REL[(s - l + 4) % 4] + '立直'))
        for (const e of m) if (e.dapai && e.dapai.l == s) e.dapai.p = e.dapai.p.replace('*', '');
    if (C.ok(m, l)) return null;
    let j = toMjai(m, l);
    if (plain) numberMarks(j.ev);
    if (extra.F.some(f => S.includes(f)) && !(j = onEvents(j, ev => extra.strip(ev, S)))) return null;
    if (S.includes('点数状况')) j = flat(j);
    if (S.some(f => f.endsWith('是亲家'))) j = shiftSeats(j, k1);
    if (S.includes('接近终局')) j = shiftRound(j, (4 - q.jushu) % 4, over && 'ES'[last]);
    if (since7 && S.includes('点数状况')) j = setScores(j, 4);
    return plain ? setMarks(j, swaps.map(w => w.map(T))) : j;
  };
  return { F, strip, ...(extra.turn ? { turn: extra.turn } : {}) };
}
/** 去掉副露时会补打几张牌：留下和它们放在一起也不会超过 4 张的那几套指示牌。一套也不剩就照原样，由 buildCombos 去取舍 */
const roomy = (swaps, used) => {
  const ok = swaps.filter(w => w.every(t => used(t) < 4));
  return ok.length ? ok : swaps;
};
// ---- 自由改动：给 LLM 用的接口。edits 为数组，牌用 mjai 写法（3m 5pr E S W N P F C）----
//  {op:'river', who:'对面', index:3, to:'3p'}   把某家牌河第 index 张(0起,含被鸣走的)换成 to
//  {op:'hand', from:'8s', to:'6s'}             换掉自己手里的一张（优先改最近摸到的）
//  {op:'dora', indicator:'5m'}                 改第一张宝牌指示牌
//  {op:'scores', values:[自家,下家,对面,上家]}    改开局点数，合计须为 100000-供托
//  {op:'unriichi', who:'上家'} / {op:'flat_scores'} / {op:'round_start'}(挪到本场风第1局)
//  {op:'closed', who:'对面'}                    当作某家没有鸣过牌（几组都行，暗杠不算）
//  {op:'earlier', turns:3}                     当作还早几巡：手牌、进张和每张牌的安全程度都不变
//  {op:'strip', names:['点数状况','接近终局']}  剥离标准要素，名字须是 factors() 列出的；不能和别的改动混用
// 参数写错必须报错：否则会悄悄改到别家或改出别的牌，结论就错了
const tileOk = x => /^([1-9][mps]|5[mps]r|[ESWNPFC])$/.test(x);
function check(e, v, l) {
  const need = { river: ['to'], hand: ['from', 'to'], dora: ['indicator'] }[e.op] || [];
  for (const k of need) if (!tileOk(e[k])) throw Error(`${k} 不是有效的牌：${e[k]}（写法如 3m、5pr、E）`);
  if (e.op == 'river' || e.op == 'unriichi' || e.op == 'closed') {
    if (!REL.includes(e.who)) throw Error(`who 只能是 ${REL.join('、')}，收到 ${e.who}`);
  }
  if (e.op == 'river' && !(Number.isInteger(e.index) && e.index >= 0)) throw Error('index 要从 0 开始的整数');
  if (e.op == 'unriichi' && !C.riichiSeats(v, l).some(([s]) => s == (l + REL.indexOf(e.who)) % 4))
    throw Error(e.who + '没有立直，不用去掉');
  if (e.op == 'closed' && !(e.who != '自家' && v.some(m => m.fulou && m.fulou.l == (l + REL.indexOf(e.who)) % 4))) throw Error(e.who + '没有副露，不用去掉');
  if (e.op == 'earlier' && !(Number.isInteger(e.turns) && e.turns > 0)) throw Error('turns 要大于 0 的整数');
  if (e.op == 'scores' && !(Array.isArray(e.values) && e.values.length == 4 && e.values.every(Number.isInteger)))
    throw Error('values 要有自家、下家、对面、上家四个整数');
  if (e.op == 'scores') {
    if (e.values.some(x => x < 0 || x % 100)) throw Error('点数不能是负数，并且要是 100 的倍数');
    for (let s = 0; s < 4; s++)
      if (v.some(m => m.dapai && m.dapai.l == s && /\*/.test(m.dapai.p)) && e.values[(s - l + 4) % 4] < 1000)
        throw Error(REL[(s - l + 4) % 4] + '已经立直，开局点数不能少于 1000');
  }
}
function stripOnly(v, l, edits, opts) {
  if (edits.length > 1) throw Error('strip 不能和别的改动混用；要去掉几项就都写进 names');
  const names = edits[0].names,
    { F, strip } = factors(v, l, opts);
  if (!Array.isArray(names) || !names.length) throw Error('strip 要写 names');
  for (const n of names) if (!F.includes(n)) throw Error(`这一手不能剥离“${n}”，可以剥离的是：${F.join('、') || '没有'}`);
  const j = strip(names);
  if (!j) throw Error('这几项在这一手里没法干净地去掉');
  return j;
}
/** opts：剥离标准要素时用哪种拆法，同 factors */
function apply(v, l, edits, opts = {}) {
  if (!Array.isArray(edits) || !edits.length) throw Error('没有写要改什么');
  if (edits.some(e => e.op == 'strip')) return stripOnly(v, l, edits, opts);
  const m = C.clone(v),
    late = [];
  for (const e of edits) {
    check(e, v, l);
    if (e.op == 'river') {
      const k = (l + REL.indexOf(e.who)) % 4;
      let n = -1,
        hit = false;
      for (let i = 0; i < m.length; i++) {
        const d = m[i].dapai;
        if (d && d.l == k && ++n == e.index) {
          if (C.called(m, i)) throw Error('这张牌被鸣走了，不能换');
          d.p = IN(e.to) + d.p.slice(2);
          hit = true;
          break;
        }
      }
      if (!hit) throw Error('牌河没有这一张');
    } else if (e.op == 'hand') {
      const a = IN(e.from),
        b = IN(e.to);
      const g = {};
      for (const x of m[0].qipai.shoupai[l].match(/[mpsz]\d+/g)) g[x[0]] = [...x.slice(1)];
      const i = (g[a[0]] || []).indexOf(a[1]);
      // 0 是配牌，其余是第几个事件摸到的
      const at = newest([
        ...(g[a[0]] || []).filter(n => n == a[1]).map(() => ({ at: 0 })),
        ...m.flatMap((x, n) => {
          const z = x.zimo || x.gangzimo,
            [d, f, k] = ['dapai', 'fulou', 'gang'].map(t => (x[t] && x[t].l == l ? x[t] : null));
          if (z) return z.l == l && z.p == a ? [{ at: n }] : [];
          if (d) return d.p.slice(0, 2) == a ? [{ n: 1, drawn: /_/.test(d.p) }] : [];
          const s = f ? f.m.replace(/\d[\+\=\-]/, '') : k ? k.m.replace(/^(.).*[\+\=\-]/, '$1') : ''; // 从手里拿出来的那几张
          return s[0] == a[0] ? [{ n: s.split(a[1]).length - 1 }] : [];
        }),
      ]);
      if (at == null) throw Error('手里没有 ' + e.from);
      if (at) (m[at].zimo || m[at].gangzimo).p = b;
      else {
        g[a[0]].splice(i, 1);
        (g[b[0]] = g[b[0]] || []).push(b[1]);
        const val = x => (x == '0' ? 5 : +x);
        m[0].qipai.shoupai[l] = [...'mpsz']
          .filter(s => g[s] && g[s].length)
          .map(s => s + g[s].sort((x, y) => val(x) - val(y) || (y == '0') - (x == '0')).join(''))
          .join('');
      }
    } else if (e.op == 'dora') m[0].qipai.baopai = IN(e.indicator);
    else if (e.op == 'unriichi') {
      const k = (l + REL.indexOf(e.who)) % 4;
      for (const x of m) if (x.dapai && x.dapai.l == k) x.dapai.p = x.dapai.p.replace('*', '');
    } else if (['scores', 'flat_scores', 'round_start', 'closed', 'earlier'].includes(e.op)) late.push(e);
    else throw Error('不认识的改动 ' + e.op);
  }
  const w = C.ok(m, l);
  if (w) throw Error('改出来的牌谱不合法：' + w.replace(/[mps]\d|z[1-7]/g, nm));
  let j = toMjai(m, l);
  const flow = late.filter(e => e.op == 'closed' || e.op == 'earlier');
  if (flow.length) j = onEvents(j, ev => rewind(ev, j.id, 4, ...hold(C.seatPlayer(M.Player, m, l)), flow, REL));
  for (const e of late) {
    if (flow.includes(e)) continue;
    if (e.op == 'flat_scores') j = flat(j);
    else if (e.op == 'round_start') j = shiftRound(j, (4 - v[0].qipai.jushu) % 4);
    else {
      {
        const want = 100000 - 1000 * v[0].qipai.lizhibang;
        if (e.values.reduce((a, b) => a + b) != want) throw Error('四家点数合计应为 ' + want);
      }
      j = sk(j, x => {
        x.scores = [...x.scores];
        e.values.forEach((s, k) => (x.scores[(j.id + k) % 4] = s));
        return x;
      });
    }
  }
  return isFlat(late, opts) ? setScores(j, 4) : j;
}
/** 最后的点数是不是拉平的（没有再写成别的点数） */
const isFlat = (late, { since7 = true }) => (late.filter(e => /scores/.test(e.op)).at(-1) || {}).op == 'flat_scores' && since7;
/** 自由改动里的“某家没有鸣过牌”和“还早几巡”。三人麻将也用 */
function rewind(ev, me, n, own, need, edits, rel) {
  let out = ev;
  for (const e of edits.filter(x => x.op == 'earlier')) {
    const from = W.turnOf(out, me),
      p = W.planEarlier(out, me, n, own, need, Math.max(1, from - e.turns), 1);
    if (!p || p.from - p.to < e.turns) throw Error(p ? `这一手最多只能当作早 ${p.from - p.to} 巡` : '这一手没法当作更早的巡目');
    out = W.earlier(out, p, me, n);
  }
  for (const e of edits.filter(x => x.op == 'closed')) {
    const s = (me + rel.indexOf(e.who)) % n,
      f = W.planClosed(out, me, s, n, own, need);
    if (!f) throw Error(e.who + '的副露在这一手里没法干净地去掉');
    out = W.closed(out, me, s, n, f);
  }
  if (!W.sound(ev, out, me, n)) throw Error('改完以后牌山的牌不够了');
  return out;
}
// 如果 tile 是每个进攻的家（见 threats）的现物：在还没现物的那几家牌河里换掉一张。换哪一张会带来一点波动，所以给出几种换法，由调用方取平均。
// keep：另一边的牌。它们和同筋的牌不能换掉，否则另一边的安全程度也跟着变，就看不出是哪件事的作用了
function safer(v, l, tile, keep, most = 3) {
  const t = C.idx(IN(tile)),
    kept = keep.filter(tileOk).map(x => C.idx(IN(x))),
    s = C.seatPlayer(C.Seat, v, l),
    riichi = C.riichiSeats(v, l).length > 0,
    who = threats(v, l).filter(k => !s.gen[k].has(t));
  const near = x => kept.some(y => x == y || (x < 27 && y < 27 && ((x / 9) | 0) == ((y / 9) | 0) && Math.abs(x - y) == 3));
  const slots = who.map(k => v.flatMap((m, i) => (m.dapai && m.dapai.l == k && !/\*/.test(m.dapai.p) && !C.called(v, i) && !near(C.idx(m.dapai.p)) ? [i] : [])));
  const all = [];
  if (who.length && slots.every(o => o.length)) {
    const seen = new Set();
    for (let n = 0; n < most; n++) {
      const at = slots.map(o => o[Math.floor((n * o.length) / most)]);
      if (seen.has(at.join())) continue;
      seen.add(at.join());
      const m = C.clone(v);
      for (const i of at) m[i].dapai.p = C.tile(t) + m[i].dapai.p.slice(2);
      if (!C.ok(m, l)) all.push(toMjai(m, l));
    }
  }
  // 多家立直且各换一张撞到 4 张上限（或某家没有可换牌）时：退而在全部立直宣言之后的任意别家打牌里只换 1 张（立直后共同现物）
  if (riichi && who.length > 1 && !all.length) {
    const after = Math.max(...who.map(k => v.findIndex(m => m.dapai && m.dapai.l == k && /\*/.test(m.dapai.p))));
    const shared = v.flatMap((m, i) => (i > after && m.dapai && m.dapai.l != l && !/\*/.test(m.dapai.p) && !C.called(v, i) && !near(C.idx(m.dapai.p)) ? [i] : []));
    const seen = new Set();
    for (let n = 0; n < most && shared.length; n++) {
      const i = shared[Math.floor((n * shared.length) / most)];
      if (seen.has(i)) continue;
      seen.add(i);
      const m = C.clone(v);
      m[i].dapai.p = C.tile(t) + m[i].dapai.p.slice(2);
      if (!C.ok(m, l)) all.push(toMjai(m, l));
    }
  }
  return { who: who.map(k => REL[(k - l + 4) % 4]), all };
}
module.exports = { factors, apply, rewind, isFlat, hold, roomy, threats, danger, safer, newest, REL, rng };
