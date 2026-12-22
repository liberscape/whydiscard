// 剥离“某家副露”和“巡目”的回归测试：node prototype/tests/flow.js [别的三人牌谱.json …]
// 用 AI 自我对局的牌谱，把轮到自己打牌的每一手都剥离一遍：除了要剥离的那件事，别的都不许变
const fs = require('fs'), path = require('path');
const C = require('../lib/core'), E = require('../lib/edits'), S = require('../lib/sanma'), W = require('../lib/flow'), { toMjai } = require('../lib/mjai'), { parseRound } = require('../lib/majsoul'), { enc } = require('./encode');
let bad = 0;
const ck = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); bad += !ok; console.log(ok ? '通过' : '失败', name, ok ? '' : `${JSON.stringify(got)} 应为 ${JSON.stringify(want)}`); };
const why = f => { try { f(); return ''; } catch (e) { return e.message; } };

/** 自己的手牌走到最后剩什么；中途拿不出要打的牌就说明 */
function hand(ev, me) {
  const h = [...ev[0].tehais[me]];
  for (const e of ev.slice(1)) {
    if (e.actor != me) continue;
    if (e.type == 'tsumo') h.push(e.pai);
    else for (const t of { dahai: [e.pai], kakan: [e.pai], kita: ['N'] }[e.type] || (e.consumed || [])) {
      const i = h.lastIndexOf(t);
      if (i < 0) return '拿不出 ' + t;
      h.splice(i, 1);
    }
  }
  return h.sort().join(' ');
}
/** 摸打的次序对不对 */
function order(ev, n) {
  let turn = ev[0].oya, drawn = false, last = null;
  for (const e of ev.slice(1)) {
    if (e.type == 'tsumo') { if (e.actor != turn || drawn) return '摸牌的次序'; drawn = true; }
    else if (['chi', 'pon', 'daiminkan'].includes(e.type)) { if (e.target != last || (e.type == 'chi' && e.actor != (last + 1) % n)) return '鸣牌的来源'; turn = e.actor; drawn = e.type != 'daiminkan'; }
    else if (e.type == 'dahai') { if (e.actor != turn || !drawn) return '打牌的次序'; last = e.actor; turn = (last + 1) % n; drawn = false; }
    else if (['ankan', 'kakan', 'kita'].includes(e.type)) drawn = false;
  }
  return '';
}
const river = (ev, s) => ev.filter(e => e.type == 'dahai' && e.actor == s).map(e => e.pai).join(' ');

/** 一手：ev 从 start_kyoku 起，names 是各相对座位的叫法；factors(flow) 是这一手的要素，at(剥离结果) 取出事件 */
function one(o, ev, me, n, names, factors, at, [own, tiles]) {
  const old = factors(false), now = factors(true), extra = now.F.slice(old.F.length);
  o.hands++;
  const say = x => { o.bad[x] = (o.bad[x] || 0) + 1; };
  if (now.F.slice(0, old.F.length).join() != old.F.join() || extra.some(f => !/副露$|^巡目$/.test(f)) || !extra.includes('巡目') != !now.turn) say('要素的次序');
  for (const f of old.F) if (JSON.stringify(old.strip([f])) != JSON.stringify(now.strip([f]))) say('旧要素的剥离变了');
  const was = W.facts(ev, me, n, own, tiles).split(','), k = own.length * (n - 1), num = i => i < k && (n == 3 ? /\d[ps]/ : /\d/).test(own[i % own.length]); // 三人的 1 万、9 万按枚数算，和字牌一样
  for (let b = 1; b < 1 << extra.length; b++) {
    const X = extra.filter((_, i) => b >> i & 1), r = now.strip(X), calls = X.filter(x => x != '巡目');
    o.tried++;
    if (!r) { o.skipped++; continue; }
    const e = at(r), f = W.facts(e, me, n, own, tiles).split(',');
    if (hand(e, me) != hand(ev, me)) say('手牌变了');
    if (order(e, n)) say(order(e, n));
    if (!W.sound(ev, e, me, n)) say('牌数不对');
    if (!calls.length && f.join() != was.join()) say('巡目：安全程度或进张变了');
    if (calls.length && f.some((x, i) => num(i) && x != was[i])) say('副露：数牌的安全程度变了'); // 亮出来的牌不再看得见，字牌的枚数和进张会跟着变
    if (!calls.length && W.turnOf(e, me) != now.turn[1]) say('不是说好的那一巡');
    if (X.includes('巡目') && now.turn[0] - now.turn[1] < 3) say('退得太少');
    for (const c of calls) {
      const s = (me + names.indexOf(c.slice(0, 2))) % n;
      o.calls++;
      if (W.melds(e, s)) say('还有副露');
      if (X.length == 1 && river(e, s) != river(ev, s)) say('那一家打的牌变了');
    }
    o.turns += X.includes('巡目');
    // 连宝牌一起去掉时，几套指示牌都得放得下：补打的牌、别的指示牌加起来，同一种不能超过 4 张
    const d = now.F.includes('手里的宝牌') && now.strip([...X, '手里的宝牌']);
    for (const ms of (d && d.marks) || []) {
      const left = [...ms], x = at(d).map(y => (y.dora_marker ? { ...y, dora_marker: left.shift() } : y));
      if (left.length || !W.sound(ev, x, me, n)) say('去掉宝牌：指示牌放不下');
      o.marks++;
    }
  }
}
const fresh = () => ({ hands: 0, tried: 0, skipped: 0, calls: 0, turns: 0, marks: 0, bad: {} });

