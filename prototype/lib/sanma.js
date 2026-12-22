'use strict';
// 三人麻将的牌谱：读取、合法性检查、逐步回放、剥离要素、自由改动、役番符。
// 四人的代码建立在只支持四人的 majiang-core 上；这里直接在 mjai 事件上做，只借它的向听、进张、和牌计算。输出的写法和四人的各个模块相同。
// 规则：没有 2～8 万，没有吃，35000 点起，东南各 3 局，拔北算宝牌并补一张牌，指示牌 1万→9万→1万，自摸时少收一家（自摸损）。
// 座位 0 是东 1 局的亲家。拔北的事件是 kita，紧接着是同一家补牌的 tsumo。
const fs = require('fs'),
  { rng, newest, pickDealerShift, doraSwaps, numberMarks, setMarks, setScores, odd, illegal, guard } = require('./common'),
  { rewind, roomy, isFlat } = require('./edits'), // 同时启用更快的向听计算
  { Util, Shoupai } = require('@kobalab/majiang-core'),
  W = require('./flow'),
  { ruleOf, named, basic, up, LIMIT } = require('./score');
const FORMAT = 'majsoul-compact-3p-1',
  REL = ['自家', '下家', '上家'],
  WIND = '东南西北',
  START = 35000,
  LIVE = 55; // 配牌之后还能摸的牌：108 − 39 − 王牌 14
const HONOR = 'ESWNPFC',
  KINDS = ['1m', '9m', ...['p', 's'].flatMap(s => [1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => n + s)), ...HONOR];
const NM = { E: '东', S: '南', W: '西', N: '北', P: '白', F: '发', C: '中' };
const de = t => (t.length == 3 ? t.slice(0, 2) : t), // 赤5 → 普通5
  nm = t => NM[t] || (t[2] ? '赤5' : t[0]) + { m: '万', p: '饼', s: '索' }[t[1]],
  clone = x => JSON.parse(JSON.stringify(x)),
  count = (a, t) => a.filter(x => de(x) == t).length,
  isKan = e => ['ankan', 'kakan', 'daiminkan'].includes(e.type);
/** 指示牌 → 宝牌 */
function next(t) {
  if (t == '1m' || t == '9m') return t == '1m' ? '9m' : '1m';
  for (const ring of ['ESWN', 'PFC']) if (ring.includes(t)) return ring[(ring.indexOf(t) + 1) % ring.length];
  return (t[0] % 9) + 1 + t[1];
}

// ---------- 读牌谱 ----------
// 记号同四人的 majsoul.js，另有 B：拔北（_ 是刚摸到的那张）
const tl = s => (s[1] == 'z' ? HONOR[s[0] - 1] : s[0] == '0' ? '5' + s[1] + 'r' : s),
  tls = s => (String(s).match(/\d[mpsz]/g) || []).map(tl);
function parseRound(line) {
  const tk = line.trim().split(' ');
  const [ch, ju, ben, lb, sc, dora, ...hs] = tk[0].slice(1).split('|');
  const J = +ju,
    H = hs.map(tls),
    scores = sc.split(',').map(Number);
  if (H.length != 3 || scores.length != 3) throw Error('不是三人麻将的牌谱');
  const first = H[J].pop();
  if (H.some(h => h.length != 13)) throw RangeError('tiles ' + H.map(h => h.length).join('/')); // 配牌少了牌
  const ev = [
    { type: 'start_kyoku', bakaze: 'ESWN'[ch], dora_marker: tls(dora)[0], kyoku: J + 1, honba: +ben, kyotaku: +lb, oya: J, scores, tehais: H },
    { type: 'tsumo', actor: J, pai: first },
  ];
  let res = null,
    nd = 1;
  const pon = {};
  tk.forEach((raw, at) => {
    if (!at) return;
    const o = raw[0],
      dm = /^[TDGB]/.test(raw) ? raw.match(/d((?:\d[mpsz])+)$/) : null,
      k = dm ? raw.slice(0, dm.index) : raw,
      s = +k[1],
      fresh = dm ? tls(dm[1]).slice(nd) : [];
    nd += fresh.length;
    const flip = () => fresh.forEach(t => ev.push({ type: 'dora', dora_marker: t }));
    if (o == 'T') {
      flip();
      ev.push({ type: 'tsumo', actor: s, pai: tl(k.slice(2, 4)) });
    } else if (o == 'D') {
      const riichi = /\*/.test(k);
      if (riichi) ev.push({ type: 'reach', actor: s });
      ev.push({ type: 'dahai', actor: s, pai: tl(k.slice(2, 4)), tsumogiri: /_/.test(k) });
      if (riichi && (tk[at + 1] || '')[0] != 'H') ev.push({ type: 'reach_accepted', actor: s }); // 宣言牌被荣和时立直不成立
      flip();
    } else if (o == 'B') {
      ev.push({ type: 'kita', actor: s, pai: 'N' });
      flip();
    } else if (o == 'C') {
      const [a, ty, tt, fr] = k.slice(1).split(':'),
        t = tls(tt),
        ci = [...fr].findIndex(x => +x != +a);
      if (ty == '0') throw Error('三人麻将里出现了吃');
      if (ty == '1') pon[a + de(t[ci])] = t;
      ev.push({ type: ty == '2' ? 'daiminkan' : 'pon', actor: +a, target: +fr[ci], pai: t[ci], consumed: t.filter((_, i) => i != ci) });
    } else if (o == 'G') {
      const [a, ty, tt] = k.slice(1).split(':'),
        all = tls(tt),
        t = all[0],
        p = de(t);
      if (ty == '3') ev.push({ type: 'ankan', actor: +a, consumed: all.length == 4 ? all.sort((x, y) => y.length - x.length) : p[0] == '5' ? [p + 'r', p, p, p] : [p, p, p, p] }); // 天凤的写全四张：可能没有赤5
      else {
        if (!pon[a + p]) throw Error('加杠找不到对应的碰');
        ev.push({ type: 'kakan', actor: +a, pai: t, consumed: pon[a + p] });
      }
      flip();
    } else if (o == 'H') {
      const [d, x] = k.slice(1).split('>'),
        [fin, w] = x.split('=');
      res = {
        type: '和',
        delta: d.split(',').map(Number),
        fin: fin.split(',').map(Number),
        win: w.split('&').map(q => ({ seat: +q[1], tsumo: q[2] == 'z', pai: q.slice(3) })),
      };
    } else if (o == 'L') {
      const [why, seat] = k.slice(1).split('@').map(Number);
      res = { type: '途中流局', ...(why ? { why } : {}), ...(Number.isInteger(seat) ? { seat } : {}) };
    } else if (o == 'W') res = { type: '荒牌流局', delta: (k.slice(1).split('&')[0] || '').split(',').filter(Boolean).map(Number) };
    else if (o == '?') throw Error(`牌谱里有不认识的事件 ${raw.slice(1)}，多半是特殊规则的对局，暂不支持`); // 换牌、暗牌、血战……跳过它会分析出错的牌局
    else throw Error('不认识的记号 ' + raw);
  });
  return { ev, res, J, name: WIND[ch] + (J + 1) + '局' + (+ben ? ben + '本场' : '') };
}
function load(f) {
  const j = JSON.parse(fs.readFileSync(f, 'utf8'));
  const rule = ruleOf(j);
  return { uuid: j.uuid, names: j.names, rounds: j.rounds.map((r, i) => ({ ...guard(i, () => parseRound(r)), ura: tls((j.ura || [])[i] || ''), rule })) };
}
/** 界面走一步 = 一个事件；宣布立直、打出宣言牌、立直成立合起来算一步。返回每一步最后一个事件的下标 */
function stepEnds(ev) {
  const out = [];
  ev.forEach((e, i) => {
    if (e.type == 'reach_accepted' || (i && ev[i - 1].type == 'reach')) out.pop();
    out.push(i);
  });
  return out;
}

