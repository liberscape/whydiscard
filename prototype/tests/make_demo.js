"use strict";
// 用公开的 AI 自我对局生成示例牌谱。用法: node make_demo.js <第几场> <输出.json>
// 局结果按插件的记号写在每局末尾：H 和了（点数变化>结束时点数=和了者），W 荒牌流局（点数变化），L 途中流局。
const fs = require('fs'), path = require('path'), { enc } = require('./encode'), { Board } = require('@kobalab/majiang-core');
const [, , n, out] = process.argv;
const game = JSON.parse(fs.readFileSync(path.join(__dirname, 'data', 'selfplay.jsonl'), 'utf8').split('\n').filter(x => x)[+n]);
const T = p => p[1] + p[0];
function result(r) {
  const q = r[0].qipai, A = l => (l + q.jushu) % 4, abs = a => { const o = []; a.forEach((x, l) => o[A(l)] = x); return o; };
  const b = new Board({ title: '', player: ['', '', '', ''], qijia: 0 });
  let last = null;
  for (const e of r) {
    for (const k of ['qipai', 'zimo', 'gangzimo', 'dapai', 'fulou', 'gang', 'kaigang']) if (e[k]) { b[k == 'gangzimo' ? 'zimo' : k](e[k]); break; }
    if (e.zimo || e.gangzimo) last = (e.zimo || e.gangzimo).p; else if (e.dapai) last = e.dapai.p; else if (e.gang) last = e.gang.m[0] + e.gang.m.slice(-1);
  }
  const hule = r.filter(e => e.hule).map(e => e.hule), pingju = r.find(e => e.pingju);
  if (hule.length) {
    const delta = [0, 0, 0, 0];
    for (const h of hule) h.fenpei.forEach((x, l) => delta[l] += x);
    const d = abs(delta);                                          // b.defen 已按雀魂座位排（qijia = 0），立直棒在摸牌时扣过
    return 'H' + d.join() + '>' + b.defen.map((x, a) => x + d[a]).join() + '=' + hule.map(h => 's' + A(h.l) + (h.baojia == null ? 'z' : 'r') + T(last.slice(0, 2))).join('&');
  }
  if (pingju && pingju.pingju.name == '荒牌平局' || pingju && /流し満貫/.test(pingju.pingju.name)) return 'W' + abs(pingju.pingju.fenpei).join();
  return 'L';
}
const rounds = game.log.map(r => enc(r.filter(e => !e.hule && !e.pingju)) + ' ' + result(r));
fs.writeFileSync(out, JSON.stringify({ format: 'majsoul-compact-1', uuid: 'demo-' + n, names: ['示例甲', '示例乙', '示例丙', '示例丁'], result: [], rounds }, null, 1));
