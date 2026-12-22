// 改牌谱的回归测试：node prototype/tests/edits.js
// 用 AI 自我对局的牌谱：手里的任何一张都换得了；去掉宝牌时，自己的宝牌清零，别家亮出来的宝牌一张不多一张不少
const fs = require('fs'), path = require('path');
const C = require('../lib/core'), E = require('../lib/edits'), S = require('../lib/sanma'), { table } = require('../lib/table'), { buildCombos, setScores, declare } = require('../lib/common'), { T, toMjai } = require('../lib/mjai'), { parseRound } = require('../lib/majsoul'), { enc } = require('./encode');
let bad = 0;
const ck = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); bad += !ok; console.log(ok ? '通过' : '失败', name, ok ? '' : `${JSON.stringify(got)} 应为 ${JSON.stringify(want)}`); };
const tally = () => { const why = {}; let n = 0; return { why, run(f) { n++; try { f(); } catch (e) { why[e.message] = (why[e.message] || 0) + 1; } }, get n() { return n; } }; };

/** 一家看得见的宝牌：own 自己手里和副露里的张数，red 赤5 的张数，others 别家各亮出来几张（含赤5），marks 指示牌。ev 是 mjai 事件 */
function shown({ id, ev }, next) {
  const five = t => (t.length == 3 ? t.slice(0, 2) : t), hand = [], open = {}, marks = [];
  for (const e of ev.slice(1)) {
    if (e.dora_marker) marks.push(e.dora_marker);
    if (e.type == 'start_kyoku') hand.push(...e.tehais[id]);
    const give = e.type == 'dahai' ? [e.pai] : e.type == 'kakan' ? [] : e.type == 'kita' ? ['N'] : [], out = [...(e.consumed || []), ...(e.type != 'ankan' && e.type != 'tsumo' && e.type != 'dahai' && e.pai ? [e.pai] : [])];
    if (e.actor == id) {
      if (e.type == 'tsumo') hand.push(e.pai);
      for (const t of give) hand.splice(hand.lastIndexOf(t), 1);
      if (['chi', 'pon', 'daiminkan'].includes(e.type)) hand.push(e.pai);           // 副露的牌也留在这里数
    } else if (e.type == 'kakan') (open[e.actor] = open[e.actor] || []).push(e.pai);
    else if (e.type != 'dahai' && out.length) (open[e.actor] = open[e.actor] || []).push(...out);
  }
  const d = marks.map(t => next(five(t))), many = ts => ts.reduce((n, t) => n + d.filter(x => x == five(t)).length, 0);
  return { own: many(hand), red: hand.filter(t => t.length == 3).length, marks: marks.join(' '), others: JSON.stringify(Object.entries(open).map(([s, ts]) => [s, many(ts) + ts.filter(t => t.length == 3).length]).sort()) };
}

