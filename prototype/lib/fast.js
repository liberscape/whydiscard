'use strict';
// 等价提速：按花色缓存面子/搭子分解，替换 majiang-core 的向听计算
const path = require('path').join(require('path').dirname(require.resolve('@kobalab/majiang-core')), 'xiangting.js');
const orig = require(path);
const A = new Map(); // key -> {base:[a,b], rem:[[a,b],...]} 每个 [m,d,g] 压成整数
function dazi(b) {
  let n_pai = 0,
    d = 0,
    g = 0;
  for (let n = 1; n <= 9; n++) {
    n_pai += b[n];
    if (n <= 7 && b[n + 1] == 0 && b[n + 2] == 0) {
      d += n_pai >> 1;
      g += n_pai % 2;
      n_pai = 0;
    }
  }
  d += n_pai >> 1;
  g += n_pai % 2;
  return { a: [0, d, g], b: [0, d, g] };
}
function mianzi(b, n = 1) {
  if (n > 9) return dazi(b);
  let max = mianzi(b, n + 1);
  const upd = r => {
    r.a[0]++;
    r.b[0]++;
    if (r.a[2] < max.a[2] || (r.a[2] == max.a[2] && r.a[1] < max.a[1])) max.a = r.a;
    if (r.b[0] > max.b[0] || (r.b[0] == max.b[0] && r.b[1] > max.b[1])) max.b = r.b;
  };
  if (n <= 7 && b[n] > 0 && b[n + 1] > 0 && b[n + 2] > 0) {
    b[n]--;
    b[n + 1]--;
    b[n + 2]--;
    let r = mianzi(b, n);
    b[n]++;
    b[n + 1]++;
    b[n + 2]++;
    upd(r);
  }
  if (b[n] >= 3) {
    b[n] -= 3;
    let r = mianzi(b, n + 1);
    b[n] += 3;
    upd(r);
  }
  return max;
}
const enc = v => v[0] * 400 + v[1] * 20 + v[2];
function pr(b) {
  const r = mianzi(b);
  const x = enc(r.a),
    y = enc(r.b);
  return x == y ? [x] : [x, y];
}
function suit(b) {
  let k = 0;
  for (let n = 1; n <= 9; n++) k = k * 5 + b[n];
  let e = A.get(k);
  if (e) return e;
  const c = b.slice();
  e = { base: pr(c), rem: [] };
  const seen = new Set();
  for (let n = 1; n <= 9; n++)
    if (c[n] >= 2) {
      c[n] -= 2;
      for (const v of pr(c))
        if (!seen.has(v)) {
          seen.add(v);
          e.rem.push(v);
        }
      c[n] += 2;
    }
  A.set(k, e);
  return e;
}
function X(v, j) {
  let m = (v / 400) | 0,
    r = v - m * 400,
    d = (r / 20) | 0,
    g = r - d * 20;
  let n = j ? 4 : 5;
  if (m > 4) {
    d += m - 4;
    m = 4;
  }
  if (m + d > 4) {
    g += m + d - 4;
    d = 4 - m;
  }
  if (m + d + g > n) g = n - m - d;
  if (j) d++;
  return 13 - m * 3 - d * 2 - g;
}
function yiban(sp) {
  const B = sp._bingpai;
  const M = suit(B.m),
    P = suit(B.p),
    S = suit(B.s);
  const z = B.z;
  let zv = sp._fulou.length * 400,
    z2 = false,
    z3 = false;
  for (let n = 1; n <= 7; n++) {
    if (z[n] >= 3) {
      zv += 400;
      z3 = true;
    } else if (z[n] == 2) {
      zv += 20;
      z2 = true;
    } else if (z[n] == 1) zv += 1;
  }
  let min = 13,
    x;
  const run = (a, b, c, w, j) => {
    for (const m of a)
      for (const p of b) {
        const q = m + p + w;
        for (const s of c) {
          x = X(q + s, j);
          if (x < min) min = x;
        }
      }
  };
  run(M.base, P.base, S.base, zv, false);
  if (M.rem.length) run(M.rem, P.base, S.base, zv, true);
  if (P.rem.length) run(M.base, P.rem, S.base, zv, true);
  if (S.rem.length) run(M.base, P.base, S.rem, zv, true);
  if (z2) run(M.base, P.base, S.base, zv - 20, true);
  if (z3) {
    const seen = new Set();
    for (let n = 1; n <= 7; n++)
      if (z[n] >= 3) {
        const d = z[n] - 2;
        const w = zv - 400 + (d == 1 ? 1 : d == 2 ? 20 : 0);
        if (!seen.has(w)) {
          seen.add(w);
          run(M.base, P.base, S.base, w, true);
        }
      }
  }
  if (min == -1 && sp._zimo && sp._zimo.length > 2) return 0;
  return min;
}
function xiangting(sp) {
  let r = yiban(sp);
  if (sp._fulou.length) return r;
  return Math.min(r, orig.xiangting_guoshi(sp), orig.xiangting_qidui(sp));
}
function tingpai(sp, f = xiangting) {
  if (sp._zimo) return null;
  let pai = [];
  let n0 = f(sp);
  for (let s of ['m', 'p', 's', 'z']) {
    let b = sp._bingpai[s];
    for (let n = 1; n < b.length; n++) {
      if (b[n] >= 4) continue;
      b[n]++;
      if (f(sp) < n0) pai.push(s + n);
      b[n]--;
    }
  }
  return pai;
}
const fast = { ...orig, xiangting_yiban: yiban, xiangting, tingpai };
require.cache[path].exports = fast;
module.exports = { orig, fast };
