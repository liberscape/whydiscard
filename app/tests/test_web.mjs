// 前端无浏览器自动化冒烟与回归测试：node app/tests/test_web.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../web');
let bad = 0;
const test = (name, fn) => {
  try {
    fn();
    console.log('通过', name);
  } catch (e) {
    bad++;
    console.error('失败', name, e.message);
  }
};

// 1. 全部前端脚本通过 Node 语法检查（含原生 ES Module）
test('全部前端 JS 语法合法', () => {
  for (const name of fs.readdirSync(WEB).filter(f => f.endsWith('.js'))) {
    execFileSync(process.execPath, ['--check', path.join(WEB, name)], { stdio: 'pipe' });
  }
});

// 2. 最小 DOM/存储垫片，直接导入前端 ESM 模块做行为回归测试
const catalog = JSON.parse(fs.readFileSync(path.join(WEB, 'i18n.json'), 'utf8'));
globalThis.window = globalThis;
globalThis.document = {
  documentElement: { lang: 'zh-CN' },
  createElement: () => ({ style: {}, set innerHTML(_) {} }),
  body: { prepend() {} },
};
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
Object.defineProperty(globalThis, 'navigator', { value: { language: 'zh-CN', languages: ['zh-CN'] }, configurable: true });
globalThis.fetch = async () => ({ ok: true, json: async () => catalog });

// 给 i18n/store 的顶层同步 XMLHttpRequest 提供本地文件垫片
globalThis.XMLHttpRequest = class {
  open(method, url) { this.url = url; }
  send() {
    this.status = 200;
    this.responseText = this.url.includes('i18n.json') ? JSON.stringify(catalog) : JSON.stringify({ settings: {}, layout: {}, lang: 'zh' });
  }
};

const util = await import(new URL('../web/util.js', import.meta.url));
const factors = await import(new URL('../web/factors.js', import.meta.url));
const manual = await import(new URL('../web/manual.js', import.meta.url));

test('notice() 保留带 & 的 URL 且安全转义 XSS', () => {
  const html = util.notice('见 https://example.com/a?x=1&y=2 与 <script>alert(1)</script>');
  assert.ok(html.includes('href="https://example.com/a?x=1&#38;y=2"'), html);
  assert.ok(!html.includes('<script>'), html);
});

test('applyThreshold() 按 noiseClear 开关动态提高门槛并重算 solo', () => {
  const raw = {
    clear: 0.5, noise: 0.4, total: 1.0, base: 0.2,
    items: [
      { name: '点数状况', value: 0.6, single: 0.9, clear: true },
      { name: '手里的宝牌', value: 0.9, single: 0.9, clear: true },
    ],
  };
  const off = util.applyThreshold(raw, false);
  assert.equal(off.clear, 0.5);
  assert.equal(off.items[0].clear, true);

  const on = util.applyThreshold(raw, true);
  assert.equal(on.clear, 0.8);
  assert.equal(on.items[0].clear, false);
  assert.equal(on.items[0].solo, true);
  assert.equal(on.items[1].clear, true);
});

test('factorOne() 合计误差线不超出 0%~100% 画布范围', () => {
  const d = { actual: '7m', best: '4s', candidates: [{ act: '7m', q: 1 }, { act: '4s', q: 0 }] };
  const f = {
    a: ['7m'], b: ['4s'], attack_defense: false, clear: 0.5, base: 1.0, total: 2.0, noise: 1.2,
    items: [{ name: '点数状况', value: 1.0, single: 1.0, clear: true }],
    combos: [], skipped: ['手里的宝牌'],
  };
  const html = factors.factorOne(d, f, { set: util.DEFAULTS, ais: [{ short: 'Mortal' }], multi: false, three: false, dot: () => '', sayIn: (_, x) => x });
  const m = html.match(/class="err" style="left:([-\d.]+)%;width:([-\d.]+)%"/);
  assert.ok(m, '未找到误差线');
  const left = parseFloat(m[1]), right = left + parseFloat(m[2]);
  assert.ok(left >= 0 && right <= 100, `误差线越界: [${left}%, ${right}%]`);
  assert.ok(html.includes('手里的宝牌'), '应显示跳过要素提示');
});

