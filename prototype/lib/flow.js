'use strict';
// 剥离“某家的副露”和“巡目”。四人、三人共用，直接在 mjai 事件上做：ev[0] 是 start_kyoku，n 是几人麻将，me 是自己的座位。
// 两种剥离都会动到经过，所以另有一条规矩：对每一家来说，自己手里每张牌的安全程度都不变，补上、少打的牌也不影响进张的张数（见 facts）。
// 例外是去掉副露本身带来的：亮出来的那几张牌不再看得见，进张可能多算一两张，个别字牌的看得见的张数会少。这是“没有鸣过牌”的一部分，不去补。
// own 是自己手里有哪几种牌，need 是切掉任何一张之后的全部进张。
const HONOR = 'ESWNPFC',
  CALLS = ['chi', 'pon', 'daiminkan'],
  KEEP = 3, // 别家立直之前至少留几张牌河，免得变成两立直，或者牌河短得什么也读不出来
  MELDS = 2, // 副露几组以上才单独算一项：只有 1 组时，影响明显的不到两成
  THREAT = 3, // 没有人立直时，副露几组以上也当作有人在进攻
  EARLY = 6, // “巡目”最多退到第几巡
  LEAST = 3; // 至少要能退几巡，太少了看不出轻重
const de = t => (t.length == 3 ? t.slice(0, 2) : t), // 赤5 → 普通5
  live = n => (n == 3 ? 55 : 70);

/** 分成一巡一巡的“手番”：摸牌或鸣牌开始，到打出一张为止（后面跟着的立直成立、翻宝牌也算进来）。id 是全场第几次打牌，剥离别的要素时不会变 */
function split(ev) {
  const out = [];
  let id = 0;
  for (const e of ev.slice(1)) {
    const t = out.at(-1);
    if (CALLS.includes(e.type) || (e.type == 'tsumo' && (!t || t.out))) out.push({ who: e.actor, es: [], out: null, id: -1 });
    const now = out.at(-1);
    now.es.push(e);
    if (e.type == 'dahai') [now.out, now.id] = [e, id++];
  }
  return out;
}
const join = (ev, turns) => [ev[0], ...turns.flatMap(t => t.es)];
const riichi = t => t.es.some(e => e.type == 'reach');
/** 只有摸牌、打牌的手番 */
const plain = t => !!t.out && t.es.length == 2 && t.es[0].type == 'tsumo';

/** 看得见的每种牌各几张；对每一家的现物（自己打过的，和立直后全场打过的） */
function look(ev, me, n) {
  const seen = {},
    gen = Array.from({ length: n }, () => new Set()),
    lz = Array(n).fill(false);
  const see = t => (seen[de(t)] = (seen[de(t)] || 0) + 1);
  see(ev[0].dora_marker);
  ev[0].tehais[me].forEach(see);
  for (const e of ev.slice(1)) {
    const mine = e.actor == me;
    if (e.type == 'dora') see(e.dora_marker);
    else if (e.type == 'tsumo' && mine) see(e.pai);
    else if (e.type == 'reach_accepted') lz[e.actor] = true;
    else if (e.type == 'dahai' || e.type == 'kita') {
      const t = e.type == 'kita' ? 'N' : e.pai;
      if (!mine) see(t);
      for (let s = 0; s < n; s++) if (lz[s] || (s == e.actor && e.type == 'dahai')) gen[s].add(de(t));
    } else if (e.type == 'kakan') mine || see(e.pai);
    else if (e.consumed && !mine) e.consumed.forEach(see);
  }
  return { seen, gen, left: live(n) - ev.filter(e => e.type == 'tsumo').length };
}
/** 某一家眼里这张牌的安全程度，分级同 edits.js 的 danger */
function risk(g, seen, t, n) {
  if (g.has(t)) return 0;
  if (HONOR.includes(t) || (n == 3 && t[1] == 'm')) return seen[t] >= 3 ? 1 : seen[t] == 2 ? 2 : 4;
  const k = +t[0],
    lo = k >= 4 && g.has(k - 3 + t[1]),
    hi = k <= 6 && g.has(k + 3 + t[1]);
  if (k <= 3) return hi ? k : k + 4;
  if (k >= 7) return lo ? 10 - k : 14 - k;
  return lo && hi ? 2 : lo || hi ? 7 : 9;
}
/** 自己手里的每种牌在每一家眼里的安全程度，加上 need 里每种牌看得见几张。两个局面的这一串相同，就算“只有要剥离的那件事变了” */
function facts(ev, me, n, own, need) {
  const { seen, gen } = look(ev, me, n);
  return [...gen.flatMap((g, s) => (s == me ? [] : own.map(t => risk(g, seen, t, n)))), ...need.map(t => seen[t] || 0)].join();
}