// ---------- 四人：每次自己摸牌后，手里每一种牌都换成一张手里没有、场上还有的牌 ----------
const all = tally(), extra = tally(), dora = { bad: {}, hands: 0, kept: 0, none: 0, near: 0, sets: 0 };
const DORA = t => T(C.M.Shan.zhenbaopai(C.tile(C.idx({ E: 'z1', S: 'z2', W: 'z3', N: 'z4', P: 'z5', F: 'z6', C: 'z7' }[t] || t[1] + t[0]))));
const log = fs.readFileSync(path.join(__dirname, 'data', 'selfplay.jsonl'), 'utf8').split('\n').filter(Boolean).slice(0, 60);
for (const ln of log) for (const rd of JSON.parse(ln).log) {
  const { ev } = parseRound(enc(rd.filter(e => !e.hule && !e.pingju)));
  for (let l = 0; l < 4; l++) ev.forEach((m, i) => {
    const z = m.zimo || m.gangzimo;
    if (!z || z.l != l) return;
    const v = C.view(ev, l, i), hand = C.seatPlayer(C.M.Player, v, l).shoupai._bingpai, seen = C.seenCount(v, l);
    const to = [...Array(34).keys()].find(t => seen[t] < 3 && !hand['mpsz'[(t / 9) | 0]][(t % 9) + 1]);
    if (to == null) return;
    for (const s of 'mpsz') for (let k = 1; k < hand[s].length; k++) {
      if (!hand[s][k] || (k == 5 && s != 'z' && hand[s][5] == hand[s][0])) continue; // 只有赤的那张
      all.run(() => E.apply(v, l, [{ op: 'hand', from: T(s + k), to: T(C.tile(to)) }]));
    }
    if (m.gangzimo) extra.run(() => E.apply(v, l, [{ op: 'hand', from: T(z.p), to: T(C.tile(to)) }]));
    const say = x => { dora.bad[x] = i; }, was = shown(toMjai(v, l), DORA), sets = C.doraSwaps(v, l, E.rng(5)), near = E.hold(C.seatPlayer(C.M.Player, v, l)).flat(), calm = C.doraSwaps(v, l, E.rng(5), near.map(t => ({ E: 'z1', S: 'z2', W: 'z3', N: 'z4', P: 'z5', F: 'z6', C: 'z7' }[t] || t[1] + t[0])));
    dora.hands++;
    if (!sets.length) dora.none++;
    if (!calm.length != !sets.length) say('避开进张以后反而没有了');
    const fresh = calm.map(w => w.filter((t, k) => t != [ev[0].qipai.baopai, ...v.flatMap(x => (x.kaigang ? [x.kaigang.baopai] : []))][k]));
    if (was.own) dora.near += fresh.flat().some(t => near.includes(T(t)));
    if (new Set(sets.map(String)).size != sets.length || sets.length > 6) say('同一套给了两次，或给得太多');
    for (const marks of sets) {
      const w = C.noDora(v, l, marks), now = shown(toMjai(w, l), DORA);
      if (C.ok(w, l)) say(C.ok(w, l));
      if (now.own || now.red) say('自己还有宝牌');
      if (now.others != was.others) say('别家亮出来的宝牌变了');
      if (!was.own && now.marks != was.marks) say('没有宝牌也换了指示牌');
      dora.sets++;
      dora.kept += !was.own && was.red > 0;
    }
  });
}
ck('四人：手里的牌都换得了', [all.n > 10000, all.why], [true, {}]);
ck('四人：杠之后摸的牌也换得了', [extra.n > 10, extra.why], [true, {}]);
ck('四人：去掉宝牌后都合法，别家的不变', [dora.bad, dora.hands > 1000, dora.kept > 50, dora.none < dora.hands / 10, dora.near < dora.hands / 50], [{}, true, true, true, true]);

// ---------- 三人 ----------
const three = tally(), dora3 = { bad: {}, hands: 0, sets: 0 }, NEXT = t => S.next(t), KINDS = ['1m', '9m', ...[...'123456789'].flatMap(n => [n + 'p', n + 's']), ...'ESWPFC'];
for (const r of S.load(path.join(__dirname, '../../app/demo/sanma.json')).rounds) for (let me = 0; me < 3; me++) r.ev.forEach((e, i) => {
  if (!i || e.type != 'tsumo' || e.actor != me) return;
  const v = S.view(r.ev.slice(0, i + 1), me), t = new S.Table(v, me), to = KINDS.find(x => (t.seen[x] || 0) < 3 && !t.hand[me].some(y => y.slice(0, 2) == x));
  if (to) for (const from of new Set(t.hand[me])) three.run(() => S.apply(v, me, [{ op: 'hand', from, to }]));
  const { F, strip } = S.factors(v, me, { flow: false }), j = F.includes('手里的宝牌') && strip(['手里的宝牌']), was = shown(S.wrap(v, me), NEXT);
  dora3.hands++;
  for (const marks of j ? j.marks || [null] : []) {
    const left = marks && [...marks], now = shown(marks ? { ...j, ev: j.ev.map(x => (x.dora_marker ? { ...x, dora_marker: left.shift() } : x)) } : j, NEXT);
    if (now.own || now.red) dora3.bad.自己还有宝牌 = i;
    if (now.others != was.others) dora3.bad.别家亮出来的宝牌变了 = i;
    dora3.sets++;
  }
});
ck('三人：手里的牌都换得了', [three.n > 2000, three.why], [true, {}]);
ck('三人：去掉宝牌后，别家的不变', [dora3.bad, dora3.sets > 200], [{}, true]);