test('manual.js 第 1 巡牌河为空时隐藏 river；不列自家的和被鸣走的牌', () => {
  const empty = { turn: 1, table: { seats: [{ rel: '自家', river: [], riichi: false, melds: [] }, { rel: '下家', river: [], riichi: false, melds: [] }] } };
  assert.ok(!manual.availableOps(empty, false).includes('river'));

  const withRivers = {
    turn: 2,
    table: {
      seats: [
        { rel: '自家', river: [{ t: '1m', called: false }, { t: '2m', called: true }], riichi: false, melds: [[{ t: 'E' }]] },
        { rel: '下家', river: [{ t: '3p', called: false }, { t: '4p', called: true }], riichi: true, melds: [[{ t: 'P', back: true }, { t: 'P' }, { t: 'P' }, { t: 'P', back: true }]] },
      ],
    },
  };
  assert.ok(manual.availableOps(withRivers, false).includes('river'));
  assert.deepEqual(manual.riverSlots(withRivers.table), ['下家|0|3p']);
  // 自己的副露、别家的暗杠都不能去掉；第 1 巡没有更早的巡目
  assert.deepEqual([empty, withRivers].map(d => ['closed', 'earlier'].map(k => manual.availableOps(d, false).includes(k))), [[false, false], [false, true]]);
  withRivers.table.seats[1].melds.push([{ t: 'C' }, { t: 'C', rot: true }, { t: 'C' }]);
  assert.ok(manual.availableOps(withRivers, false).includes('closed'));
  assert.ok(manual.OPS.closed[1](withRivers).includes('下家') && !manual.OPS.closed[1](withRivers).includes('自家'));
});

test('“巡目”写明是哪两巡；没拆开时，“局面本身”的说明里仍有巡目', () => {
  const f = { items: [{ name: '巡目' }, { name: '下家副露' }], turn: [12, 6] };
  assert.ok(factors.turnNote(f).includes('第 12 巡和第 6 巡'));
  assert.equal(factors.turnNote({ items: [{ name: '点数状况' }] }), '');
  assert.ok(factors.whatOf('巡目', false, [12, 6]).includes('第 6 巡') && factors.whatOf('下家副露', false).startsWith('下家'));
  assert.ok(!factors.baseTip(f).includes('巡目') && factors.baseTip({ items: [] }).includes('巡目'));
});

test('个别 AI 少拆一项时显示成 —，不会出现 NaN；西场的“接近终局”说明是和南 1 局比', () => {
  const d = { name: '西1局', actual: '7m', best: '4s', candidates: [{ act: '7m', q: 1 }, { act: '4s', q: 0 }] };
  const one = (name, items) => ({ name, state: 'ready', best: '7m', prefers: 'a', base: 1, total: 2, noise: 0.1, items, single: items });
  const f = {
    a: ['7m'], b: ['4s'], attack_defense: false, clear: 0.5, base: 1, total: 2, noise: 0.1,
    items: [{ name: '接近终局', value: 1, single: 1, clear: true }, { name: '点数状况', value: 0.8, single: 0.8, clear: true }],
    combos: [], by: [one('甲', { 接近终局: 1, 点数状况: 0.8 }), one('乙', { 点数状况: 1 })],
  };
  const ctx = { set: { ...util.DEFAULTS, share: false }, ais: [{ short: '甲' }, { short: '乙' }], multi: true, three: false, dot: () => '', sayIn: (_, x) => x };
  for (const share of [true, false]) {
    const html = factors.factorMulti(d, f, { ...ctx, set: { ...ctx.set, share } });
    assert.ok(!/NaN|undefined/.test(html), html);
    assert.ok(html.includes('>—<'), '缺的那一项应显示 —');
    assert.ok(html.includes('如果现在是南 1 局') && !html.includes('本场风的第 1 局'), '西场的说明');
  }
  assert.ok(factors.whatOf('接近终局', false).includes('本场风的第 1 局') && factors.whatOf('副露家是亲家', false).includes('不是亲家'));
});

// 读拖进来的文件：天凤的 .mjlog 是压缩过的，雀魂的是普通文本
const text = '<mjloggm ver="2.3">牌谱</mjloggm>', packed = gzipSync(text);
const refused = f => util.readLog(f, 1000).then(() => false, () => true);
const read = [await util.readLog(new Blob([text])), await util.readLog(new Blob([packed])), await util.readLog(new Blob([])),
  await refused(new Blob([packed.subarray(0, 12)])), await refused(new Blob([gzipSync('x'.repeat(5000))])), await refused(new Blob([gzipSync('x'.repeat(900))]))];
test('util.readLog 普通文本和压缩的牌谱都能读，坏的、解开太大的不读', () => assert.deepEqual(read, [text, text, '', true, true, false]));

console.log(bad ? `\n${bad} 项失败` : '\n前端冒烟测试全部通过');
process.exit(bad ? 1 : 0);
