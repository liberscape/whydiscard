"use strict";
// 把 AI 自我对局数据转成四家视角的 mjai 事件，供 compare_official.py 使用。用法: node dump_mjai.js <输出.json> [数据.jsonl]
const fs = require('fs'), path = require('path'), C = require('../lib/core'), { toMjai } = require('../lib/mjai');
const [, , out, src = path.join(__dirname, 'data', 'selfplay.jsonl')] = process.argv;
const all = [];
for (const line of fs.readFileSync(src, 'utf8').split('\n').filter(x => x))
  for (const round of JSON.parse(line).log) {
    const ev = round.filter(e => !e.hule && !e.pingju);
    for (let l = 0; l < 4; l++) all.push(toMjai(C.view(ev, l, ev.length - 1), l));
  }
fs.writeFileSync(out, JSON.stringify(all));