// ---------- 自己打出赤5万，下家碰走，之后又摸到一张加杠 ----------
const ev = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'z1', shoupai: ['m0123p45789s123z2', 'm559p1236s456z344', 'm147p147s1478z567', 'm258p258s258z667'] } },
  { zimo: { l: 0, p: 'p9' } }, { dapai: { l: 0, p: 'm0' } }, { fulou: { l: 1, m: 'm550-' } }, { dapai: { l: 1, p: 'm9' } },
  { zimo: { l: 2, p: 'z5' } }, { dapai: { l: 2, p: 'm1' } }, { zimo: { l: 3, p: 'z7' } }, { dapai: { l: 3, p: 'm2' } }, { zimo: { l: 0, p: 's4' } }, { dapai: { l: 0, p: 'z2' } },
  { zimo: { l: 1, p: 'm5' } }, { gang: { l: 1, m: 'm550-5' } }, { gangzimo: { l: 1, p: 'p7' } }, { kaigang: { baopai: 'z1' } }, { dapai: { l: 1, p: 'p1' } },
  { zimo: { l: 2, p: 'z5' } }, { dapai: { l: 2, p: 'm4' } }, { zimo: { l: 3, p: 'z7' } }, { dapai: { l: 3, p: 'p2' } }, { zimo: { l: 0, p: 's5' } }];
const v = C.view(ev, 0, ev.length - 1);
ck('四人：已经被别家碰走的赤5 不是“手里的宝牌”，不动它', [C.ok(v, 0), E.factors(v, 0).F.includes('手里的宝牌'), C.noDora(v, 0, ['z1', 'z1']).find(m => m.gang).gang.m], [null, false, 'm550-5']);
const hide = Array(13).fill('?'), cut = (actor, pai) => ({ type: 'dahai', actor, pai, tsumogiri: false }), draw = (actor, pai = '?') => ({ type: 'tsumo', actor, pai });
const ev3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: 'E', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [['5pr', '1p', '2p', '3p', '7p', '8p', '9p', '1s', '2s', '3s', 'S', 'W', 'W'], hide, hide] },
  draw(0, '9p'), cut(0, '5pr'), { type: 'pon', actor: 1, target: 0, pai: '5pr', consumed: ['5p', '5p'] }, cut(1, '9m'), draw(2), cut(2, '1m'), draw(0, '4s'), cut(0, '4s'),
  draw(1), { type: 'kakan', actor: 1, pai: '5p', consumed: ['5p', '5p', '5pr'] }, draw(1), { type: 'dora', dora_marker: 'F' }, cut(1, '1p'), draw(2), cut(2, '1m'), draw(0, '5s')];
ck('三人：已经被别家碰走的赤5 不动', S.factors(ev3, 0).strip(['手里的宝牌']).ev.filter(e => ['pon', 'kakan'].includes(e.type)).map(e => [e.pai, ...e.consumed]), [['5pr', '5p', '5p'], ['5p', '5p', '5p', '5pr']]);
// 碰了别家打出来的赤5，之后又摸到一张加杠：都是自己的，一起变成普通5，前后要一致
const evOwn = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'z1', shoupai: ['m55p1236s456z34456', 'm0123p45789s123z7', 'm147p147s1478z567', 'm258p258s258z667'] } },
  { zimo: { l: 0, p: 'z1' } }, { dapai: { l: 0, p: 'z1_' } }, { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'm0' } }, { fulou: { l: 0, m: 'm550+' } }, { dapai: { l: 0, p: 'z3' } },
  { zimo: { l: 1, p: 's9' } }, { dapai: { l: 1, p: 's9_' } }, { zimo: { l: 2, p: 's9' } }, { dapai: { l: 2, p: 's9_' } }, { zimo: { l: 3, p: 's1' } }, { dapai: { l: 3, p: 's1_' } },
  { zimo: { l: 0, p: 'm5' } }, { gang: { l: 0, m: 'm550+5' } }, { gangzimo: { l: 0, p: 'p7' } }, { kaigang: { baopai: 'm9' } }];
const vOwn = C.view(evOwn, 0, evOwn.length - 1), wOwn = C.noDora(vOwn, 0, C.doraSwaps(vOwn, 0, E.rng(5))[0]);
ck('四人：自己碰来的赤5 换成普通5，加杠和那张弃牌也跟着变', [C.ok(vOwn, 0), C.ok(wOwn, 0), wOwn.find(m => m.gang).gang.m, wOwn[4].dapai.p], [null, null, 'm555+5', 'm5']);