// ---------- 牌桌 ----------
/** 走一遍事件得到牌桌，顺带检查能发现的一切矛盾。me 是某一家时只看得见自己的手牌；不给就是三家都看得见（回放用） */
class Table {
  constructor(ev, me = null) {
    const k = ev[0];
    Object.assign(this, { me, start: k, oya: k.oya, left: LIVE, turn: null, last: null, declared: null, kyotaku: k.kyotaku, dora: [], seen: {}, red: {} });
    this.scores = [...k.scores];
    this.hand = k.tehais.map((h, s) => (this.knows(s) ? [...h] : null));
    this.drawn = [null, null, null];
    this.river = [[], [], []];
    this.melds = [[], [], []];
    this.kita = [0, 0, 0];
    this.lz = [0, 0, 0];
    this.gen = [new Set(), new Set(), new Set()]; // 对每一家的现物
    const total = k.scores.reduce((a, b) => a + b) + 1000 * k.kyotaku;
    if (total != START * 3) throw Error(odd(total, 3));
    this.flip(k.dora_marker);
    this.hand.forEach(h => h && h.forEach(t => this.see(t)));
    for (const e of ev.slice(1)) this.step(e);
  }
  knows(s) {
    return this.me == null || s == this.me;
  }
  flip(t) {
    this.see(t);
    this.dora.push(t);
  }
  see(t) {
    const k = de(t);
    if (!KINDS.includes(k)) throw Error('三人麻将没有 ' + nm(t));
    this.seen[k] = (this.seen[k] || 0) + 1;
    if (this.seen[k] > 4) throw Error('第5张' + nm(k));
    if (t != k) {
      this.red[k] = (this.red[k] || 0) + 1;
      if (this.red[k] > 1) throw Error('第2张赤' + nm(k));
    }
  }
  /** 亮出手里的几张。看不见他手牌的人，这时才第一次见到 */
  show(s, ts) {
    for (const t of ts) {
      if (!this.knows(s)) this.see(t);
      else {
        const i = this.hand[s].indexOf(t);
        if (i < 0) throw Error('手里没有 ' + nm(t));
        this.hand[s].splice(i, 1);
      }
    }
  }
  step(e) {
    const { type, actor: a } = e;
    if (type == 'tsumo') {
      if (--this.left < 0) throw Error('牌山没牌了');
      this.turn = a;
      this.drawn = [null, null, null];
      this.drawn[a] = e.pai;
      if (this.knows(a)) {
        this.see(e.pai);
        this.hand[a].push(e.pai);
      }
    } else if (type == 'dahai') {
      if (a != this.turn) throw Error('轮次不对');
      if (this.knows(a) && e.tsumogiri && this.drawn[a] != e.pai) throw Error('摸切标记不对');
      if (this.lz[a] && !e.tsumogiri) throw Error('立直后手切');
      this.show(a, [e.pai]);
      for (let s = 0; s < 3; s++) if (s == a || this.lz[s]) this.gen[s].add(de(e.pai));
      this.river[a].push({ t: e.pai, tsumogiri: !!e.tsumogiri, riichi: this.declared == a, called: false });
      this.drawn[a] = null;
      this.last = { who: a, t: e.pai };
    } else if (type == 'reach') {
      if (this.lz[a]) throw Error('重复立直');
      if (this.scores[a] < 1000) throw Error('点数不足1000立直');
      if (this.melds[a].some(m => m.type != 'ankan')) throw Error('副露后立直');
      this.declared = a;
    } else if (type == 'reach_accepted') {
      this.lz[a] = 1;
      this.declared = null;
      this.scores[a] -= 1000;
      this.kyotaku++;
    } else if (type == 'kita') {
      if (a != this.turn) throw Error('轮次不对');
      this.show(a, ['N']);
      this.kita[a]++;
      this.drawn[a] = null;
      for (let s = 0; s < 3; s++) if (this.lz[s] && s != a) this.gen[s].add('N'); // 没有被荣和，等于这张北过了
    } else if (type == 'pon' || type == 'daiminkan') {
      if (this.lz[a]) throw Error('立直后副露');
      if (!this.last || this.last.who != e.target || this.last.t != e.pai) throw Error('副露对不上弃牌');
      this.show(a, e.consumed);
      this.river[e.target].at(-1).called = true;
      this.melds[a].push({ type, tiles: [...e.consumed, e.pai] });
      this.turn = a;
      this.last = null;
    } else if (type == 'ankan') {
      this.show(a, e.consumed);
      this.melds[a].push({ type, tiles: [...e.consumed] });
      this.drawn[a] = null;
    } else if (type == 'kakan') {
      const m = this.melds[a].find(x => x.type == 'pon' && de(x.tiles[0]) == de(e.pai));
      if (!m) throw Error('加杠找不到对应的碰');
      this.show(a, [e.pai]);
      m.type = type;
      m.tiles.push(e.pai);
      this.drawn[a] = null;
    } else if (type == 'dora') this.flip(e.dora_marker);
  }
  /** 手牌和副露里的全部牌（赤5算普通5） */
  own(s) {
    return [...this.hand[s], ...this.melds[s].flatMap(m => m.tiles)].map(de);
  }
}
const problem = (ev, me) => {
  try {
    new Table(ev, me);
    return null;
  } catch (e) {
    return e.message;
  }
};
/** me 看得见的：别家手牌、别家摸的牌换成 ? */
const view = (ev, me) =>
  ev.map(e => {
    if (e.type == 'start_kyoku') return { ...e, tehais: e.tehais.map((h, s) => (s == me ? [...h] : Array(13).fill('?'))) };
    return e.type == 'tsumo' && e.actor != me ? { ...e, pai: '?' } : { ...e };
  });
