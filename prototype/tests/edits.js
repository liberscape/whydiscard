// 改牌谱的回归测试：node prototype/tests/edits.js
// 用 AI 自我对局的牌谱：手里的任何一张都换得了；赤5 被别家碰走、之后又加杠，去掉宝牌时前后要一致
const fs = require('fs'), path = require('path');
const C = require('../lib/core'), E = require('../lib/edits'), S = require('../lib/sanma'), { table } = require('../lib/table'), { buildCombos } = require('../lib/common'), { T } = require('../lib/mjai'), { parseRound } = require('../lib/majsoul'), { enc } = require('./encode');
let bad = 0;
const ck = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); bad += !ok; console.log(ok ? '通过' : '失败', name, ok ? '' : `${JSON.stringify(got)} 应为 ${JSON.stringify(want)}`); };
const tally = () => { const why = {}; let n = 0; return { why, run(f) { n++; try { f(); } catch (e) { why[e.message] = (why[e.message] || 0) + 1; } }, get n() { return n; } }; };

// ---------- 四人：每次自己摸牌后，手里每一种牌都换成一张手里没有、场上还有的牌 ----------
const all = tally(), extra = tally(), dora = {};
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
    const w = C.noDora(v, l, E.rng(5));
    if (w && C.ok(w, l)) dora[C.ok(w, l)] = i;
  });
}
ck('四人：手里的牌都换得了', [all.n > 10000, all.why], [true, {}]);
ck('四人：杠之后摸的牌也换得了', [extra.n > 10, extra.why], [true, {}]);
ck('四人：去掉宝牌后都合法', dora, {});

// ---------- 三人 ----------
const three = tally(), KINDS = ['1m', '9m', ...[...'123456789'].flatMap(n => [n + 'p', n + 's']), ...'ESWPFC'];
for (const r of S.load(path.join(__dirname, '../../app/demo/sanma.json')).rounds) for (let me = 0; me < 3; me++) r.ev.forEach((e, i) => {
  if (!i || e.type != 'tsumo' || e.actor != me) return;
  const v = S.view(r.ev.slice(0, i + 1), me), t = new S.Table(v, me), to = KINDS.find(x => (t.seen[x] || 0) < 3 && !t.hand[me].some(y => y.slice(0, 2) == x));
  if (to) for (const from of new Set(t.hand[me])) three.run(() => S.apply(v, me, [{ op: 'hand', from, to }]));
});
ck('三人：手里的牌都换得了', [three.n > 2000, three.why], [true, {}]);

// ---------- 自己打出赤5万，下家碰走，之后又摸到一张加杠 ----------
const ev = [
  { qipai: { zhuangfeng: 0, jushu: 0, changbang: 0, lizhibang: 0, defen: [25000, 25000, 25000, 25000], baopai: 'z1', shoupai: ['m0123p45789s123z2', 'm559p1236s456z344', 'm147p147s1478z567', 'm258p258s258z667'] } },
  { zimo: { l: 0, p: 'p9' } }, { dapai: { l: 0, p: 'm0' } }, { fulou: { l: 1, m: 'm550-' } }, { dapai: { l: 1, p: 'm9' } },
  { zimo: { l: 2, p: 'z5' } }, { dapai: { l: 2, p: 'm1' } }, { zimo: { l: 3, p: 'z7' } }, { dapai: { l: 3, p: 'm2' } }, { zimo: { l: 0, p: 's4' } }, { dapai: { l: 0, p: 'z2' } },
  { zimo: { l: 1, p: 'm5' } }, { gang: { l: 1, m: 'm550-5' } }, { gangzimo: { l: 1, p: 'p7' } }, { kaigang: { baopai: 'z1' } }, { dapai: { l: 1, p: 'p1' } },
  { zimo: { l: 2, p: 'z5' } }, { dapai: { l: 2, p: 'm4' } }, { zimo: { l: 3, p: 'z7' } }, { dapai: { l: 3, p: 'p2' } }, { zimo: { l: 0, p: 's5' } }];
const v = C.view(ev, 0, ev.length - 1), w = C.noDora(v, 0, E.rng(5));
ck('四人：碰走的赤5 换成普通5，加杠也跟着变', [C.ok(v, 0), C.ok(w, 0), w.find(m => m.gang).gang.m], [null, null, 'm555-5']);
const hide = Array(13).fill('?'), cut = (actor, pai) => ({ type: 'dahai', actor, pai, tsumogiri: false }), draw = (actor, pai = '?') => ({ type: 'tsumo', actor, pai });
const ev3 = [
  { type: 'start_kyoku', bakaze: 'E', dora_marker: 'E', kyoku: 1, honba: 0, kyotaku: 0, oya: 0, scores: [35000, 35000, 35000], tehais: [['5pr', '1p', '2p', '3p', '7p', '8p', '9p', '1s', '2s', '3s', 'S', 'W', 'W'], hide, hide] },
  draw(0, '9p'), cut(0, '5pr'), { type: 'pon', actor: 1, target: 0, pai: '5pr', consumed: ['5p', '5p'] }, cut(1, '9m'), draw(2), cut(2, '1m'), draw(0, '4s'), cut(0, '4s'),
  draw(1), { type: 'kakan', actor: 1, pai: '5p', consumed: ['5p', '5p', '5pr'] }, draw(1), { type: 'dora', dora_marker: 'F' }, cut(1, '1p'), draw(2), cut(2, '1m'), draw(0, '5s')];
const f = S.factors(ev3, 0).strip(['手里的宝牌']);
ck('三人：碰走的赤5 换成普通5，加杠也跟着变', f.ev.filter(e => ['pon', 'kakan'].includes(e.type)).map(e => e.consumed), [['5p', '5p'], ['5p', '5p', '5p']]);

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