// ---------- 宝牌在别家的副露里；副露家是亲家；西入以后的“接近终局” ----------
const quiet = { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000] };
const evPon = [ // 亲家（上家）碰了宝牌 5 索，自己手里也有一张
  { qipai: { ...quiet, baopai: 's4', shoupai: ['m19p19s55z1234567', 'm123p456s5789z124', 'm258p258s258z5566', 'm147p147s147z3367'] } },
  { zimo: { l: 0, p: 'm1' } }, { dapai: { l: 0, p: 'm9' } }, { zimo: { l: 1, p: 'z7' } }, { dapai: { l: 1, p: 'z7_' } }, { zimo: { l: 2, p: 'm9' } }, { dapai: { l: 2, p: 's5' } },
  { fulou: { l: 0, m: 's555=' } }, { dapai: { l: 0, p: 'z1' } }, { zimo: { l: 1, p: 'm4' } }];
const vPon = C.view(evPon, 1, evPon.length - 1), fPon = E.factors(vPon, 1), bPon = buildCombos(fPon.F, fPon.strip);
ck('四人：宝牌被别家碰走、换不了又不牵连它的，不单独拆，并说明', [C.ok(vPon, 1), fPon.F.includes('手里的宝牌'), bPon.F.includes('手里的宝牌'), bPon.skipped, table(vPon, 1).strippable.includes('手里的宝牌')], [null, true, false, ['手里的宝牌'], false]);

const evOpen = q => [ // 亲家（上家）碰了三组，没有人立直
  { qipai: { ...quiet, ...q, baopai: 'm1', shoupai: ['m55p55s55z1234567', 'm4567p456s5789z67', 'm258p258s258z5566', 'm147p147s147z5667'] } },
  { zimo: { l: 0, p: 'p9' } }, { dapai: { l: 0, p: 'p9_' } }, { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'p9_' } }, { zimo: { l: 2, p: 'm9' } }, { dapai: { l: 2, p: 's5' } }, { fulou: { l: 0, m: 's555=' } }, { dapai: { l: 0, p: 'z1' } },
  { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'p9_' } }, { zimo: { l: 2, p: 'm9' } }, { dapai: { l: 2, p: 'p5' } }, { fulou: { l: 0, m: 'p555=' } }, { dapai: { l: 0, p: 'z2' } },
  { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'p9_' } }, { zimo: { l: 2, p: 'm9' } }, { dapai: { l: 2, p: 'm5' } }, { fulou: { l: 0, m: 'm555=' } }, { dapai: { l: 0, p: 'z3' } }, { zimo: { l: 1, p: 's1' } }];
const see = (x, l) => C.view(x, l, x.length - 1), vOpen = see(evOpen({}), 1), oOpen = E.factors(vOpen, 1), jOpen = oOpen.strip(['副露家是亲家']);
const sk1 = j => j.ev[1], calls = j => new Set(j.ev.filter(e => e.type == 'pon').map(e => e.actor));
ck('四人：没有人立直，副露三组的亲家单独拆一项', [C.ok(vOpen, 1), oOpen.F.includes('副露家是亲家'), oOpen.F.includes('立直家是亲家')], [null, true, false]);
ck('四人：拆掉以后，那一家不是亲家，自己也不是', [calls(jOpen).size, calls(jOpen).has(sk1(jOpen).oya), jOpen.id == sk1(jOpen).oya], [1, false, false]);
ck('四人：关掉开关，或回看以前的记录时没有这一项', [{ threat: false }, { since6: false }].map(o => E.factors(vOpen, 1, o).F.includes('副露家是亲家')), [false, false]);
const mine = E.factors(see(evOpen({}), 0), 0);
ck('四人：自己是亲家时照旧', mine.F.includes('自己是亲家'), true);

