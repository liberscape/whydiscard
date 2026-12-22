'use strict';
// 三人麻将的牌谱走 lib/sanma.js，输出的写法相同（prep 多一个 players: 3），后面的步骤不用分两套
// strip、table、whatif 的每一手可以带 flow、threat、since6、since7: false，用以前的拆法；east: true 是主 AI 知道这是东风战。见 lib/edits.js 的 factors
// whatif 带 reach: true 时，这一手是宣布立直之后选切哪张：在宣言之前改，再接上宣言
// 命令：prep <牌谱> <座位> <输出>  |  replay <prep> <输出>  |  strip <prep> <positions> <输出>  |  whatif <prep> <请求> <输出>  |  table <prep> <positions> <输出>  |  safe <prep> <positions> <输出>
const fs = require('fs'),
  C = require('./lib/core'),
  { M } = C,
  { load } = require('./lib/majsoul'),
  { toMjai } = require('./lib/mjai'),
  X = require('./lib/edits'),
  { buildCombos, declare, illegal, guard } = require('./lib/common'),
  { render } = require('./lib/render'),
  { table } = require('./lib/table'),
  { replay } = require('./lib/replay'),
  S = require('./lib/sanma');
const [, , cmd, a, b, c] = process.argv;
const rd = f => JSON.parse(fs.readFileSync(f, 'utf8')),
  wr = (f, x) => fs.writeFileSync(f, JSON.stringify(x));
const sanma = f => (s => s[0] == '{' && JSON.parse(s).format == S.FORMAT)(fs.readFileSync(f, 'utf8').trim());
const MJ = ['m', 'p', 's'].flatMap(s => [1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => n + s)).concat([...'ESWNPFC']);
if (cmd == 'prep' && sanma(a)) wr(c, { record: require('path').resolve(a), seat: +b, players: 3, rounds: S.load(a).rounds.map((r, i) => guard(i, () => S.prep(r, +b))) });
else if (cmd == 'prep') {
  const G = load(a),
    seat = +b;
  wr(c, {
    record: require('path').resolve(a),
    seat,
    rounds: G.rounds.map((r, at) => guard(at, () => {
      const l = (seat - r.J + 4) % 4;
      for (let k = 0; k < 4; k++) {
        const w = C.ok(C.view(r.ev, k, r.ev.length - 1), k);
        if (w) throw illegal(r.name, w);
      }
      const v = C.view(r.ev, l, r.ev.length - 1),
        j = toMjai(v, l),
        map = [],
        info = {};
      let n = 1;
      v.forEach((m, i) => {
        const k = m.dapai && /\*/.test(m.dapai.p) ? 3 : 1;
        n += k;
        map.push(n - 1);
        const nx = v[i + 1];
        if (!(nx && nx.dapai && nx.dapai.l == l)) return;
        const w = v.slice(0, i + 1),
          p = C.seatPlayer(M.Player, w, l);
        if (p.shoupai.lizhi) return;
        const cnt = C.seenCount(w, l),
          d = X.danger(w, l),
          T = {};
        for (const x of p.get_dapai(p.shoupai) || []) {
          const t = C.idx(x);
          if (T[MJ[t]]) continue;
          const s = p.shoupai.clone().dapai(x.slice(0, 2));
          T[MJ[t]] = {
            xiangting: M.Util.xiangting(s),
            accept: (M.Util.tingpai(s) || []).reduce((q, y) => q + Math.max(0, 4 - cnt[C.idx(y)]), 0),
            danger: d(t),
          };
        }
        const lz = C.riichiSeats(w, l).length;
        info[n - 1] = { i, tiles: T, riichi: lz, ...(lz ? {} : { open: X.threats(w, l).map(k => X.REL[(k - l + 4) % 4]) }), text: render(w, l) };
      });
      return { name: r.name, l, id: j.id, ev: j.ev, map, info, result: r.res };
    })),
  });
} else if (cmd == 'replay') {
  const P = rd(a);
  wr(
    b,
    P.players == 3 ? S.load(P.record).rounds.map((r, q) => guard(q, () => S.replay(r, P.seat), true)) : load(P.record).rounds.map((r, q) => guard(q, () => replay(r, P.rounds[q].l), true)),
  );
} else {
  const P = rd(a),
    three = P.players == 3,
    R = (three ? S : { load }).load(P.record).rounds,
    E = three ? S : { ...X, table }; // 这几个命令只用到 factors、apply、safer、table，三人的写法和四人一样
  const at = q => {
    const r = R[q.round];
    if (three) return [S.view(r.ev.slice(0, q.event), P.seat), P.seat]; // 事件号从 start_game 数起，比这里多 1
    const l = P.rounds[q.round].l,
      i = P.rounds[q.round].map.findIndex(x => x >= q.event);
    return [C.view(r.ev, l, i), l];
  };
  const req = rd(b);
  if (cmd == 'strip') {
    const out = [];
    for (const q of req) {
      const [v, l] = at(q),
        { F, strip, turn } = E.factors(v, l, q),
        built = buildCombos(F, strip);
      out.push({ ...q, F: built.F, all: built.all, ...(built.skipped.length ? { skipped: built.skipped } : {}), ...(built.F.includes('巡目') ? { turn } : {}) });
    }
    wr(c, out);
  } else if (cmd == 'table')
    wr(
      c,
      req.map(q => E.table(...at(q), q)),
    );
  else if (cmd == 'safe')
    wr(
      c,
      req.map(q => E.safer(...at(q), q.tile, q.keep)),
    );
  else if (cmd == 'whatif') {
    const [v, l] = at(req),
      go = j => (req.reach ? declare(j, M) : j);
    wr(c, {
      base: go(three ? S.wrap(v, l) : toMjai(v, l)),
      cases: req.cases.map(x => {
        try {
          return { ...x, j: go(E.apply(v, l, x.edits, req)) };
        } catch (e) {
          return { ...x, error: e.message };
        }
      }),
    });
  }
}