const wrap = (ev, id) => ({ id, ev: [{ type: 'start_game', names: ['a', 'b', 'c'] }, ...ev] });

// ---------- 借 majiang-core 算向听、进张 ----------
const suit = t => (HONOR.includes(t) ? 'z' : t[1]),
  digit = t => (HONOR.includes(t) ? HONOR.indexOf(t) + 1 : t[2] ? 0 : +t[0]);
const digits = ts => ts.map(digit).sort((a, b) => (a || 5) - (b || 5) || a - b); // 赤5（0）排在普通5前面
const redLast = ts => digits(ts).reverse().join('');
function toShoupai(hand, melds) {
  const h = [...'mpsz'].map(s => [s, hand.filter(t => suit(t) == s)]).filter(x => x[1].length);
  const f = melds.map(({ type, tiles: t }) => {
    const s = suit(t[0]);
    if (type == 'ankan') return s + redLast(t);
    const at = type == 'daiminkan' ? 3 : 2; // 被叫的那张后面跟方向符；从谁那里叫的不影响役和符，一律写 -
    return s + redLast(t.slice(0, at)) + digit(t[at]) + '-' + (t[at + 1] ? digit(t[at + 1]) : '');
  });
  return Shoupai.fromString([h.map(([s, ts]) => s + digits(ts).join('')).join(''), ...f].join(','));
}
const fromMajiang = p => (p[0] == 'z' ? HONOR[p[1] - 1] : p[1] + p[0]);
/** 在进攻的是哪几家，规则同 edits.js */
function threats(T) {
  const others = [1, 2].map(k => (T.me + k) % 3),
    rs = others.filter(s => T.lz[s]);
  return rs.length ? rs : others.filter(s => T.melds[s].filter(m => m.type != 'ankan').length >= W.THREAT);
}
/** 朴素危险度，规则同 edits.js。1万、9万没有顺子，按字牌算 */
function danger(T) {
  const who = threats(T);
  return t => {
    let m = 0;
    for (const k of who) {
      const g = T.gen[k];
      let d;
      if (g.has(t)) d = 0;
      else if ('zm'.includes(suit(t))) d = T.seen[t] >= 3 ? 1 : T.seen[t] == 2 ? 2 : 4;
      else {
        const n = +t[0],
          lo = n >= 4 && g.has(n - 3 + t[1]),
          hi = n <= 6 && g.has(n + 3 + t[1]);
        if (n <= 3) d = hi ? n : n + 4;
        else if (n >= 7) d = lo ? 10 - n : 14 - n;
        else d = lo && hi ? 2 : lo || hi ? 7 : 9;
      }
      m = Math.max(m, d);
    }
    return m;
  };
}
/** 进张有哪几种。不排除 2～8 万会算多 */
const waits = s => (Util.tingpai(s) || []).map(fromMajiang).filter(x => KINDS.includes(x));
/** 自己手里有哪几种牌；切掉任何一张之后的全部进张（轮到别人时是现在的进张） */
function hold(T) {
  const h = T.hand[T.me],
    own = [...new Set(h.map(de))],
    cut = t => h.filter((_, i) => i != h.findIndex(x => de(x) == t)),
    hands = h.length % 3 == 2 ? own.map(cut) : [h];
  return [own, [...new Set(hands.flatMap(x => waits(toShoupai(x, T.melds[T.me]))))]];
}
/** 切掉每一种牌之后的向听、进张张数、危险度 */
function discards(T) {
  const d = danger(T),
    out = {};
  for (const t of new Set(T.hand[T.me].map(de))) {
    const rest = [...T.hand[T.me]];
    rest.splice(
      rest.findIndex(x => de(x) == t),
      1,
    );
    const s = toShoupai(rest, T.melds[T.me]);
    out[t] = {
      xiangting: Util.xiangting(s),
      accept: waits(s).reduce((q, x) => q + 4 - (T.seen[x] || 0), 0),
      danger: d(t),
    };
  }
  return out;
}