const west = q => { const x = see(evOpen({ ...q }), 1); return { x, o: E.factors(x, 1) }; };
const w2 = west({ zhuangfeng: 2, jushu: 1 }), j2 = w2.o.strip(['接近终局']);
ck('四人：西 2 局当作南 1 局，亲家还是那一家', [w2.o.F.includes('接近终局'), sk1(j2).bakaze, sk1(j2).kyoku, calls(j2).has(sk1(j2).oya)], [true, 'S', 1, true]);
ck('四人：西 1 局也拆，南 1 局不拆，南 2 局挪到南 1 局', [west({ zhuangfeng: 2 }), west({ zhuangfeng: 1 }), west({ zhuangfeng: 1, jushu: 1 })].map(y => y.o.F.includes('接近终局')).concat(sk1(west({ zhuangfeng: 1, jushu: 1 }).o.strip(['接近终局'])).kyoku), [true, false, true, 1]);
ck('四人：以前的记录里，西场没有这一项', E.factors(w2.x, 1, { since6: false }).F.includes('接近终局'), false);
// 东风战，而且主 AI 知道：东 2 局起就拆；南入以后每一局都可能是最后一局，和东 1 局比
const short = q => E.factors(see(evOpen(q), 1), 1, { east: true });
ck('四人：东风战从东 2 局起拆“接近终局”，当成半庄的 AI 不拆', [short({}), short({ jushu: 1 }), west({ jushu: 1 }).o].map(o => o.F.includes('接近终局')), [false, true, false]);
ck('四人：东 3 局挪到东 1 局，南 1 局也当作东 1 局', [{ jushu: 2 }, { zhuangfeng: 1 }].map(q => (k => [k.bakaze, k.kyoku])(sk1(short(q).strip(['接近终局'])))), [['E', 1], ['E', 1]]);
const eastHand = evOpen({ zhuangfeng: 1 });
eastHand[0].qipai.shoupai[1] = 'm4567p456s578z266';
ck('四人：东风战南入后手里有南，换场风会改变役牌，不拆', E.factors(see(eastHand, 1), 1, { east: true }).strip(['接近终局']), null);

// ---------- 点数拉平以后，同分的名次只看座位，所以各种名次都备一套 ----------
const place = (s, me) => s.filter((x, i) => i != me && x > s[me]).length;
/** 每套点数：合计不变、没有人和自己同分、自己依次排在同分那几家的第一到最后，和拉平的点数差不到一千 */
const even = (j, n, paid = []) => {
  const now = j.ev[1].scores, after = s => s.map((x, i) => x - (paid.includes(i) ? 1000 : 0));
  return (j.scores || []).map(s => [s.reduce((a, b) => a + b) == now.reduce((a, b) => a + b), s.every((x, i) => x % 100 == 0 && Math.abs(x - now[i]) < 1000), after(s).filter(x => x == after(s)[j.id]).length, place(after(s), j.id)].join());
};
const want = (k, up = 0) => Array.from({ length: k }, (_, i) => ['true', 'true', 1, i + up].join());
const uneven = evOpen({ defen: [40000, 30000, 20000, 10000], jushu: 2, zhuangfeng: 1 }), oUneven = E.factors(see(uneven, 1), 1);
for (const S1 of [['点数状况'], ['点数状况', '接近终局'], ['点数状况', '副露家是亲家']]) ck('四人：没有人立直，四种名次各一套点数：' + S1, even(oUneven.strip(S1), 4), want(4));
ck('四人：别的组合、以前的记录，都没有这几套', [oUneven.strip(['接近终局']).scores, E.factors(see(uneven, 1), 1, { since7: false }).strip(['点数状况']).scores], [undefined, undefined]);
ck('四人：手动拉平点数也一样；又写成别的点数就不用', [[{ op: 'flat_scores' }], [{ op: 'flat_scores' }, { op: 'scores', values: [25000, 25000, 25000, 25000] }]].map(e => even(E.apply(see(uneven, 1), 1, e), 4)), [want(4), []]);
const start = (scores, kyotaku) => ({ type: 'start_kyoku', kyotaku, scores }), paid = s => ({ type: 'reach_accepted', actor: s });
const flatted = (n, me, stick, who) => setScores({ id: me, ev: [{ type: 'start_game' }, start(Array(n).fill((n == 4 ? 25000 : 35000) - (stick * 1000) / n).map((x, i) => (n == 4 ? x : Math.floor(x / 100) * 100 + (i < (stick * 10) % 3 ? 100 : 0))), stick), ...who.map(paid)] }, n);
for (const [n, me, stick, who, k, up] of [[4, 0, 0, [2], 3, 0], [4, 3, 1, [0, 1], 2, 0], [4, 1, 2, [0, 2, 3], 0, 0], [4, 1, 0, [1, 2], 2, 2], [3, 0, 0, [], 3, 0], [3, 1, 1, [2], 2, 0], [3, 2, 2, [0], 2, 0], [3, 0, 1, [1, 2], 0, 0]])
  ck(`${n} 人：座位 ${me}、供托 ${stick}、立直的是 ${who.join('、') || '没有人'}`, even(flatted(n, me, stick, who), n, who), want(k, up));