// ---------- 副露 ----------
/** 某家有几组副露（不算暗杠；加杠和原来的碰算一组） */
const melds = (ev, s) => ev.filter(e => e.actor == s && CALLS.includes(e.type)).length;
const kinds = n => [...new Set([...'mps'].flatMap(k => [1, 2, 3, 4, 5, 6, 7, 8, 9].map(x => x + k)).concat([...HONOR]))].filter(t => n == 4 || !/^[2-8]m$/.test(t));
const filler = (who, t, me) => [
  { type: 'tsumo', actor: who, pai: who == me ? t : '?' },
  { type: 'dahai', actor: who, pai: t, tsumogiri: true },
];
/** 把 s 家的鸣牌换成从牌山摸一张。碰、大明杠跳过的那几家空着（es 是 null），等着补上一巡。正好在问要不要抢这家的杠时返回 null */
function uncall(ev, s, n) {
  const turns = [],
    lost = []; // 明杠翻出来、现在不再有的宝牌指示牌
  let owed = 0;
  for (const t of split(ev)) {
    const mine = t.who == s,
      es = [];
    let skip = false; // 没有杠，补的那张也就不用摸
    if (mine && t.es.at(-1).type == 'kakan') return null;
    t.es.forEach((e, i) => {
      const kan = mine && (e.type == 'daiminkan' || e.type == 'kakan');
      if (kan) [skip, owed] = [true, owed + 1];
      if (mine && CALLS.includes(e.type)) {
        for (let k = (e.target + 1) % n; k != s; k = (k + 1) % n) turns.push({ who: k, called: de(e.pai), es: null });
        es.push({ type: 'tsumo', actor: s, pai: '?' });
      } else if (e.type == 'dora' && owed && (t.es[i - 1] || {}).type != 'ankan') {
        owed--;
        lost.push(e.dora_marker);
      } else if (e.type == 'tsumo' && skip) skip = false;
      else if (!kan) es.push({ ...e });
    });
    turns.push({ who: t.who, es });
  }
  return { turns, lost };
}
/**
 * 想好怎样当作 s 家没有鸣过牌，返回补上的那几巡各打什么；做不到时返回 null。
 * 先试被鸣的那种牌（看得见的张数最接近原来），再试那一家自己打过的，最后是别的牌；不能影响自己手里任何一张的安全程度和进张。
 * 明杠翻的宝牌跟着没有了：它正好让自己多了宝牌的话，等于连宝牌也改了，这时不做。
 */
function planClosed(ev, me, s, n, own, need) {
  const u = uncall(ev, s, n);
  if (!u || u.lost.some(t => own.includes(dora(t, n)))) return null;
  const { turns } = u,
    now = () => [ev[0], ...turns.flatMap(t => t.es || [])],
    fills = [];
  for (const t of turns.filter(x => !x.es)) {
    const { seen } = look(now(), me, n),
      was = facts(now(), me, n, own, need),
      river = turns.filter(x => x.who == t.who && x.es).flatMap(x => x.es.filter(e => e.type == 'dahai').map(e => de(e.pai)));
    const fit = [...new Set([t.called, ...river, ...kinds(n)])].find(x => {
      if ((seen[x] || 0) > 2 || (t.who == me && own.includes(x))) return false; // 留一张余地：换宝牌指示牌时可能正好用到这种牌
      t.es = filler(t.who, x, me);
      const same = facts(now(), me, n, own, need) == was;
      t.es = null;
      return same;
    });
    if (!fit) return null;
    t.es = filler(t.who, fit, me);
    fills.push(fit);
  }
  return fills;
}
/** 照 planClosed 的结果去掉 s 家的副露。打出的牌、手切摸切都不变 */
function closed(ev, me, s, n, fills) {
  const { turns } = uncall(ev, s, n);
  let i = 0;
  return [ev[0], ...turns.flatMap(t => t.es || filler(t.who, fills[i++], me))];
}
function dora(t, n) {
  if (n == 3 && t[1] == 'm') return t[0] == '1' ? '9m' : '1m';
  for (const ring of ['ESWN', 'PFC']) if (ring.includes(t)) return ring[(ring.indexOf(t) + 1) % ring.length];
  return (+t[0] % 9) + 1 + t[1];
}

