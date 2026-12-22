// 手动改条件重跑面板（高级，默认关闭）
import { T } from './i18n.js';
import { label, TILES } from './tiles.js';
import { esc, signed, effectiveClear } from './util.js';

const pick = (name, xs, show = x => x, chosen) => `<select name="${name}">${xs.map(x => `<option value="${esc(x)}"${x === chosen ? ' selected' : ''}>${show(x)}</option>`).join('')}</select>`;
const swappable = three => three ? TILES.filter(t => !/^([2-8]m|5mr)$/.test(t)) : TILES;   // 三人麻将没有 2～8 万
const flatName = three => three ? T('三家点数拉平') : T('四家点数拉平');

/** 可换的牌河位置。不列自己的：打掉的牌要先从手里来，换了多半凑不出合法的牌谱（实测 4617 次里 82% 不行）。也不列被鸣走的 */
export function riverSlots(table) {
  return table.seats.slice(1).flatMap(s => s.river.flatMap((x, n) => x.called ? [] : [`${s.rel}|${n}|${x.t}`]));
}

/** 鸣过牌的别家。只有暗杠的不算 */
const callers = table => table.seats.filter((s, i) => i && s.melds.some(m => !m.some(x => x.back))).map(s => s.rel);

/** 当前局面可用的手动改动列表（第 1 巡全部牌河为空时隐藏“换牌河里一张牌”，避免生成 NaN） */
export function availableOps(d, three) {
  const hasRiichi = d.table.seats.some((s, i) => i && s.riichi);
  const hasRiver = riverSlots(d.table).length > 0, can = { unriichi: hasRiichi, river: hasRiver, kita: three, closed: callers(d.table).length > 0, earlier: d.turn > 1 };
  return Object.keys(OPS).filter(k => can[k] !== false);
}

// 每种改动：[名称, 参数控件, 从控件取参数, 写成一句话]
export const OPS = {
  unriichi: [
    () => T('去掉某家立直'),
    d => pick('who', d.table.seats.filter((s, i) => i && s.riichi).map(s => s.rel), x => T(x)),
    v => ({ who: v('who') }),
    e => T('去掉{who}立直', { who: T(e.who) }),
  ],
  flat_scores: [three => flatName(three), () => '', () => ({}), (e, three) => flatName(three)],
  round_start: [() => T('挪到本场风第 1 局'), () => '', () => ({}), () => T('挪到本场风第 1 局')],
  scores: [
    () => T('改各家点数'),
    d => d.table.startScores.map((s, i) => `<label>${T(d.table.seats[i].rel)} <input type="number" step="100" name="s${i}" value="${s}"></label>`).join(''),
    (v, d) => ({ values: d.table.seats.map((_, i) => +v('s' + i)) }),
    e => T('开局点数改成 {values}', { values: e.values.join(' / ') }),
  ],
  hand: [
    () => T('换手里一张牌'),
    (d, three) => `${pick('from', [...new Set([...d.table.hand, d.table.drawn].filter(Boolean))], label)} ${T('换成')} ${pick('to', swappable(three), label)}`,
    v => ({ from: v('from'), to: v('to') }),
    e => T('手里的 {a} 换成 {b}', { a: label(e.from), b: label(e.to) }),
  ],
  river: [
    () => T('换牌河里一张牌'),
    (d, three) => `${pick('at', riverSlots(d.table), x => { const [r, n, t] = x.split('|'); return T('{who}第 {n} 张 {tile}', { who: T(r), n: +n + 1, tile: label(t) }); })} ${T('换成')} ${pick('to', swappable(three), label)}`,
    v => { const [who, idx] = v('at').split('|'); return { who, index: +idx, to: v('to') }; },
    e => T('{who}牌河第 {n} 张换成 {tile}', { who: T(e.who), n: e.index + 1, tile: label(e.to) }),
  ],
  dora: [
    () => T('换宝牌指示牌'),
    (d, three) => `${T('指示牌改成')} ${pick('indicator', swappable(three), label)}`,
    v => ({ indicator: v('indicator') }),
    e => T('宝牌指示牌换成 {tile}', { tile: label(e.indicator) }),
  ],
  closed: [
    () => T('去掉某家的副露'),
    d => pick('who', callers(d.table), x => T(x)),
    v => ({ who: v('who') }),
    e => T('去掉{who}的副露', { who: T(e.who) }),
  ],
  earlier: [
    () => T('当作更早的巡目'),
    d => pick('turns', Array.from({ length: Math.min(9, d.turn - 1) }, (_, i) => i + 1), n => T('早 {n} 巡', { n }), Math.min(3, d.turn - 1)),
    v => ({ turns: +v('turns') }),
    e => T('当作早 {n} 巡', { n: e.turns }),
  ],
  kita: [
    () => T('改拔北的次数'),
    d => `${pick('who', d.table.seats.map(s => s.rel), x => T(x))} ${pick('count', [0, 1, 2, 3, 4])}`,
    v => ({ who: v('who'), count: +v('count') }),
    e => T('{who}拔北改成 {n} 次', { who: T(e.who), n: e.count }),
  ],
};