// ---------- 立直时切哪张：改动以后接上宣言 ----------
const tenpai = q => ({ id: 0, ev: [{ type: 'start_game' }, { type: 'start_kyoku', scores: [1000, 0, 0, 0], tehais: [['1m', '2m', '3m', '4p', '5pr', '6p', '7s', '8s', '9s', 'E', 'E', 'E', 'P'], [], [], []] }, { type: 'tsumo', actor: 0, pai: '9m' }, ...q] });
ck('接上宣言；开过暗杠也认得', [declare(tenpai([]), C.M).ev.at(-1), declare(tenpai([{ type: 'dahai', actor: 0, pai: '9m' }, { type: 'tsumo', actor: 0, pai: 'E' }, { type: 'ankan', actor: 0, consumed: ['E', 'E', 'E', 'E'] }, { type: 'tsumo', actor: 0, pai: 'C' }]), C.M).ev.length], [{ type: 'reach', actor: 0 }, 8]);
const poor = tenpai([]), apart = tenpai([]);
poor.ev[1].scores = [900, 0, 0, 0];
apart.ev[1].tehais[0][0] = '9p';
ck('没听牌、不到 1000 点就说清楚', [apart, poor].map(j => { try { return declare(j, C.M); } catch (e) { return e.message; } }), ['改完以后手牌没有听牌，不能立直', '自家已经立直，开局点数不能少于 1000']);
ck('什么都不去掉就已经不合法：不拆，也不会一直转', buildCombos(['点数状况'], () => null).all, null);

const windHand = evOpen({ zhuangfeng: 2, jushu: 1 });
windHand[0].qipai.shoupai[1] = 'm4567p456s578z367';
ck('四人：手里有西，换场风会改变役牌，不拆', E.factors(see(windHand, 1), 1).strip(['接近终局']), null);

const evOpen3 = bakaze => [
  { type: 'start_kyoku', bakaze, dora_marker: '1p', kyoku: 2, honba: 0, kyotaku: 0, oya: 1, scores: [35000, 35000, 35000], tehais: [['4p', '5p', '6p', '7p', '8p', '1s', '2s', '3s', '7s', '8s', '9s', 'P', 'P'], hide, hide] },
  draw(1), cut(1, '1m'), draw(2), cut(2, '5s'), { type: 'pon', actor: 1, target: 2, pai: '5s', consumed: ['5s', '5s'] }, cut(1, '1m'), draw(2), cut(2, '4s'), { type: 'pon', actor: 1, target: 2, pai: '4s', consumed: ['4s', '4s'] }, cut(1, '1m'),
  draw(2), cut(2, '9m'), draw(0, '9m'), cut(0, '9m'), draw(1), cut(1, '9m'), draw(2), cut(2, '6s'), { type: 'pon', actor: 1, target: 2, pai: '6s', consumed: ['6s', '6s'] }, cut(1, '9p'), draw(2), cut(2, '9p'), draw(0, 'F')];
const o3 = S.factors(evOpen3('E'), 0), j3 = o3.strip(['副露家是亲家']), w3 = S.factors(evOpen3('W'), 0), k3 = w3.strip(['接近终局']);
ck('三人：副露三组的亲家单独拆一项', [o3.F.includes('副露家是亲家'), calls(j3).has(sk1(j3).oya), j3.id == sk1(j3).oya, S.factors(evOpen3('E'), 0, { since6: false }).F.includes('副露家是亲家')], [true, false, false, false]);
ck('三人：西 2 局当作南 1 局', [w3.F.includes('接近终局'), sk1(k3).bakaze, sk1(k3).kyoku, S.factors(evOpen3('S'), 0).F.includes('接近终局'), S.factors(evOpen3('W'), 0, { since6: false }).F.includes('接近终局')], [true, 'S', 1, true, false]);

