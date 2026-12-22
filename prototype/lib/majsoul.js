'use strict';
// 插件保存的 majsoul-compact-1（天凤牌谱由 app/tenhou.py 先转成同样的写法）→ 内部格式（电脑麻将风格的事件，l = 本局座位，0 为亲家）
// 记号：N 开局 | T 摸牌 | D 打牌(_ 摸切 * 立直) | C 吃(0)碰(1)明杠(2) | G 加杠(2)暗杠(3) | H 和 | L 途中流局 | W 荒牌流局；尾部 d... = 当前全部宝牌指示牌
const C = require('./core'),
  { guard } = require('./common'),
  { ruleOf } = require('./score'),
  fs = require('fs');
const t = s => s[1] + s[0],
  ts = s => (s.match(/\d[mpsz]/g) || []).map(t),
  v = x => (x == '0' ? 5 : +x);
const byNum = (a, b) => v(a) - v(b) || (b == '0') - (a == '0'); // 赤5排在普通5前面（majiang-core 的写法）
const hand = a => {
  const g = { m: [], p: [], s: [], z: [] };
  a.forEach(x => g[x[0]].push(x[1]));
  return [...'mpsz'].map(k => (g[k].length ? k + g[k].sort(byNum).join('') : '')).join('');
};
function parseRound(line) {
  const tk = line.trim().split(' ');
  const [ch, ju, ben, lb, sc, dora, ...hs] = tk[0].slice(1).split('|');
  const J = +ju,
    L = s => (s - J + 4) % 4,
    S = sc.split(',').map(Number),
    H = hs.map(ts),
    ev = [];
  const z0 = H[J].pop();
  if (H.length != 4 || H.some(h => h.length != 13)) throw RangeError('tiles ' + H.map(h => h.length).join('/')); // 配牌少了牌
  ev.push(
    {
      qipai: {
        zhuangfeng: +ch,
        jushu: J,
        changbang: +ben,
        lizhibang: +lb,
        defen: [0, 1, 2, 3].map(l => S[(l + J) % 4]),
        baopai: ts(dora)[0],
        shoupai: [0, 1, 2, 3].map(l => hand(H[(l + J) % 4])),
      },
    },
    { zimo: { l: 0, p: z0 } },
  );
  let res = null,
    nd = 1,
    gang = false;
  const pon = {};
  for (const raw of tk.slice(1)) {
    const o = raw[0];
    const dm = /^[TDG]/.test(raw) ? raw.match(/d((?:\d[mpsz])+)$/) : null;
    const k = dm ? raw.slice(0, dm.index) : raw,
      s = +k[1];
    const newDora = dm ? ts(dm[1]).slice(nd) : [];
    nd += newDora.length;
    const kai = () => newDora.forEach(p => ev.push({ kaigang: { baopai: p } }));
    if (o == 'T') {
      kai();
      ev.push({ [gang ? 'gangzimo' : 'zimo']: { l: L(s), p: t(k.slice(2, 4)) } });
      gang = false;
    } else if (o == 'D') {
      ev.push({ dapai: { l: L(s), p: t(k.slice(2, 4)) + (/_/.test(k) ? '_' : '') + (/\*/.test(k) ? '*' : '') } });
      kai();
    } else if (o == 'C') {
      const [a, ty, tt, fr] = k.slice(1).split(':');
      const T = ts(tt),
        ci = [...fr].findIndex(x => +x != +a),
        dir = { 1: '+', 2: '=', 3: '-' }[(+fr[ci] - a + 4) % 4],
        c = T[ci],
        rest = T.filter((_, i) => i != ci).map(x => x[1]);
      const m =
        ty == '0'
          ? c[0] +
            [...rest.map(x => [x, '']), [c[1], dir]]
              .sort((x, y) => v(x[0]) - v(y[0]))
              .map(x => x.join(''))
              .join('')
          : c[0] + rest.sort((x, y) => v(x) - v(y) || (x == '0') - (y == '0')).join('') + c[1] + dir;
      if (ty == '1') pon[a + c[0] + v(c[1])] = m;
      if (ty == '2') gang = true;
      ev.push({ fulou: { l: L(+a), m } });
    } else if (o == 'G') {
      const [a, ty, tt] = k.slice(1).split(':');
      const all = ts(tt),
        p = all[0],
        n = v(p[1]);
      let m;
      if (ty == '3') m = p[0] + (all.length == 4 ? all.map(x => x[1]).sort().reverse().join('') : p[0] != 'z' && n == 5 ? '5550' : String(n).repeat(4)); // 天凤的写全四张：可能没有赤5
      else {
        m = pon[a + p[0] + n];
        if (!m) throw Error('加杠找不到对应的碰');
        m += p[1];
      }
      ev.push({ gang: { l: L(+a), m } });
      gang = true;
      kai();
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
  }
  return { ev, res, J, S, name: '东南西北'[ch] + (J + 1) + '局' + (+ben ? ben + '本场' : '') };
}
function load(f) {
  const s = fs.readFileSync(f, 'utf8').trim();
  if (s[0] == '{') {
    const j = JSON.parse(s);
    if (j.format != 'majsoul-compact-1') throw Error('不支持的牌谱格式: ' + j.format);
    const rule = ruleOf(j);
    return { uuid: j.uuid, names: j.names, rounds: j.rounds.map((r, i) => ({ ...guard(i, () => parseRound(r)), ura: ts(String((j.ura || [])[i] || '')), rule })) };
  }
  return { uuid: '', names: ['', '', '', ''], rounds: s.split('\n').map(parseRound) };
}
module.exports = { load, parseRound };
