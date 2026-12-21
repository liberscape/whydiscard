// 三人麻将牌谱层的回归测试：node prototype/tests/sanma.js
// 用 app/demo/sanma.json（AI 自我对局 10 局）：三家视角都不矛盾、点数连续、每次和牌都算得出和牌谱一致的点数、改动合法
const fs = require('fs'), path = require('path'), S = require('../lib/sanma');
const file = path.join(__dirname, '../../app/demo/sanma.json');
let bad = 0;
const ck = (name, got, want) => { const ok = JSON.stringify(got) === JSON.stringify(want); bad += !ok; console.log(ok ? '通过' : '失败', name, ok ? '' : `${JSON.stringify(got)} 应为 ${JSON.stringify(want)}`); };
const why = f => { try { f(); return '没有报错'; } catch (e) { return e.message; } };

const R = S.load(file).rounds;
let prev, steps = 0, wins = 0, scored = 0, kita = 0, broken = [];
for (const r of R) for (let me = 0; me < 3; me++) {
  let p, q;
  try { p = S.prep(r, me); q = S.replay(r, me); } catch (e) { broken.push(`${r.name} ${me}：${e.message}`); continue; }
  if (q.steps.length !== p.map.length) broken.push(`${r.name} ${me}：步数不一致`);
  steps += q.steps.length;
  if (me) continue;
  if (prev && JSON.stringify(prev) !== JSON.stringify(q.start)) broken.push(`${r.name}：点数不连续`);
  prev = q.end.scores;
  kita += q.steps.filter(s => s.what.type === 'kita').length;
  for (const w of q.end.win || []) { wins++; scored += !!w.score; }
}
ck('局数', R.length, 10);
ck('没有矛盾', broken, []);
ck('有拔北', kita > 20, true);
ck('每次和牌都算得出点数', [wins > 0, wins - scored], [true, 0]);
// 里宝牌：牌谱记下了指示牌就直接算；没记下的从点数反推，要有 upto，界面才会注明。把南3局1本场改成里宝牌中了 2 张（8 索一对）的满贯
const ura = marks => {
  const [from, to] = ['H4400,0,-3400>33400,37000,34600', 'H9200,0,-8200>38200,37000,29800'], j = JSON.parse(fs.readFileSync(file, 'utf8')).rounds[8];
  if (!j.includes(from)) return '示例牌谱变了';
  const s = S.replay({ ...S.parseRound(j.replace(from, to)), ura: marks }, 0).end.win[0].score, y = s && s.yaku.find(x => x.name === '里宝牌');
  return y && [s.han, s.limit, s.points, y.han, y.upto ?? '没有'].join();
};
ck('记下了里宝牌：直接算', ura(['7s']), '5,满贯,8000,2,没有');
ck('没记下里宝牌：反推，要注明', ura([]), '5,满贯,8000,2,2');
ck('最后的点数合计', prev.reduce((a, b) => a + b) <= 105000 && prev.reduce((a, b) => a + b) % 1000, 0);

// 四人麻将的牌谱不能当三人的读，反过来也一样
ck('四人牌谱被拒', why(() => S.load(path.join(__dirname, '../../app/demo/demo.json'))) !== '没有报错', true);
const four = JSON.parse(fs.readFileSync(file, 'utf8'));
ck('格式名', four.format, S.FORMAT);
console.log(bad ? `\n${bad} 项失败` : '\n全部通过', `（${steps} 步，${wins} 次和牌，拔北 ${kita} 次）`);
process.exit(bad ? 1 : 0);
