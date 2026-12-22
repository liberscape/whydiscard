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
 * 选一个剥离“自己是亲家 / 立直家是亲家”时的座位平移量 k（1..n-1）：
 * - 新亲家不能是自己；
 * - 新亲家不能是立直家（否则等于没剥离“立直家是亲家”，绝不回退给另一个立直家）；
 * - 自己旧自风与新自风都不能是手里或副露中的对子/刻子/杠（否则凭空多/少役牌）。
 * 找不到合法平移量时返回 null。
 */
function pickDealerShift(n, myOffset, riichiSeats, oya, hasWindConflict) {
  if (hasWindConflict(myOffset)) return null;
  for (let k = 1; k < n; k++) {
    const newOyaOffset = (n - k) % n;
    if (newOyaOffset == myOffset) continue;
    if (hasWindConflict((myOffset + k) % n)) continue;
    const newOyaSeat = (oya + newOyaOffset) % n;
    if (riichiSeats.includes(newOyaSeat)) continue;
    return k;
  }
  return null;
}

/**
 * 按 F 生成全部 2^|F| 种剥离组合。若某一要素在当前手牌下无法合法剥离（如手牌太散导致 noDora 返回 null），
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

module.exports = { rng, newest, pickDealerShift, buildCombos, guard };