// ---------- 吃牌顺子中的宝牌、副露风牌剥亲家、双立直剥亲家、三麻摸切北后拔北、buildCombos 降级、自己立直<1000、三家和了、不认识的事件、抢杠 asked ----------
const evChi = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'm3', shoupai: ['m1135p2378s1267z5', 'm123p123s123z1234', 'm456p456s456z1234', 'm478p789s789z1234'] } },
  { zimo: { l: 0, p: 'z6' } }, { dapai: { l: 0, p: 'z6_' } },
  { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'p9_' } },
  { zimo: { l: 2, p: 's9' } }, { dapai: { l: 2, p: 's9_' } },
  { zimo: { l: 3, p: 's8' } }, { dapai: { l: 3, p: 'm4' } },
  { fulou: { l: 0, m: 'm34-5' } },
];
ck('四人：吃牌中第2张是宝牌也能识别', E.factors(C.view(evChi, 0, evChi.length - 1), 0).F.includes('手里的宝牌'), true);

const evWind = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'm1', shoupai: ['m234p234s234z1156', 'm123p123s123z1234', 'm456p456s456z2347', 'm789p789s789z2347'] } },
  { zimo: { l: 0, p: 'z7' } }, { dapai: { l: 0, p: 'z7_' } },
  { zimo: { l: 1, p: 'p9' } }, { dapai: { l: 1, p: 'z1' } },
  { fulou: { l: 0, m: 'z111+' } },
];
ck('四人：碰了自风东时不剥离自己是亲家', E.factors(C.view(evWind, 0, evWind.length - 1), 0).F.includes('自己是亲家'), false);

const evWind3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: '1p', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [['1p', '2p', '3p', '5p', '6p', '7p', '1s', '2s', '3s', 'E', 'E', 'P', 'F'], hide, hide] },
  draw(0, 'C'), cut(0, 'C'), draw(1), cut(1, 'E'), { type: 'pon', actor: 0, target: 1, pai: 'E', consumed: ['E', 'E'] },
];
ck('三人：碰了自风东时不剥离自己是亲家', S.factors(evWind3, 0).F.includes('自己是亲家'), false);

const evDblR3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: '1p', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [hide, ['1p', '2p', '3p', '5p', '6p', '7p', '1s', '2s', '3s', '9s', 'P', 'F', 'C'], hide] },
  draw(0), { type: 'reach', actor: 0 }, cut(0, '1m'), { type: 'reach_accepted', actor: 0 },
  draw(1, '9m'), cut(1, '9m'),
  draw(2), { type: 'reach', actor: 2 }, cut(2, '1m'), { type: 'reach_accepted', actor: 2 },
  draw(0), { type: 'dahai', actor: 0, pai: '9m', tsumogiri: true }, draw(1, '4p'),
];
ck('三人：双立直时不把另一个立直家变成亲家', S.factors(evDblR3, 1).F.includes('立直家是亲家'), false);

// 三人双立直且目标牌已见 3 张：各换一张撞 5 张上限，应自动退回在两家立直后换 1 张共同现物
const evDblSafe3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: '1p', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [hide, ['1p', '2p', '3p', '5p', '6p', '7p', '1s', '2s', '3s', '9s', 'P', 'P', 'P'], hide] },
  draw(0), cut(0, '1m'), draw(1, '9m'), cut(1, '9m'), draw(2), cut(2, '1m'),
  draw(0), { type: 'reach', actor: 0 }, cut(0, '9m'), { type: 'reach_accepted', actor: 0 },
  draw(1, 'F'), cut(1, 'F'),
  draw(2), { type: 'reach', actor: 2 }, cut(2, '9m'), { type: 'reach_accepted', actor: 2 },
  draw(0), { type: 'dahai', actor: 0, pai: 'C', tsumogiri: true }, draw(1, '4p'),
];
ck('三人：双立直已见3张时 safer 退回单张共同现物', S.safer(evDblSafe3, 1, 'P', ['9s']).all.length > 0, true);

const evKitaDisc = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: '1p', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [['1p', '2p', '3p', '5p', '6p', '7p', '1s', '2s', '3s', 'N', 'P', 'F', 'C'], hide, hide] },
  draw(0, 'N'), { type: 'dahai', actor: 0, pai: 'N', tsumogiri: true },
  draw(1), cut(1, '1m'), draw(2), cut(2, '1m'),
  draw(0, '9s'), { type: 'kita', actor: 0, pai: 'N' }, draw(0, '4p'),
];
ck('三人：摸切过北后再拔起手北，strip(自己拔的北) 仍合法', Boolean(S.factors(evKitaDisc, 0).strip(['自己拔的北'])), true);