// ---------- 一家视角的整局 ----------
function prep(round, me) {
  for (let s = 0; s < 3; s++) {
    const w = problem(view(round.ev, s), s);
    if (w) throw illegal(round.name, w);
  }
  const v = view(round.ev, me),
    info = {},
    T = new Table(v.slice(0, 1), me);
  v.forEach((e, i) => {
    if (!i) return;
    T.step(e);
    if (e.actor != me || (e.type != 'tsumo' && e.type != 'pon') || T.lz[me]) return;
    const lz = T.lz.filter(x => x).length;
    info[i + 1] = { i, tiles: discards(T), riichi: lz, ...(lz ? {} : { open: threats(T).map(s => REL[(s - me + 3) % 3]) }) };
  });
  return { name: round.name, l: (me - round.J + 3) % 3, ...wrap(v, me), map: stepEnds(v).map(i => i + 1), info, result: round.res };
}

// ---------- 牌桌 → 界面的写法 ----------
const order = t => 'mpsz'.indexOf(suit(t)) * 100 + (digit(t) || 4.9),
  sorted = ts => [...ts].sort((a, b) => order(a) - order(b));
function meld({ type, tiles }) {
  if (type == 'ankan') return sorted(tiles).map((t, i) => ({ t, rot: false, ...(i % 3 ? {} : { back: true }) }));
  const at = type == 'daiminkan' ? 3 : 2;
  return tiles.map((t, i) => ({ t, rot: i >= at })); // 被叫的牌横放，加杠的那张叠在它旁边
}
const seat = (T, s) => ({ score: T.scores[s], riichi: T.river[s].some(x => x.riichi), melds: T.melds[s].map(meld), river: T.river[s].map(x => ({ ...x })), kita: T.kita[s] });
function hand(T, s) {
  const h = [...T.hand[s]],
    drawn = T.drawn[s];
  if (drawn) h.splice(h.lastIndexOf(drawn), 1);
  return { hand: sorted(h), drawn };
}
const roundName = k => WIND['ESWN'.indexOf(k.bakaze)] + k.kyoku + '局';
function table(ev, me, opts) {
  const T = new Table(ev, me),
    { F, strip } = factors(ev, me, opts),
    k = ev[0],
    last = ev.at(-1);
  return {
    players: 3,
    round: roundName(k),
    honba: k.honba,
    kyotaku: T.kyotaku,
    left: T.left,
    indicators: T.dora,
    dora: T.dora.map(t => next(de(t))),
    strippable: F.filter(f => strip([f])), // 这一手能剥离的标准要素
    ...hand(T, me),
    seats: REL.map((rel, r) => {
      const s = (me + r) % 3;
      return { rel, wind: WIND[(s - k.oya + 3) % 3], dealer: s == k.oya, ...seat(T, s) };
    }),
    startScores: REL.map((_, r) => k.scores[(me + r) % 3]),
    asked:
      ['dahai', 'kita', 'kakan', 'ankan'].includes(last.type) && last.actor != me
        ? { who: REL[(last.actor - me + 3) % 3], t: last.type == 'ankan' ? last.consumed[0] : last.pai, ...(last.type == 'dahai' ? {} : { by: last.type }) }
        : null,
  };
}
function what(es, rel, extra) {
  const e = es.find(x => x.type == 'dahai') || es[0],
    who = rel(e.actor);
  if (e.type == 'start_kyoku') return { type: 'qipai' };
  if (e.type == 'tsumo') return { type: extra ? 'gangzimo' : 'zimo', who, t: e.pai };
  if (e.type == 'dahai') return { type: 'dapai', who, t: e.pai, tsumogiri: e.tsumogiri, riichi: es[0].type == 'reach' };
  if (e.type == 'dora') return { type: 'kaigang', t: e.dora_marker };
  return { type: e.type == 'daiminkan' ? 'minkan' : e.type, who, t: e.pai || e.consumed[0] };
}
/** 整局逐步回放：三家的信息全部可见。座位按“相对你”排 */
function replay(round, me) {
  const { ev, J } = round,
    k = ev[0],
    rel = s => (s - me + 3) % 3,
    abs = r => (me + r) % 3,
    seats = [0, 1, 2],
    T = new Table(ev.slice(0, 1)),
    ends = stepEnds(ev);
  let extra = false; // 下一次摸的是杠或拔北之后补的牌
  const steps = ends.map((end, n) => {
    const es = ev.slice(n ? ends[n - 1] + 1 : 0, end + 1),
      w = what(es, rel, extra);
    if (n) es.forEach(e => T.step(e));
    if (es[0].type != 'dora') extra = es[0].type == 'kita' || isKan(es[0]);
    return { what: w, seats: seats.map(r => ({ ...seat(T, abs(r)), ...hand(T, abs(r)) })), left: T.left, indicators: [...T.dora], kyotaku: T.kyotaku };
  });
  const res = round.res || { type: '途中流局' },
    end = { type: res.type, delta: [0, 0, 0] };
  if (res.type == '和') {
    const got = scores(T, round);
    end.delta = seats.map(r => res.delta[abs(r)]);
    end.win = res.win.map((w, i) => ({ who: rel(w.seat), tsumo: w.tsumo, t: tl(w.pai), score: got[i] }));
    if (end.win.some(w => !w.tsumo)) {
      const j = lastShown(ev);
      end.dealin = rel(ev[j].actor);
      end.dealinStep = ends.findIndex(x => x >= j);
    }
  } else if (res.type == '荒牌流局' && res.delta && res.delta.length == 3) end.delta = seats.map(r => res.delta[abs(r)]);
  end.scores = seats.map(r => (res.fin ? res.fin[abs(r)] : T.scores[abs(r)] + end.delta[r]));
  return {
    name: round.name,
    round: roundName(k),
    honba: k.honba,
    seats: seats.map(r => ({ wind: WIND[(abs(r) - J + 3) % 3], dealer: abs(r) == J })),
    start: seats.map(r => k.scores[abs(r)]),
    steps,
    end,
  };
}

