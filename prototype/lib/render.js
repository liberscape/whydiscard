const C = require('./core');
const { M } = C;
const N = { z1: '东', z2: '南', z3: '西', z4: '北', z5: '白', z6: '发', z7: '中' };
const nm = p => {
  const k = p.slice(0, 2);
  return k[0] == 'z' ? N[k] : (k[1] == '0' ? '赤5' : k[1]) + { m: '万', p: '饼', s: '索' }[k[0]];
};
const sh = s => s.replace(/([mpsz])(\d+)/g, (a, b, c) => (b == 'z' ? [...c].map(x => N['z' + x]).join('') : c.replace(/0/g, 'r') + b));
function render(v, l) {
  const p = C.seatPlayer(M.Player, v, l),
    m = p.model;
  const W = '东南西北';
  const o = [];
  o.push(
    `${W[m.zhuangfeng]}${m.jushu + 1}局 自风${W[l]} 余牌${m.shan.paishu} 宝牌${m.shan.baopai.map(b => nm(M.Shan.zhenbaopai(b)))} 自己${m.defen[m.player_id[l]]}点`,
  );
  const Z = p.shoupai._zimo && p.shoupai._zimo.length == 2 ? p.shoupai._zimo : null;
  let hs = p.shoupai.toString().replace(/,.*/, '');
  if (Z) hs = hs.slice(0, -2);
  o.push('手牌 ' + sh(hs) + (Z ? ' 摸' + nm(Z) : '') + (p.shoupai._fulou.length ? ' 副露 ' + p.shoupai._fulou.map(sh).join(' ') : ''));
  for (let r = 0; r < 4; r++) {
    const k = (l + r) % 4;
    o.push(
      `${['自家', '下家', '对面', '上家'][r]}(${W[k]})${r && m.shoupai[k]._fulou.length ? ' 副露' + m.shoupai[k]._fulou.map(sh).join(' ') : ''}: ` +
        m.he[k]._pai.map(x => (/\*/.test(x) ? '【立直】' : '') + sh(x.slice(0, 2)) + (/_/.test(x) ? '·' : '')).join(' '),
    );
  }
  return o.join('\n');
}
module.exports = { render, nm };
