// 役种番符：用法 node tests/score.js。真实牌谱里每次和牌，算出来的点数都要和记录的一致；少见的情况用合成的牌局测
const fs = require('fs'), path = require('path');
const { load, parseRound } = require('../lib/majsoul'), { replay } = require('../lib/replay');
let bad = 0, n = 0;
const fail = (...x) => { bad++; console.log('不对：', ...x); };
for (const f of ['../../app/demo/demo.json', '../../private/sample/sample1.json', '../../private/sample/sample2_kan.json'].map(x => path.join(__dirname, x)).filter(fs.existsSync))
  for (const r of load(f).rounds) for (const w of replay(r, 0).end.win || []) { n++; if (!w.score) fail(path.basename(f), r.name, '对不上'); }
console.log('真实和牌', n, '次');

// 合成：东 1 局，0 号是亲家。S = 四家配牌（亲家 14 张），acts = 后面的经过；点数写进 H 里，对不上就算不出来
const END = '>0,0,0,0=';
const game = (S, acts, head = 'N0|0|0|0|25000,25000,25000,25000', ura = []) => ({ ...parseRound([[head, '1z', ...S].join('|'), ...acts].join(' ')), ura });
const say = (round, i = 0) => {
  const s = replay(round, 0).end.win[i].score, to = (a, b) => a + (b > a ? '~' + b : '');
  return s && [s.han ? to(s.han, s.upto) + '番' + s.fu + '符' : '', (s.limit || '') + (s.times > 1 ? s.times : ''), s.points, ...s.yaku.map(y => y.name.replace('#役', '') + (y.han || y.upto ? to(y.han, y.upto) : ''))].filter(Boolean).join(' ');
};
const check = (name, got, want) => { if (got !== want) fail(name, '\n   得到', got, '\n   应为', want); };
const junk = '2m5m8m3p6p9p1s4s7s1z2z3z4z', ready = '2m3m4m5m6m7m3p4p5p6s7s8p8p';                   // ready 听 5s、8s，平和断幺
const pass = (seat, t) => [`T${seat}${t}`, `D${seat}${t}_`];

check('天和', say(game(['1m2m3m4m5m6m7m8m9m1p1p1p9s9s', junk, junk, junk], ['H48000,-16000,-16000,-16000' + END + 's0z9s'])), '役满 48000 天和');
check('地和', say(game([junk + '5z', '1m2m3m4m5m6m7m8m9m1p1p1p9s', junk, junk], ['D05z', 'T19s', 'H-16000,32000,-8000,-8000' + END + 's1z9s'])), '役满 32000 地和');

const double = [...['D09m*'], ...pass(1, '5z'), ...pass(2, '5z'), ...pass(3, '5z'), 'T08s'];
check('双立直、一发', say(game([ready + '9m', junk, junk, junk], [...double, 'H19000,-6000,-6000,-6000' + END + 's0z8s'])), '6~7番20符 跳满 18000 双立直2 一发1 门前清自摸和1 平和1 断幺九1 里宝牌0~1');
check('记了里宝牌就直接算', say(game([ready + '9m', junk, junk, junk], [...double, 'H25000,-8000,-8000,-8000' + END + 's0z8s'], undefined, ['p7'])), '8番20符 倍满 24000 双立直2 一发1 门前清自摸和1 平和1 断幺九1 里宝牌2');
check('点数对不上就不给', say(game([ready + '9m', junk, junk, junk], [...double, 'H3000,-1000,-1000,-1000' + END + 's0z8s'])), null);

check('有人鸣过牌：不是双立直，也没有一发', say(game([junk + '5z', ready, junk.replace('1z2z', '5z5z'), junk.replace('1z2z', '4z4z')],
  ['D05z', 'C2:1:5z5z5z:220', 'D23z', ...pass(3, '7z'), ...pass(0, '7z'), 'T19s', 'D19s_*', 'T26z', 'D24z', 'C3:1:4z4z4z:332', 'D33z', ...pass(0, '7z'), 'T18s', 'H-2600,6200,-1300,-1300' + END + 's1z8s'])),
  '4番20符 5200 立直1 门前清自摸和1 平和1 断幺九1');

check('抢杠时一发仍然有效', say(game(['5m5m1p9p1s9s1z2z3z4z5z6z7z5p', '3m4m6m7m8m2p3p4p6s7s8s8p8p', junk, junk],
  ['D01z', ...pass(1, '7z'), ...pass(2, '7z'), 'T36z', 'D35m', 'C0:1:5m5m5m:003', 'D01p', 'T16z', 'D16z_*', ...pass(2, '7z'), ...pass(3, '7z'), 'T05m', 'G0:2:5m', 'H-8000,9000,0,0' + END + 's1r5m'])),
  '5番30符 满贯 8000 立直1 一发1 抢杠1 平和1 断幺九1');

check('岭上开花', say(game(['1m1m1m2m3m4m5p6p7p3s4s9p9p1z', junk, junk, junk], ['D01z', ...pass(1, '5z'), ...pass(2, '5z'), ...pass(3, '5z'), 'T01m', 'G0:3:1md1z2z', 'T05s', 'H6000,-2000,-2000,-2000' + END + 's0z5s'])),
  '2番60符 6000 岭上开花1 门前清自摸和1');

const long = Array.from({ length: 68 }, (_, i) => pass((i + 1) % 4, '5z')).flat();                // 亲家第一张之后还能摸 69 张，最后一张归下家
check('海底摸月', say(game([junk + '5z', ready, junk, junk], ['D05z', ...long, 'T18s', 'H-2600,5200,-1300,-1300' + END + 's1z8s'])), '4番20符 5200 海底摸月1 门前清自摸和1 平和1 断幺九1');
check('河底捞鱼', say(game([junk + '5z', junk, ready, junk], ['D05z', ...long, ...pass(1, '8s'), 'H0,-3900,3900,0' + END + 's2r8s'])), '3番30符 3900 河底捞鱼1 平和1 断幺九1');

const both = game([junk + '8s', ready, ready, junk], ['D08s', 'H-4300,3300,2000,0' + END + 's1r8s&s2r8s'], 'N0|0|1|1|25000,25000,25000,24000');
for (const i of [0, 1]) check('一炮双响：本场和立直棒归最近的下家', say(both, i), '2番30符 2000 平和1 断幺九1');
check('四暗刻单骑是双倍役满', say(game([junk + '7z', '2m2m2m5p5p5p8p8p8p3s3s3s7z', junk, junk], ['D07z', 'H-64000,64000,0,0' + END + 's1r7z'])), '役满2 64000 四暗刻单骑');
console.log(bad ? `有 ${bad} 处不对` : '役种番符全部通过');
process.exit(bad ? 1 : 0);