const deg = buildCombos(['A', 'B', 'C'], sub => (sub.includes('B') ? null : sub));
ck('buildCombos：单要素失败只跳过它，保留其余要素', [deg.F, deg.skipped, deg.all.length], [['A', 'C'], ['B'], 4]);

const evSelfR = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'z1', shoupai: ['m123p123s123456z2', 'm456p456s456z1234', 'm789p789s789z1234', 'm112p223s334z5567'] } },
  { zimo: { l: 0, p: 'z2' } }, { dapai: { l: 0, p: 'z2*' } },
  { zimo: { l: 1, p: 'p1' } }, { dapai: { l: 1, p: 'p1_' } },
  { zimo: { l: 2, p: 's1' } }, { dapai: { l: 2, p: 's1_' } },
  { zimo: { l: 3, p: 'm9' } }, { dapai: { l: 3, p: 'm9_' } },
  { zimo: { l: 0, p: 'z5' } },
];
let selfRErr = '';
try { E.apply(C.view(evSelfR, 0, evSelfR.length - 1), 0, [{ op: 'scores', values: [500, 33500, 33000, 33000] }]); } catch (e) { selfRErr = e.message; }
ck('四人：自己立直后开局点数<1000 被拦', selfRErr.includes('自家已经立直'), true);

const evSelfR3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: '1p', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [['1p', '2p', '3p', '5p', '6p', '7p', '1s', '2s', '3s', '4s', '5s', '6s', 'E'], hide, hide] },
  draw(0, 'E'), { type: 'reach', actor: 0 }, cut(0, 'E'), { type: 'reach_accepted', actor: 0 }, draw(1), cut(1, '1m'), draw(2), cut(2, '1m'), draw(0, '9s'),
];
let selfR3Err = '';
try { S.apply(evSelfR3, 0, [{ op: 'scores', values: [500, 52500, 52000] }]); } catch (e) { selfR3Err = e.message; }
ck('三人：自己立直后开局点数<1000 被拦', selfR3Err.includes('自家已经立直'), true);

const evKakan = ev.slice(0, 13); // 停在下家加杠 m550-5 那一步
ck('四人：别家加杠时 table.asked 正确', table(C.view(evKakan, 0, evKakan.length - 1), 0).asked, { who: '下家', t: '5m', by: 'kakan' });

const rTriple = parseRound('N0|0|0|0|25000,25000,25000,25000|1m|1m2m3m4m5m6m7m8m9m1p2p3p4p5p|1s2s3s4s5s6s7s8s9s5p6p7p8p|1z2z3z4z5z6z7z1m2m3m4m5m6m|1z2z3z4z5z6z7z1s2s3s4s5s6s T09p D09p_ L5@0');
ck('四人：L5 保留途中流局类型', rTriple.res, { type: '途中流局', why: 5, seat: 0 });
// 脚本不认识的事件记成 ?事件名（特殊规则才有）。跳过会分析出错的牌局，要明说不支持
const refuse = f => { try { f(); return '没有报错'; } catch (e) { return e.message; } };
ck('四人、三人：有不认识的事件就拒绝并说明', [
  refuse(() => parseRound('N0|0|0|0|25000,25000,25000,25000|1m|1m2m3m4m5m6m7m8m9m1p2p3p4p5p|1s2s3s4s5s6s7s8s9s5p6p7p8p|1z2z3z4z5z6z7z1m2m3m4m5m6m|1z2z3z4z5z6z7z1s2s3s4s5s6s ?ChangeTile T09p')),
  refuse(() => S.parseRound('N0|0|0|0|35000,35000,35000|1p|1p2p3p4p5p6p7p8p9p1s2s3s4s1z|5s6s7s8s9s1z2z3z4z5z6z7z1p|1s2s3s4s5s6s7s8s9s1z2z3z4z ?ChangeTile')),
].map(x => x.includes('不认识的事件 ChangeTile')), [true, true]);

console.log(bad ? `\n${bad} 项失败` : '\n全部通过', `（换牌 ${all.n + extra.n + three.n} 次）`);
process.exit(bad ? 1 : 0);