// ---------- 役、番、符 ----------
/** 能被荣和的最后一张：打出的、加杠的、拔的北。返回是第几个事件 */
const lastShown = ev => ev.findLastIndex(e => ['dahai', 'kakan', 'kita', 'ankan'].includes(e.type));
/** 和了的点数，不含本场和立直棒。自摸损：少的那一家没有人补 */
const total = (base, dealer, tsumo) => (!tsumo ? up(base * (dealer ? 6 : 4)) : dealer ? up(base * 2) * 2 : up(base * 2) + up(base));
/** 立直、一发、岭上这些看经过的条件 */
function situation(ev, s, tsumo, left) {
  let calm = true, // 还没有人鸣牌、开杠或拔北
    lizhi = 0,
    yifa = false,
    thrown = 0,
    extra = false, // 刚摸的是杠或拔北之后补的牌
    owed = false;
  for (const e of ev) {
    const mine = e.actor == s;
    if (e.type == 'tsumo') {
      extra = owed;
      owed = false;
      if (extra) yifa = false; // 杠和拔北被荣和时还没有补牌，一发仍然有效
    } else if (e.type == 'dahai' && mine) {
      thrown++;
      yifa = false;
    } else if (e.type == 'reach' && mine) lizhi = calm && !thrown ? 2 : 1;
    else if (e.type == 'reach_accepted' && mine) yifa = true;
    else if (e.type == 'pon') yifa = calm = false;
    else if (e.type == 'kita' || isKan(e)) {
      calm = false;
      owed = true;
    }
  }
  const lingshang = tsumo && extra;
  return {
    lizhi,
    yifa,
    lingshang,
    qianggang: !tsumo && ev[lastShown(ev)].type == 'kakan',
    haidi: left > 0 || lingshang ? 0 : tsumo ? 1 : 2,
    tianhu: calm && tsumo && !thrown ? (s == ev[0].oya ? 1 : 2) : 0,
  };
}
/** 一家的和牌。got 是这一家的点数变化，extra 是其中本场和立直棒的部分；对不上时返回 null。宝牌（1万、9万循环）和拔的北要自己数 */
function score(T, round, w, got, extra) {
  const s = w.seat,
    ev = round.ev,
    tile = tl(w.pai),
    dealer = s == ev[0].oya,
    cond = situation(ev, s, w.tsumo, T.left),
    ura = cond.lizhi && round.ura && round.ura.length ? round.ura.slice(0, T.dora.length) : null;
  const all = [...T.own(s), ...(w.tsumo ? [] : [de(tile)])],
    hits = marks => marks.map(t => next(de(t))).reduce((n, d) => n + count(all, d) + (d == 'N' ? T.kita[s] : 0), 0); // 拔的北本身也可能是宝牌
  const h = [...T.hand[s]],
    pai = suit(tile) + digit(tile);
  if (w.tsumo) h.splice(h.lastIndexOf(tile), 1);
  const sp = toShoupai(h, T.melds[s]);
  if (w.tsumo) sp.zimo(pai);
  const param = Util.hule_param({ rule: round.rule || ruleOf({}), zhuangfeng: 'ESWN'.indexOf(ev[0].bakaze), menfeng: (s - ev[0].oya + 3) % 3, ...cond, baopai: [], fubaopai: cond.lizhi ? [] : null });
  const r = Util.hule(sp, w.tsumo ? null : pai + '-', param);
  if (!r || !r.defen) return null;
  const want = got - extra,
    yaku = r.hupai.map(x => ({ name: named(x.name), han: typeof x.fanshu == 'number' ? x.fanshu : 0, double: x.fanshu == '**' }));
  if (r.damanguan) return total(8000 * r.damanguan, dealer, w.tsumo) == want ? { yaku, limit: '役满', times: r.damanguan, points: want } : null;
  const dora = hits(T.dora),
    known = r.fanshu + dora + T.kita[s];
  if (dora) yaku.push({ name: '宝牌#役', han: dora });
  if (T.kita[s]) yaku.push({ name: '拔北宝牌', han: T.kita[s] });
  const fits = (ura ? [hits(ura)] : [...Array(cond.lizhi ? 13 : 1).keys()]).filter(n => total(basic(r.fu, known + n), dealer, w.tsumo) == want); // 没记下里宝牌的，从点数反推
  if (!fits.length) return null;
  const lo = fits[0],
    hi = fits.at(-1),
    han = known + lo;
  if (hi) yaku.push({ name: '里宝牌', han: lo, ...(ura ? {} : { upto: hi }) }); // 有 upto 就是反推的，界面会注明
  return { yaku, han, upto: known + hi, fu: r.fu, limit: han >= 13 ? '累计役满' : LIMIT[basic(r.fu, han)] || null, points: want };
}
function scores(T, round) {
  const from = round.ev[lastShown(round.ev)].actor,
    far = w => (w.seat - from + 3) % 3,
    head = round.res.win.reduce((x, y) => (far(y) < far(x) ? y : x)); // 两家荣和时，本场和立直棒归离放铳者最近的下家
  return round.res.win.map(w => score(T, round, w, round.res.delta[w.seat], w.tsumo || w == head ? round.ev[0].honba * 200 + T.kyotaku * 1000 : 0));
}

// ---------- 改牌谱 ----------
/** 座位整体平移 k */
function shift(ev, k) {
  const f = a => (a + k) % 3;
  return ev.map(e => {
    e = { ...e };
    if ('actor' in e) e.actor = f(e.actor);
    if ('target' in e) e.target = f(e.target);
    if (e.type == 'start_kyoku') for (const x of ['scores', 'tehais']) e[x] = [0, 1, 2].map(s => ev[0][x][(s - k + 3) % 3]);
    return e;
  });
}
const setStart = (ev, g) => [{ ...ev[0], ...g(ev[0]) }, ...ev.slice(1)];
/** 点数拉平。除不尽的 100 点给座位靠前的：同分时本来就是他们名次在前 */
const flat = ev =>
  setStart(ev, k => {
    const n = (START * 3 - 1000 * k.kyotaku) / 100;
    return { scores: [0, 1, 2].map(s => (Math.floor(n / 3) + (s < n % 3 ? 1 : 0)) * 100) };
  });