// ---------- 巡目 ----------
/** 自己现在是第几巡 */
const turnOf = (ev, me) => 1 + ev.filter(e => e.type == 'dahai' && e.actor == me).length;
const fresh = t => {
  const es = t.es.map(e => ({ ...e }));
  return { ...t, es, out: es.find(e => e.type == 'dahai') || null };
};
const start = k => ({ ...k, tehais: k.tehais.map(h => [...h]) });
/** 这个手番打的牌能不能和同一家别的手番对调：没有被鸣走，不是立直宣言，也不是最后一张 */
const movable = (turns, i) => plain(turns[i]) && i + 1 < turns.length && !CALLS.includes(turns[i + 1].es[0].type);
/** 自己在第 i 个手番摸了 z、打了 d：当作没有这一巡，那张 d 一开始就是 z。手牌和原来一样。找不到 d 的来源时返回 false */
function forget(k0, turns, i, me) {
  const z = turns[i].es[0].pai,
    d = turns[i].out.pai;
  if (z == d) return true;
  const hand = k0.tehais[me].map((t, k) => ({ t, k }));
  for (const t of turns.slice(0, i))
    if (t.who == me)
      for (const e of t.es) {
        if (e.type == 'tsumo') hand.push({ t: e.pai, e });
        else
          for (const u of { dahai: [e.pai], kakan: [e.pai], kita: ['N'] }[e.type] || e.consumed || []) {
            const at = e.tsumogiri ? hand.length - 1 : hand.findIndex(x => x.t == u);
            if (at < 0) return false;
            hand.splice(at, 1);
          }
      }
  const x = hand.findLast(y => y.t == d);
  if (!x) return false;
  if (x.e) x.e.pai = z;
  else k0.tehais[me][x.k] = z;
  return true;
}
/** 去掉一整巡：at 开始的 n 个手番。lines 是别家各自要挪动的手番，第一个打的牌不要了，后面的依次往前补，最后一个就是去掉的那个手番 */
function cut(k0, turns, { at, lines }, me, n) {
  const w = turns.findIndex(t => t.id == at),
    of = id => turns.find(t => t.id == id).out;
  if (!forget(k0, turns, turns.findIndex((t, i) => i >= w && t.who == me), me)) return null;
  for (const line of lines) for (let k = 0; k + 1 < line.length; k++) Object.assign(of(line[k]), { pai: of(line[k + 1]).pai, tsumogiri: of(line[k + 1]).tsumogiri });
  return turns.filter((_, i) => i < w || i >= w + n);
}
/**
 * 想好怎样当作还早几巡：最多退到第 to 巡，至少要退 least 巡，做不到返回 null。返回 {from, to, steps}。
 * 只去掉没有人鸣牌、立直的整巡。优先去掉别家立直之前的（立直之后全场打的都是现物，尽量留着），从后往前，这样牌河开头那几张还在。
 * 方案只在原局面上想一次，剥离别的要素时照着做，各种组合之间才可比。
 */