export function renderManualCard(box, d, ctx) {
  const edits = [], acts = ctx.choices(d).map(c => c.act);
  if (d.after_reach || acts.length < 2) {
    box.innerHTML = `<h3>${T('改条件重跑')}</h3><p class="note">${T('这一手不支持。')}</p>`;
    return;
  }
  const ops = availableOps(d, ctx.three);
  const cmp = ctx.cmp;
  box.innerHTML = `<h3>${T('改条件重跑')}</h3><p class="lead">${T('改动一部分条件，看 AI 的倾向怎么变。')}</p><form class="edit-form">
    <div class="edit-row">${T('比较 {a} 和 {b}', { a: pick('a', acts, x => ctx.sayIn(d, x), cmp?.b || d.actual), b: pick('b', acts, x => ctx.sayIn(d, x), cmp?.a || (d.actual !== d.best ? d.best : acts.find(x => x !== d.actual))) })}</div>
    <div class="edit-row">${pick('op', ops, k => OPS[k][0](ctx.three))}<span class="edit-row" id="args"></span><button type="button" class="ghost" id="add">${T('加入改动')}</button></div>
    <div id="edits"></div><div><button class="primary" id="go" disabled>${T('重跑')}</button></div></form><div id="result" aria-live="polite"></div>`;
  const go = box.querySelector('#go'), out = box.querySelector('#result'), argsEl = box.querySelector('#args'), editsEl = box.querySelector('#edits');
  const form = box.querySelector('form'), val = n => form.elements[n].value, text = e => OPS[e.op][3](e, ctx.three);
  const syncGo = () => { go.disabled = !edits.length || val('a') === val('b'); };
  const showArgs = () => { argsEl.innerHTML = OPS[val('op')][1](d, ctx.three); };
  const showEdits = () => {
    editsEl.innerHTML = edits.map((e, i) => `<div class="edit-row">· ${text(e)} <button type="button" class="link quiet" data-del="${i}">${T('删掉')}</button></div>`).join('');
    editsEl.querySelectorAll('[data-del]').forEach(b => b.onclick = () => { edits.splice(+b.dataset.del, 1); showEdits(); });
    syncGo();
  };
  const report = html => out.insertAdjacentHTML('afterbegin', `<div class="result">${html}</div>`);
  form.elements.op.onchange = showArgs;
  form.elements.a.onchange = form.elements.b.onchange = syncGo;
  showArgs();
  box.querySelector('#add').onclick = () => { edits.push({ op: val('op'), ...OPS[val('op')][2](val, d) }); showEdits(); };
  form.onsubmit = async ev => {
    ev.preventDefault();
    go.disabled = true;
    const a = val('a'), b = val('b'), name = edits.map(text).join(T('，'));
    const lean = (v, thr) => Math.abs(v) < thr ? T('两边接近') : T('偏向{side}', { side: ctx.sayIn(d, v > 0 ? a : b) });
    try {
      const r = await ctx.api(`analyses/${ctx.analysisId}/whatif`, { round: d.round, event: d.event, a: [a], b: [b], cases: [{ name, edits }] }), c = r.cases[0], thr = effectiveClear(.5, c.noise, ctx.noiseClear);     // 和要素表用同一条门槛
      report(`${esc(name)}${T('：')}${c.error ? esc(c.error) : `${signed(r.base)} → <b>${signed(c.total)}</b>${T('，')}${lean(c.total, thr)}${T('。')}${Math.abs(c.change) < thr ? T('变化不明显。') : ''}`}`);
    } catch (e) { report(esc(e.message)); }
    syncGo();
  };
}
