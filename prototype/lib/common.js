'use strict';
// 四人、三人改牌谱共用的基础工具：随机数、手牌溯源、换亲家选位、要素组合容错拆解。

const rng = sd => {
  let s = sd >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

// 同一种牌进进出出几张之后，手里剩下的是哪一张（取最近摸到的）：换掉它，之前打出、鸣牌用掉的就不受影响。
// moves 按先后写：摸到是 {at}，用掉 n 张是 {n, drawn}，drawn 表示用掉的就是刚摸的那张。返回那一张的 at，手里没有就是 undefined
function newest(moves) {
  const held = [];
  for (const m of moves) {
    if ('at' in m) held.push(m.at);
    else if (m.drawn) held.pop();
    else held.splice(0, m.n);
  }
  return held.pop();
}

/**
 * 选一个剥离“自己是亲家 / 立直家是亲家 / 副露家是亲家”时的座位平移量 k（1..n-1）：
 * - 新亲家不能是自己；
 * - 新亲家不能是在进攻的家 rivals（否则等于没剥离，或者凭空多出一个更可怕的对手，绝不回退给另一个立直家）；
 * - 自己旧自风与新自风都不能是手里或副露中的对子/刻子/杠（否则凭空多/少役牌）。
 * 找不到合法平移量时返回 null。
 */
function pickDealerShift(n, myOffset, rivals, oya, hasWindConflict) {
  if (hasWindConflict(myOffset)) return null;
  for (let k = 1; k < n; k++) {
    const newOyaOffset = (n - k) % n;
    if (newOyaOffset == myOffset) continue;
    if (hasWindConflict((myOffset + k) % n)) continue;
    const newOyaSeat = (oya + newOyaOffset) % n;
    if (rivals.includes(newOyaSeat)) continue;
    return k;
  }
  return null;
}

/**
 * 当作“手里没有宝牌”时，指示牌换成什么。只换让自己有宝牌的那几张，其余的照旧。新的宝牌要满足：
 * - 不在自己手里，也不靠近自己的手牌（由 fit 判断）；
 * - 别家亮出来的牌里，每一家有几张宝牌和原来一样。不然连别家的打点也一起改了，算出来的就不只是“手里的宝牌”。
 * 指示牌本身也是看得见的一张牌：换上去的那张如果是自己的进张或手里有的，进张张数、字牌的安全程度会跟着变（自己有对子的字牌，单张能差 1～3），
 * 所以先避开 avoid 里的牌，避不开才用。
 * 换成哪一种会带来一点波动，所以给出最多 most 套，打分时每种等价写法用一套（mortal_net.scores）。一套也没有时返回空的，这一项就不单独拆。
 * marks：现在的指示牌；kinds：全部牌种；dora(ind)：指的是哪种牌；held(d)：自己有没有；fit(ind)：能不能用；open：别家各自亮出来的牌 [{牌: 张数}]
 */
function doraSwaps(marks, kinds, { dora, held, fit, open, avoid }, rnd, most = 6) {
  const bad = marks.flatMap((t, i) => (held(dora(t)) ? [i] : []));
  if (!bad.length) return [marks];
  const less = (left, t) => left.map((n, s) => n - (open[s][dora(t)] || 0)),
    want = open.map((_, s) => bad.reduce((n, i) => n + (open[s][dora(marks[i])] || 0), 0)),
    pool = kinds
      .filter(t => !marks.includes(t) && fit(t))
      .map(t => [rnd(), t])
      .sort((x, y) => x[0] - y[0])
      .map(x => x[1]);
  let budget = 20000; // 开了好几次杠时，组合可能很多
  const rest = (got, left, order) => {
    if (left.some(n => n < 0) || budget-- < 0) return null;
    if (got.length == bad.length) return left.some(n => n) ? null : got;
    for (const t of order) {
      const r = got.includes(t) ? null : rest([...got, t], less(left, t), order);
      if (r) return r;
    }
    return null;
  };
  const from = ts => {
    const out = [];
    for (let i = 0; i < ts.length && out.length < most; i++) {
      const got = rest([ts[i]], less(want, ts[i]), [...ts.slice(i + 1), ...ts.slice(0, i)]);
      if (got) out.push(marks.map((t, k) => (bad.includes(k) ? got[bad.indexOf(k)] : t)));
    }
    return out;
  };
  const calm = from(pool.filter(t => !avoid.includes(t)));
  return calm.length ? calm : from(pool);
}
/** 给宝牌指示牌编号：去掉副露可能连杠翻出来的指示牌一起去掉，之后还要认得出剩下的是第几张 */
function numberMarks(ev) {
  let n = 0;
  for (const e of ev) if (e.dora_marker) e.nth = n++;
  return ev;
}
/** 收回编号，换成 j.marks：几套指示牌，每一套按出现的先后写 */
function setMarks(j, swaps) {
  const at = [];
  for (const e of j.ev)
    if ('nth' in e) {
      at.push(e.nth);
      delete e.nth;
    }
  if (swaps.length > 1) j.marks = swaps.map(w => at.map(i => w[i]));
  return j;
}

/**
 * 按 F 生成全部 2^|F| 种剥离组合。若某一要素在当前手牌下无法合法剥离（如手牌太散，找不到能换的宝牌指示牌），
 * 只跳过无法剥离的要素（记进 skipped），保留其余合法要素，而不是把整张要素表一起作废。
 */
function buildCombos(F, strip) {
  const tryAll = list => {
    const all = [];
    for (let s = 0; s < 1 << list.length; s++) {
      const sub = list.filter((_, t) => (s >> t) & 1);
      const j = strip(sub);
      if (!j) return { ok: false, failed: sub };
      all.push(j);
    }
    return { ok: true, all };
  };

  let cur = [...F];
  const skipped = [];
  let res = tryAll(cur);
  if (res.ok) return { F: cur, all: res.all, skipped };

  // 先剔除单独剥离就会失败的要素
  const kept = [];
  for (const f of cur) {
    if (strip([f])) kept.push(f);
    else skipped.push(f);
  }
  cur = kept;
  res = tryAll(cur);

  // 若仍有组合交互失败，从失败组合中优先剔除非立直要素直到全部组合合法
  while (!res.ok && cur.length) {
    const pick = [...res.failed].reverse().find(f => !f.endsWith('立直')) || res.failed[res.failed.length - 1];
    skipped.push(pick);
    cur = cur.filter(f => f !== pick);
    res = tryAll(cur);
  }
  return { F: cur, all: res.ok ? res.all : null, skipped };
}

/** 点数合计不对，多半是改过起始点数的友人场。AI 都是按标准的起始点数训练的，拿去评估没有意义 */
const odd = (total, n) => (n == 4 ? `起始点数不是 25000 的对局暂不支持（这份牌谱四家合计 ${total} 点，应为 100000）` : `起始点数不是 35000 的对局暂不支持（这份牌谱三家合计 ${total} 点，应为 105000）`);
/** 哪一局哪里不合法。起始点数不标准不是牌谱坏了，不说成“不合法” */
const illegal = (name, why) => Error(why.startsWith('起始点数') ? why : name + ' 牌谱不合法: ' + why);

/**
 * 读第 i 局（从 0 数）。内容残缺时，解析会在半路上冒出 TypeError 之类的程序错误，使用者看不懂，换成说得清楚的话；
 * 我们自己抛的 Error 已经写明原因，照原样；any 是连这些也换掉（majiang-core 的报错只有一串手牌）。
 */
function guard(i, read, any) {
  try {
    return read();
  } catch (e) {
    if (e.constructor === Error && !any) throw e;
    throw Error(`第 ${i + 1} 局读不出来，内容可能不完整（${e.message}）。请重新保存这份牌谱再试`);
  }
}

module.exports = { rng, newest, pickDealerShift, doraSwaps, numberMarks, setMarks, buildCombos, odd, illegal, guard };