// ---------- 四人 ----------
const four = fresh(), log = fs.readFileSync(path.join(__dirname, 'data', 'selfplay.jsonl'), 'utf8').split('\n').filter(Boolean);
let shown = null, open3 = 0;
for (const ln of log) for (const rd of JSON.parse(ln).log) {
  const { ev } = parseRound(enc(rd.filter(e => !e.hule && !e.pingju)));
  for (let l = 0; l < 4; l++) ev.forEach((m, i) => {
    if (!(m.zimo && m.zimo.l == l) || i % 3) return; // 每三手取一手，够多了
    const v = C.view(ev, l, i), j = toMjai(v, l);
    if (C.seatPlayer(C.M.Player, v, l).shoupai.lizhi) return;
    one(four, j.ev.slice(1), j.id, 4, E.REL, flow => E.factors(v, l, { flow }), r => r.ev.slice(1), E.hold(C.seatPlayer(C.M.Player, v, l)));
    const { F, turn } = E.factors(v, l);
    if (!shown && turn && F.some(f => /副露$/.test(f))) shown = { v, l, turn, who: F.find(f => /副露$/.test(f)).slice(0, 2) };
    const rs = C.riichiSeats(v, l).length, t = E.threats(v, l);
    if (!rs && t.length) { open3++; if (t.some(k => v.filter(x => x.fulou && x.fulou.l == k).length < 3)) four.bad.威胁 = 1; }
  });
}
ck('四人：剥离副露和巡目，别的都不变', four.bad, {});
ck('四人：试得够多', [four.hands > 1000, four.calls > 100, four.turns > 100, four.skipped < four.tried / 50, open3 > 5, four.marks > 500], Array(6).fill(true));

// ---------- 自由改动 ----------
{
  const { v, l, turn, who } = shown, ev = toMjai(v, l).ev.slice(1), me = toMjai(v, l).id, at = x => x.ev.slice(1), s = (me + E.REL.indexOf(who)) % 4;
  ck('改动：去掉某家的副露', W.melds(at(E.apply(v, l, [{ op: 'closed', who }])), s), 0);
  ck('改动：早 3 巡', W.turnOf(at(E.apply(v, l, [{ op: 'earlier', turns: 3 }])), me), turn[0] - 3);
  const both = at(E.apply(v, l, [{ op: 'closed', who }, { op: 'earlier', turns: 2 }, { op: 'flat_scores' }]));
  ck('改动：几样一起改', [W.melds(both, s), hand(both, me) == hand(ev, me), new Set(both[0].scores).size], [0, true, 1]);
  ck('改动：早太多巡，要说最多能早几巡', /^这一手最多只能当作早 \d+ 巡$/.test(why(() => E.apply(v, l, [{ op: 'earlier', turns: 30 }]))), true);
  ck('改动：turns 写错', ['3', 0, -1, 1.5].map(turns => why(() => E.apply(v, l, [{ op: 'earlier', turns }]))), Array(4).fill('turns 要大于 0 的整数'));
  ck('改动：自己的副露不能去掉', why(() => E.apply(v, l, [{ op: 'closed', who: '自家' }])), '自家没有副露，不用去掉');
}

// ---------- 三人 ----------
const three = fresh();
for (const f of [path.join(__dirname, '../../app/demo/sanma.json'), ...process.argv.slice(2)]) for (const r of S.load(f).rounds) for (let me = 0; me < 3; me++) r.ev.forEach((e, i) => {
  if (!i || e.type != 'tsumo' || e.actor != me) return;
  const v = S.view(r.ev.slice(0, i + 1), me);
  if (v.some(x => x.type == 'reach' && x.actor == me)) return;
  one(three, v, me, 3, ['自家', '下家', '上家'], flow => S.factors(v, me, { flow }), x => x.ev.slice(1), S.hold(new S.Table(v, me)));
});
ck('三人：剥离副露和巡目，别的都不变', three.bad, {});
ck('三人：试得够多', [three.hands > 200, three.calls > 0, three.turns > 20, three.skipped < three.tried / 20], [true, true, true, true]);
console.log(bad ? `\n${bad} 项失败` : '\n全部通过', `（四人 ${JSON.stringify(four)}；三人 ${JSON.stringify(three)}）`);
process.exit(bad ? 1 : 0);