function planEarlier(ev, me, n, own, need, to = EARLY, least = LEAST) {
  const from = turnOf(ev, me),
    was = facts(ev, me, n, own, need).split(','),
    steps = [];
  if (from - to < least) return null;
  let k0 = start(ev[0]),
    turns = split(ev).map(fresh);
  while (from - steps.length > to) {
    const first = turns.findIndex(t => t.who != me && riichi(t)),
      late = w => first >= 0 && w + n > first;
    const from_ = turns.flatMap((_, w) => (w + n < turns.length && turns.slice(w, w + n).every((_t, k) => movable(turns, w + k)) ? [w] : [])).sort((a, b) => late(a) - late(b) || b - a);
    let hit = null;
    for (const w of from_) if ((hit = tryAt(k0, turns, w, me, n, own, need, was))) break;
    if (!hit) break;
    ({ k0, turns } = hit);
    steps.push(hit.step);
  }
  return steps.length >= least ? { from, to: from - steps.length, steps } : null;
}
/** 去掉从 w 开始的一巡，一家一家地定少打哪一张，让 facts 不变 */
function tryAt(k0, turns, w, me, n, own, need, was) {
  const others = [];
  for (let i = w; i < w + n; i++) {
    const who = turns[i].who;
    if (who == me) continue;
    const at = turns.findIndex(t => t.who == who && riichi(t)),
      before = at >= 0 && i < at;
    if (before && turns.filter((t, k) => t.who == who && k < at && t.out).length <= KEEP) return null;
    const mine = turns.flatMap((t, k) => (t.who == who && movable(turns, k) && (at < 0 || k < at == before) ? [k] : [])), // 立直之前打的和之后打的不能混
      slot = mine.indexOf(i);
    // 不要第 x 张：从它到空出来的位置，依次补上
    const lines = mine.map((_, x) => (x < slot ? mine.slice(x, slot + 1) : mine.slice(slot, x + 1).reverse()).map(k => turns[k].id));
    others.push(lines.sort((a, b) => a.length - b.length));
  }
  const pick = others.map(o => o[0]);
  let best = null,
    gap = Infinity;
  const attempt = () => {
    const k = start(k0),
      t = cut(k, turns.map(fresh), { at: turns[w].id, lines: pick }, me, n);
    if (!t) return Infinity;
    const now = facts(join([k], t), me, n, own, need).split(','),
      g = now.filter((x, i) => x != was[i]).length;
    if (g < gap) [gap, best] = [g, { k0: k, turns: t, step: { at: turns[w].id, lines: [...pick] } }];
    return g;
  };
  if (attempt() == Infinity) return null;
  others.forEach((o, s) => {
    for (const line of o.slice(1)) {
      if (!gap) return;
      const old = pick[s],
        g0 = gap;
      pick[s] = line;
      if (attempt() >= g0) pick[s] = old;
    }
  });
  return gap ? null : best;
}
/** 照 planEarlier 的方案去掉几巡 */
function earlier(ev, plan, me, n) {
  const k0 = start(ev[0]);
  let turns = split(ev).map(fresh);
  for (const step of plan.steps) if (!(turns = cut(k0, turns, step, me, n))) return null;
  return join([k0], turns);
}

/** 改完之后还合不合理：同一种牌不超过 4 张；多摸的几张没有让牌山少到不能立直、不能鸣牌 */
function sound(was, now, me, n) {
  const b = look(now, me, n);
  return b.left >= Math.min(4, look(was, me, n).left) && Object.values(b.seen).every(x => x <= 4);
}
/**
 * 这一手能剥离的“某家副露”和“巡目”。names 把座位换成“下家”之类；返回 {F, turn: [现在第几巡, 退到第几巡] 或 null, adds, strip(ev, S)}。
 * adds：去掉副露时补打、又没有被收回去的副露抵掉的牌，看得见的张数会因此变多（edits.js 的 roomy 要用）。
 * strip 在已经剥离了别的要素的事件上照着做；做不到时返回 null。
 */
function flow(ev, me, n, own, need, names) {
  const fills = {};
  for (let k = 1; k < n; k++) {
    const s = (me + k) % n,
      f = melds(ev, s) >= MELDS && planClosed(ev, me, s, n, own, need);
    if (f && sound(ev, closed(ev, me, s, n, f), me, n)) fills[names(s) + '副露'] = [s, f];
  }
  const p = planEarlier(ev, me, n, own, need),
    F = [...Object.keys(fills), ...(p ? ['巡目'] : [])];
  const strip = (now, S) => {
    let m = S.includes('巡目') ? earlier(now, p, me, n) : now; // 先退巡目：方案按第几次打牌记，去掉副露会多出几次
    if (!m) return null;
    for (const f of F) if (fills[f] && S.includes(f)) m = closed(m, me, fills[f][0], n, fills[f][1]);
    return m == now || sound(ev, m, me, n) ? m : null;
  };
  const adds = Object.values(fills).flatMap(([s, f]) => {
    const back = ev.flatMap(e => (e.actor != s ? [] : CALLS.includes(e.type) ? e.consumed : e.type == 'kakan' ? [e.pai] : [])).map(de);
    return f.filter(t => !back.includes(t) || !back.splice(back.indexOf(t), 1));
  });
  return { F, turn: p && [p.from, p.to], adds, strip };
}

module.exports = { MELDS, THREAT, flow, melds, planClosed, closed, planEarlier, earlier, turnOf, facts, look, risk, sound, split };