/** 挪到本场风第 1 局：亲家关系不变，只挪局数。wind：连场风也换（只有进了延长赛以后用）。返回 [事件, 自己的新座位] */
function firstRound(ev, me, wind) {
  const k = (4 - ev[0].kyoku) % 3;
  return [setStart(shift(ev, k), e => ({ oya: (e.oya + k) % 3, kyoku: ((e.oya + k) % 3) + 1, ...(wind ? { bakaze: wind } : {}) })), (me + k) % 3];
}
const unriichi = (ev, who) => ev.filter(e => !(e.actor == who && (e.type == 'reach' || e.type == 'reach_accepted')));
/** 某家已经补过牌的拔北，各是第几个事件 */
const pulled = (ev, who) => ev.flatMap((e, i) => (e.type == 'kita' && e.actor == who && ev.slice(i + 1).some(x => x.type == 'tsumo') ? [i] : []));
/** 当作只拔过 keep 次北：多出来的那张北一开始就是后来补的那张牌。手牌和牌河不变，只少了拔北的宝牌，也少见一张北、少摸一张牌 */
function fewerKita(ev, who, me, keep = 0) {
  ev = clone(ev);
  for (let at; (at = pulled(ev, who)).length > keep; ) {
    const i = at[keep],
      j = ev.findIndex((e, x) => x > i && e.type == 'tsumo'),
      y = ev[j].pai;
    if (who == me) {
      const h = ev[0].tehais[me],
        sameN = ts => ts.filter(t => t == 'N').length;
      const src = newest([
        ...Array(sameN(h)).fill({ at: 0 }),
        ...ev.slice(0, i).flatMap((x, n) => {
          if (x.actor != me) return [];
          if (x.type == 'tsumo') return x.pai == 'N' ? [{ at: n }] : [];
          if (x.type == 'dahai') return x.pai == 'N' ? [{ n: 1, drawn: x.tsumogiri }] : [];
          return [{ n: sameN(['pon', 'daiminkan', 'ankan'].includes(x.type) ? x.consumed : [x.pai]) }];
        }),
      ]);
      if (src == null) return null;
      if (src > 0) ev[src].pai = y;
      else h[h.indexOf('N')] = y;
      const lastDraw = ev.findLastIndex((e, x) => x < i && e.type == 'tsumo' && e.actor == me);
      const d = ev.find((e, x) => x > j && e.actor == me && ['dahai', 'kita', 'ankan', 'kakan'].includes(e.type));
      if (d && d.type == 'dahai' && lastDraw > 0) d.tsumogiri = d.pai == ev[lastDraw].pai;
    }
    ev = ev.filter((_, x) => x != i && x != j);
  }
  return ev;
}
/** 别家多拔 n 次北：插在最早的几次摸牌后面 */
function moreKita(ev, who, n) {
  const out = [];
  ev.forEach((e, i) => {
    out.push(e);
    if (n && e.type == 'tsumo' && e.actor == who && (ev[i + 1] || {}).type != 'kita') {
      out.push({ type: 'kita', actor: who, pai: 'N' }, { ...e });
      n--;
    }
  });
  if (n) throw Error('摸牌的次数不够，加不了这么多次拔北');
  return out;
}
/** 当作“手里没有宝牌”时的几套指示牌，规则见 common.js 的 doraSwaps。avoid：自己手里有的牌和进张 */
function dorasOff(T, rnd, avoid) {
  const own = [...T.hand[T.me], ...T.melds[T.me].flatMap(m => m.tiles)].map(de), // 拔出去的北另算一项
    near = d => ('zm'.includes(suit(d)) ? own.includes(d) : [-2, -1, 0, 1, 2].some(k => own.includes(+d[0] + k + d[1])));
  const shown = s => {
    const n = { N: T.kita[s] };
    for (const t of T.melds[s].flatMap(m => m.tiles)) n[de(t)] = (n[de(t)] || 0) + 1;
    return n;
  };
  const fit = t => !near(next(t)) && (T.seen[t] || 0) < 4 && next(t) != 'N'; // 宝牌是北会让拔的北算双份
  return doraSwaps(T.dora, KINDS, { dora: t => next(de(t)), held: d => own.includes(d), fit, open: [0, 1, 2].filter(s => s != T.me).map(shown), avoid }, rnd);
}
/** 宝牌清零：指示牌换成 marks（dorasOff 给的一套），自己手里和副露里的赤5换成普通5。已经打出去的赤5 不动，理由同 core.js */
function noDora(ev, me, marks) {
  const T = new Table(ev, me),
    reds = [...T.hand[me], ...T.melds[me].flatMap(m => m.tiles)].filter(t => t != de(t)),
    plain = t => (reds.includes(t) ? de(t) : t);
  let nth = 0;
  return clone(ev).map(e => {
    if (e.dora_marker) e.dora_marker = marks[nth++];
    if (e.pai) e.pai = plain(e.pai);
    if (e.consumed) e.consumed = e.consumed.map(plain);
    if (e.tehais) e.tehais[me] = e.tehais[me].map(plain);
    return e;
  });
}
/** 标准要素：自动判断这一手适用哪些，并返回“剥离任意子集”的函数。几个开关同 edits.js */
function factors(ev, me, { flow = true, threat = true, since6 = true, since7 = true, east = false } = {}) {
  const k = ev[0],
    T = new Table(ev, me),
    l = (me - k.oya + 3) % 3,
    rel = s => REL[(s - me + 3) % 3],
    rs = [0, 1, 2].filter(s => s != me && T.lz[s]),
    who = since6 ? threats(T) : rs;
  const F = rs.map(s => rel(s) + '立直');
  if (k.scores.some(x => Math.abs(x - START) >= 3000)) F.push('点数状况');
  const last = east ? 0 : 1, // 西入（东风战是南入）以后当作南 1 局（东 1 局），理由同 edits.js
    over = 'ESWN'.indexOf(k.bakaze) > last;
  if (over ? since6 : k.bakaze == 'ES'[last] && k.kyoku > 1) F.push('接近终局');
  // 换亲家时，新亲家不能是自己或在进攻的家；自己的新旧自风都不能是手牌或副露里的对子/刻子/杠
  const own = [...T.hand[me], ...T.melds[me].flatMap(m => m.tiles)];
  const k1 = pickDealerShift(3, l, who, k.oya, w => count(own, 'ESW'[w % 3]) >= 2);
  if (k1) {
    if (l == 0) F.push('自己是亲家');
    else if (rs.includes(k.oya)) F.push('立直家是亲家');
    else if (threat && who.includes(k.oya)) F.push('副露家是亲家');
  }
  const gold = T.dora.some(t => own.some(x => de(x) == next(de(t)))) || own.some(t => t != de(t));
  if (gold) F.push('手里的宝牌');
  if (pulled(ev, me).length) F.push('自己拔的北');
  if (rs.some(s => pulled(ev, s).length)) F.push('立直家拔的北');
  const [mine, need] = hold(T),
    extra = flow ? W.flow(ev, me, 3, mine, need, rel) : { F: [], turn: null, adds: [] }; // 总是排在最后，同 edits.js
  F.push(...extra.F);
  const swaps = gold ? roomy(dorasOff(T, rng(5), [...mine, ...need]), t => (T.seen[t] || 0) + extra.adds.filter(x => x == t).length) : [],
    bare = swaps.length ? noDora(ev, me, swaps[0]) : null,
    windy = over && [...own, ...T.melds.flat().flatMap(m => m.tiles)].some(t => t == 'ES'[last] || t == k.bakaze);
  const strip = S => {
    let m = ev,
      id = me;
    const plain = S.includes('手里的宝牌');
    if ((plain && !bare) || (windy && S.includes('接近终局'))) return null;
    if (plain) m = numberMarks(clone(bare));
    for (const s of rs) if (S.includes(rel(s) + '立直')) m = unriichi(m, s);
    if (S.includes('自己拔的北') && !(m = fewerKita(m, me, me))) return null;
    if (S.includes('立直家拔的北'))
      for (const s of rs) if (!(m = fewerKita(m, s, me))) return null;
    if (extra.F.some(f => S.includes(f)) && !(m = extra.strip(m, S))) return null;
    if (S.includes('点数状况')) m = flat(m);
    if (S.some(f => f.endsWith('是亲家'))) [m, id] = [shift(m, k1), (id + k1) % 3];
    if (S.includes('接近终局')) [m, id] = firstRound(m, id, over && 'ES'[last]);
    if (problem(m, id)) return null;
    const j = since7 && S.includes('点数状况') ? setScores(wrap(m, id), 3) : wrap(m, id);
    return plain ? setMarks(j, swaps) : j;
  };
  return { F, strip, ...(extra.turn ? { turn: extra.turn } : {}) };
}
const isTile = x => KINDS.includes(x) || x == '5pr' || x == '5sr';
/** 第 i 个事件打出的牌有没有被鸣走 */
const called = (ev, i) => ['pon', 'daiminkan'].includes((ev.find((e, x) => x > i && !['reach_accepted', 'dora'].includes(e.type)) || {}).type);
/** 如果 tile 是每个进攻的家的现物。做法同 edits.js 的 safer */
function safer(ev, me, tile, keep, most = 3) {
  const T = new Table(ev, me),
    t = de(tile),
    kept = keep.filter(isTile).map(de),
    riichi = T.lz.some((x, s) => x && s != me),
    who = threats(T).filter(s => !T.gen[s].has(t));
  const near = x => kept.some(y => x == y || ('ps'.includes(suit(x)) && x[1] == y[1] && Math.abs(x[0] - y[0]) == 3));
  const slots = who.map(s => ev.flatMap((e, i) => (e.type == 'dahai' && e.actor == s && ev[i - 1].type != 'reach' && !called(ev, i) && !near(de(e.pai)) ? [i] : []))),
    all = [],
    seen = new Set();
  if (who.length && slots.every(o => o.length))
    for (let n = 0; n < most; n++) {
      const at = slots.map(o => o[Math.floor((n * o.length) / most)]);
      if (seen.has(at.join())) continue;
      seen.add(at.join());
      const m = clone(ev);
      for (const i of at) m[i].pai = t;
      if (!problem(m, me)) all.push(wrap(m, me));
    }
  // 两家立直且各换一张撞到 4 张上限（或某家没有可换牌）时：退而在两家都立直后的任意别家打牌里只换 1 张（立直后共同现物）
  if (riichi && who.length > 1 && !all.length) {
    const after = Math.max(...who.map(s => ev.findIndex((e, i) => e.type == 'dahai' && e.actor == s && ev[i - 1].type == 'reach')));
    const shared = ev.flatMap((e, i) => (i > after && e.type == 'dahai' && e.actor != me && ev[i - 1].type != 'reach' && !called(ev, i) && !near(de(e.pai)) ? [i] : []));
    const seen1 = new Set();
    for (let n = 0; n < most && shared.length; n++) {
      const i = shared[Math.floor((n * shared.length) / most)];
      if (seen1.has(i)) continue;
      seen1.add(i);
      const m = clone(ev);
      m[i].pai = t;
      if (!problem(m, me)) all.push(wrap(m, me));
    }
  }
  return { who: who.map(s => REL[(s - me + 3) % 3]), all };
}
// 自由改动，写法同 edits.js 里的说明；座位只有自家、下家、上家，scores 是三个数，合计须为 105000−供托。另有一种：
//  {op:'kita', who:'上家', count:2}   把某家拔北的次数改成 count。自己只能改少
// closed 和 earlier 在三人麻将里也能用
function check(e, T) {
  const need = { river: ['to'], hand: ['from', 'to'], dora: ['indicator'] }[e.op] || [];
  for (const k of need) {
    if (/^([1-9]m|5mr)$/.test(e[k]) && !isTile(e[k])) throw Error('三人麻将没有 ' + nm(e[k]));
    if (!isTile(e[k])) throw Error(`${k} 不是有效的牌：${e[k]}（写法如 3p、5pr、E）`);
  }
  const who = (T.me + REL.indexOf(e.who)) % 3;
  if (['river', 'unriichi', 'kita', 'closed'].includes(e.op) && !REL.includes(e.who)) throw Error(`who 只能是 ${REL.join('、')}，收到 ${e.who}`);
  if (e.op == 'river' && !(Number.isInteger(e.index) && e.index >= 0)) throw Error('index 要从 0 开始的整数');
  if (e.op == 'unriichi' && (who == T.me || !T.lz[who])) throw Error(e.who + '没有立直，不用去掉');
  if (e.op == 'closed' && (who == T.me || !T.melds[who].some(m => m.type != 'ankan'))) throw Error(e.who + '没有副露，不用去掉');
  if (e.op == 'earlier' && !(Number.isInteger(e.turns) && e.turns > 0)) throw Error('turns 要大于 0 的整数');
  if (e.op == 'kita') {
    if (!(Number.isInteger(e.count) && e.count >= 0 && e.count <= 4)) throw Error('count 要 0 到 4 的整数');
    if (who == T.me && e.count > T.kita[who]) throw Error('自己拔北的次数只能改少');
  }
  if (e.op == 'scores') {
    if (!(Array.isArray(e.values) && e.values.length == 3 && e.values.every(Number.isInteger))) throw Error('values 要有自家、下家、上家三个整数');
    if (e.values.some(x => x < 0 || x % 100)) throw Error('点数不能是负数，并且要是 100 的倍数');
    REL.forEach((r, i) => {
      if (T.lz[(T.me + i) % 3] && e.values[i] < 1000) throw Error(r + '已经立直，开局点数不能少于 1000');
    });
    const want = START * 3 - 1000 * T.start.kyotaku;
    if (e.values.reduce((a, b) => a + b) != want) throw Error('三家点数合计应为 ' + want);
  }
}
function stripOnly(ev, me, edits, opts) {
  if (edits.length > 1) throw Error('strip 不能和别的改动混用；要去掉几项就都写进 names');
  const names = edits[0].names,
    { F, strip } = factors(ev, me, opts);
  if (!Array.isArray(names) || !names.length) throw Error('strip 要写 names');
  for (const n of names) if (!F.includes(n)) throw Error(`这一手不能剥离“${n}”，可以剥离的是：${F.join('、') || '没有'}`);
  const j = strip(names);
  if (!j) throw Error('这几项在这一手里没法干净地去掉');
  return j;
}
function apply(ev, me, edits, opts = {}) {
  if (!Array.isArray(edits) || !edits.length) throw Error('没有写要改什么');
  if (edits.some(e => e.op == 'strip')) return stripOnly(ev, me, edits, opts);
  const T = new Table(ev, me),
    late = [];
  let m = clone(ev),
    id = me;
  for (const e of edits) {
    check(e, T);
    const who = (me + REL.indexOf(e.who)) % 3;
    if (e.op == 'river') {
      const i = m.flatMap((x, n) => (x.type == 'dahai' && x.actor == who ? [n] : []))[e.index];
      if (i == null) throw Error('牌河没有这一张');
      if (called(m, i)) throw Error('这张牌被鸣走了，不能换');
      m[i].pai = e.to;
    } else if (e.op == 'hand') {
      const h = m[0].tehais[me],
        same = ts => ts.filter(t => t == e.from).length;
      // 0 是配牌，其余是第几个事件摸到的
      const at = newest([
        ...Array(same(h)).fill({ at: 0 }),
        ...m.flatMap((x, n) => {
          if (x.actor != me) return [];
          if (x.type == 'tsumo') return x.pai == e.from ? [{ at: n }] : [];
          if (x.type == 'dahai') return x.pai == e.from ? [{ n: 1, drawn: x.tsumogiri }] : [];
          return [{ n: same(['pon', 'daiminkan', 'ankan'].includes(x.type) ? x.consumed : [x.pai]) }]; // 加杠、拔北只从手里拿一张
        }),
      ]);
      if (at == null) throw Error('手里没有 ' + nm(e.from));
      if (at) m[at].pai = e.to;
      else h[h.indexOf(e.from)] = e.to;
    } else if (e.op == 'dora') m[0].dora_marker = e.indicator;
    else if (e.op == 'unriichi') m = unriichi(m, who);
    else if (e.op == 'kita') {
      const n = pulled(m, who).length;
      m = e.count < n ? fewerKita(m, who, me, e.count) : moreKita(m, who, e.count - n);
      if (!m) throw Error('拔北的北风找不到来源，没法减少');
    } else if (['scores', 'flat_scores', 'round_start', 'closed', 'earlier'].includes(e.op)) late.push(e);
    else throw Error('不认识的改动 ' + e.op);
  }
  const flow = late.filter(e => e.op == 'closed' || e.op == 'earlier');
  if (flow.length) {
    const w = problem(m, me);
    if (w) throw Error('改出来的牌谱不合法：' + w);
    m = rewind(m, me, 3, ...hold(new Table(m, me)), flow, REL);
  }
  for (const e of late) {
    if (flow.includes(e)) continue;
    if (e.op == 'flat_scores') m = flat(m);
    else if (e.op == 'round_start') [m, id] = firstRound(m, id);
    else m = setStart(m, () => ({ scores: [0, 1, 2].map(s => e.values[(s - id + 3) % 3]) }));
  }
  const w = problem(m, id);
  if (w) throw Error('改出来的牌谱不合法：' + w);
  return isFlat(late, opts) ? setScores(wrap(m, id), 3) : wrap(m, id);
}
module.exports = { hold, FORMAT, load, parseRound, prep, replay, table, factors, apply, safer, view, wrap, scores, discards, next, Table };
