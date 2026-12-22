// 要素表渲染模块（单 AI / 多 AI 并排、立直前提、现物试算、跳过要素说明）
import { T } from './i18n.js';
import { label } from './tiles.js';
import { esc, signed, fmtNum, effectiveClear } from './util.js';

const WHAT = {
  点数状况: three => three ? T('三家点数如果相同') : T('四家点数如果相同'),
  接近终局: (three, extra) => extra === 'E' ? T('如果现在是东 1 局') : extra ? T('如果现在是南 1 局') : T('如果还在本场风的第 1 局'),
  自己是亲家: () => T('亲家如果是别人'),
  立直家是亲家: () => T('立直的那家如果不是亲家'),
  副露家是亲家: () => T('副露三组以上的那家如果不是亲家'),
  手里的宝牌: () => T('手里如果没有宝牌和赤 5'),
  自己拔的北: () => T('你如果没有拔北'),
  立直家拔的北: () => T('立直的那家如果没有拔北'),
};

/** turn：[现在第几巡, 当作第几巡]，有“巡目”这一项时才有。extra：西入以后，每一局都可能是最后一局，所以是和南 1 局比（'S'）；东风战南入以后同理，和东 1 局比（'E'） */
export const whatOf = (name, three, turn, extra) => WHAT[name] ? WHAT[name](three, extra)
  : name === '巡目' && turn ? T('如果现在不是第 {a} 巡，而是第 {b} 巡（手牌、进张和每张牌的安全程度都不变）', { a: turn[0], b: turn[1] })
  : /立直$/.test(name) ? T('{who}如果没有立直', { who: T(name.slice(0, 2)) })
  : /副露$/.test(name) ? T('{who}如果没有鸣过牌（打出的牌不变）', { who: T(name.slice(0, 2)) }) : T('去掉这一项');
const extraOf = d => d.short ? /^[南西北]/.test(d.name || '') && 'E' : /^[西北]/.test(d.name || '') && 'S';
export const noiseTipOf = (n, three) => three
  ? T('原局面下两边的评分差。同一局面换成等价的牌重跑（比如 1 万和 9 万对调），数值约有 ±{n} 的波动（黑线）。', { n: n.toFixed(2) })
  : T('原局面下两边的评分差。同一局面换花色重跑，数值约有 ±{n} 的波动（黑线）。', { n: n.toFixed(2) });
export const rowName = f => f?.riichi ? T('含立直的局面') : T('局面本身');
export const baseTip = f => f.riichi
  ? f.turn ? T('立直留着，把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河、立直等没有单独拆开的部分。') : T('立直留着，把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河、巡目、立直等没有单独拆开的部分。')
  : f.turn ? T('把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河等没有单独拆开的部分。') : T('把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河、巡目等没有单独拆开的部分。');
/** “巡目”是和第几巡比，要直接写出来：各手退的巡数不一样 */
export const turnNote = f => f.turn && f.items.some(x => x.name === '巡目') ? `<p class="note">${T('“巡目”比的是第 {a} 巡和第 {b} 巡。', { a: f.turn[0], b: f.turn[1] })}</p>` : '';
export const NOTHING = () => T('这一手没有能单独剥离的要素（没有人立直、点数差别不大、手里没有宝牌……），只看得到两边合起来差多少。');

const riichiOf = f => f.riichi.length === 1 ? esc(T(f.riichi[0].name)) : T('{who}的立直', { who: f.riichi.map(x => T(x.name.slice(0, 2))).join(T('和#并列')) });

export function sideSay(d, s, sayIn) {
  return s.length === 1 ? sayIn(d, s[0]) : T('打 {tile}', { tile: s.map(label).join(T('、')) });
}

export function sideNames(d, f, sayIn) {
  const a = sideSay(d, f.a, sayIn), b = sideSay(d, f.b, sayIn);
  if (!f.attack_defense) return [a, b];
  const hot = x => T('{side}（进攻）', { side: x }), cool = x => T('{side}（防守）', { side: x });
  return f.attack === 'b' ? [cool(a), hot(b)] : [hot(a), cool(b)];
}

export function coldNote(d, f, ctx) {
  if (!ctx.set.cold || !f.cold?.length) return '';
  const one = x => T('{ai} 几乎不考虑{side}（倾向不到 1%）', { ai: x.ais.map(k => esc(ctx.ais[k].short)).join(T('、')), side: sideSay(d, f[x.side], ctx.sayIn) });
  return `<p class="cold">${f.cold.map(one).join(T('；'))}${T('。')}${T('这类冷门选择的数值波动更大，也更容易有偏差，只能当参考。')}</p>`;
}

export function soloNote(f, set) {
  const list = set.solo ? f.items.filter(x => x.solo) : [];
  return list.length ? `<p class="cold">${list.map(x => T('{name}平均下来不明显，但其余不变、只去掉它，合计会从 {a} 变成 {b}', { name: `<b>${esc(T(x.name))}</b>`, a: signed(f.total), b: signed(f.total - x.single) })).join(T('；'))}${T('。')}${T('它起多大作用，要看别的要素在不在。')}</p>` : '';
}

export function skippedNote(f) {
  if (!f.skipped?.length) return '';
  return `<p class="note">${T('{names} 在这一手无法单独剥离，已留在“{row}”里。', { names: f.skipped.map(x => esc(T(x))).join(T('、')), row: rowName(f) })}</p>`;
}

export function premiseLead(d, f, sayIn) {
  const [A, B] = sideNames(d, f, sayIn), cls = v => Math.abs(v) < f.clear ? 0 : Math.sign(v), side = v => v > 0 ? A : B;
  const toward = v => !f.attack_defense ? sideSay(d, v > 0 ? f.a : f.b, sayIn) : (v > 0) === (f.attack === 'a') ? T('进攻') : T('防守');
  const who = riichiOf(f), top = f.items.filter(x => x.clear), was = cls(f.base), now = cls(f.total);
  const named = i => ({ x: esc(T(top[i].name)), to: toward(top[i].value) });
  const own = !was ? T('面对{who}，这一手本身两边很接近。', { who }) : !top.length && was === now ? T('面对{who}，这一手本身就偏向<b>{side}</b>。', { who, side: side(was) }) : T('面对{who}，这一手本身偏向<b>{side}</b>。', { who, side: side(was) });
  if (!f.items.length) return own + T('没有别的能单独剥离的要素。');
  const rest = !top.length ? T('其他要素的影响都不明显。')
    : T('其他要素里影响最大的是<b>{x}</b>（支持{to}）', named(0)) + (top.length > 1 ? T('，其次是{x}（支持{to}）。', named(1)) : f.items.length > 1 ? T('，其余的都不明显。') : T('。'));
  const sum = !top.length && was === now ? '' : !now ? T('合起来两边很接近。') : was === now ? T('合起来仍然偏向<b>{side}</b>。', { side: side(now) }) : was ? T('合起来变成偏向<b>{side}</b>。', { side: side(now) }) : T('合起来偏向<b>{side}</b>。', { side: side(now) });
  return own + rest + sum;
}

export function premiseNote(f, ais) {
  if (!f.riichi) return '';
  const [x, y] = [...f.riichi].sort((p, q) => Math.abs(q.single) - Math.abs(p.single)), who = riichiOf(f);
  const each = f.by && f.by.map((r, k) => r.without == null ? '' : `${esc(ais[k].short)} ${signed(r.without)}`).filter(Boolean).join(T('、'));
  return `<p class="note">${T('如果没有{who}，合计是 {v}。', { who, v: each || signed(f.without) })}${y && Math.abs(x.single) >= Math.max(f.clear, 2 * Math.abs(y.single)) ? T('影响主要来自{who}：只去掉它的立直，合计是 {v}。', { who: T(x.name.slice(0, 2)), v: signed(f.total - x.single) }) : ''}</p>`;
}

export function safeNote(d, f, ctx) {
  const x = f.safe;
  if (!ctx.set.safe || !x || x === 'pending') return '';
  const way = f.attack === 'a' ? 1 : -1, was = f.total * way, now = x.total * way, tile = esc(label(x.tile)), who = x.who.map(w => T(w)).join(T('和#并列'));
  const said = Math.abs(now - was) < f.clear ? T('几乎不变，危险不是这一手的重点。')
    : now < was ? T('它安全了反而更不想打，说明危险不是原因。')
    : was >= f.clear ? T('危险让 AI 没那么想打它，但没有改变结论。')
    : now >= f.clear ? was <= -f.clear ? T('那样就反过来偏向打它：不打它，关键是危险。') : T('那样就明显偏向打它：两边接近，是因为它危险。')
    : was <= -f.clear && now > -f.clear ? T('那样两边就差不多了：不打它，主要是因为危险。')
    : T('还是不偏向打它：不只是危险的问题。');
  return `<p class="facts">${ctx.multi ? `${ctx.dot(0)}${esc(ctx.ais[0].short)}${T('：')}` : ''}${T('{tile}如果是{who}的现物，合计会从 {a} 变成 {b}。', { tile, who, a: signed(f.total), b: `<b>${signed(x.total)}</b>` })}${said}</p>`;
}

export function factorOne(d, f, ctx) {
  // scale 包含 Math.abs(f.total) + f.noise，确保合计误差线永远不会冲出画布压到数字或标签上
  const scale = 1.04 * Math.max(f.clear * 2, Math.abs(f.base), Math.abs(f.total) + (f.noise || 0), ...f.items.map(x => Math.abs(x.value)));
  const w = v => Math.abs(v) / scale * 50;
  const [A, B] = sideNames(d, f, ctx.sayIn);
  const thr = fmtNum(f.clear);
  const row = (name, v, tip, cls = '', noise = 0) => `<div class="bar-row ${cls}" tabindex="0" data-tip="${esc(tip)}"><span class="name">${esc(name)}</span>
    <span class="plot" style="--band-w:${w(f.clear)}%"><i class="bar ${v < 0 ? 'neg' : ''}" style="width:${w(v)}%"></i>${noise ? `<i class="err" style="left:${50 + (v - noise) / scale * 50}%;width:${w(noise * 2)}%"></i>` : ''}</span><span class="val">${signed(v)}</span></div>`;
  const tipOf = x => T('{what}，其余不变：合计从 {a} 变成 {b}。图上的 {v} 是把各种组合都试过后的平均影响。', { what: whatOf(x.name, ctx.three, f.turn, extraOf(d)), a: signed(f.total), b: signed(f.total - x.single), v: signed(x.value) }) + (x.clear ? '' : T('小于 {n}，影响不明显。', { n: thr }));
  const top = f.items.filter(x => x.clear).map(x => esc(T(x.name)));
  const lead = Math.abs(f.total) < f.clear ? T('两边很接近。') : T('合起来偏向<b>{side}</b>。', { side: f.total > 0 ? A : B });
  const why = top.length > 1 ? T('影响最大的是<b>{x}</b>，其次是{y}。', { x: top[0], y: top[1] }) : top.length && f.items.length > 1 ? T('影响最大的是<b>{x}</b>，其余的影响都不明显。', { x: top[0] }) : top.length ? T('影响最大的是<b>{x}</b>。', { x: top[0] }) : f.items.length ? T('拆出来的要素影响都不明显。') : NOTHING();
  return `<p class="lead">${f.riichi ? premiseLead(d, f, ctx.sayIn) : lead + why}</p>${safeNote(d, f, ctx)}
    <div class="bars"><div class="axis"><span></span><span class="ends"><span><i></i>${T('支持{side}', { side: B })}</span><span>${T('支持{side}', { side: A })}<i class="pos"></i></span></span><span></span></div>
    ${row(rowName(f), f.base, baseTip(f))}
    ${f.items.map(x => row(T(x.name), x.value, tipOf(x), x.clear ? '' : 'faint')).join('')}
    ${row(T('合计'), f.total, noiseTipOf(f.noise, ctx.three), 'sum', f.noise)}</div>
    ${premiseNote(f, ctx.ais)}<p class="note">${T('灰带以内（±{n}）影响不明显。各项会互相影响，所以不写成百分比。', { n: thr })}</p>${turnNote(f)}${skippedNote(f)}
    ${ctx.set.combos ? `<details open><summary>${T('全部 {n} 种组合的重跑结果', { n: f.combos.length })}</summary><div class="combos"><table>${f.combos.map(c => `<tr><td>${c.removed.length ? T('去掉{names}', { names: c.removed.map(x => esc(T(x))).join(T('、')) }) : T('原局面')}</td><td>${signed(c.value)}</td></tr>`).join('')}</table></div></details>` : ''}`;
}

export function factorMulti(d, f, ctx) {
  const by = f.by, share = ctx.set.share !== false && f.items.length > 0, ok = by.map(x => x.state === 'ready');
  const [A, B] = sideNames(d, f, ctx.sayIn);
  const rows = [['', rowName(f), baseTip(f)], ...f.items.map(x => [x.name, T(x.name), whatOf(x.name, ctx.three, f.turn, extraOf(d))])];
  const raw = (x, key) => key ? x.items[key] ?? 0 : x.base, has = (k, key) => ok[k] && (!key || by[k].items[key] != null);       // 个别 AI 可能少拆一项，显示成 —
  const thrOf = x => effectiveClear(0.5, x.noise, ctx.set.noiseClear), rule = ctx.set.noiseClear ? T('小于 0.5，或小于它自己花色波动的 2 倍') : T('小于 0.5');
  const sum = x => Math.abs(x.base) + Object.values(x.items).reduce((s, v) => s + Math.abs(v), 0) || 1;
  const show = (x, key) => share ? raw(x, key) / sum(x) : raw(x, key);
  const fmt = v => share ? (v < 0 ? '−' : '+') + Math.round(Math.abs(v) * 100) + '%' : signed(v);
  const scale = 1.04 * Math.max(share ? .2 : f.clear * 2, ...by.flatMap((x, k) => !ok[k] ? [] : [...rows.map(([key]) => Math.abs(show(x, key))), ...(share ? [] : [Math.abs(x.total) + (x.noise || 0)])]));
  const w = v => Math.abs(v) / scale * 50;
  const lane = (k, v, faint, noise = 0) => `<span class="lane c${k % 3}"><i class="bar ${v < 0 ? 'neg' : ''} ${faint ? 'faint' : ''}" style="width:${w(v)}%"></i>${noise ? `<i class="err" style="left:${50 + (v - noise) / scale * 50}%;width:${w(noise * 2)}%"></i>` : ''}</span>`;
  const gone = k => by[k].state === 'pending' ? '…' : '—', weak = (k, key) => Math.abs(raw(by[k], key)) < thrOf(by[k]);
  const row = ([key, name, tip]) => {
    const lines = by.map((x, k) => `${x.name}${T('：')}${has(k, key) ? fmt(show(x, key)) + (share ? `（${signed(raw(x, key))}）` : '') : gone(k)}`);
    return `<div class="bar-row many ${by.every((x, k) => !has(k, key) || weak(k, key)) ? 'faint' : ''}" tabindex="0" data-tip="${esc(tip + '\n' + lines.join('\n'))}"><span class="name">${esc(name)}</span>
      <span class="plot many" style="--band-w:${share ? 0 : w(f.clear)}%">${by.map((x, k) => has(k, key) ? lane(k, show(x, key), weak(k, key)) : '<span class="lane"></span>').join('')}</span>
      <span class="vals">${by.map((x, k) => `<span class="${has(k, key) && weak(k, key) ? 'faint' : ''}">${has(k, key) ? fmt(show(x, key)) : gone(k)}</span>`).join('')}</span></div>`;
  };
  const total = share ? '' : `<div class="bar-row many sum" tabindex="0" data-tip="${esc(noiseTipOf(f.noise, ctx.three))}"><span class="name">${T('合计')}</span>
      <span class="plot many" style="--band-w:${w(f.clear)}%">${by.map((x, k) => ok[k] ? lane(k, x.total, false, x.noise) : '<span class="lane"></span>').join('')}</span>
      <span class="vals">${by.map((x, k) => `<span>${ok[k] ? signed(x.total) : gone(k)}</span>`).join('')}</span></div>`;
  const line = (x, k) => {
    const name = `${ctx.dot(k)}<b>${esc(ctx.ais[k].short)}</b>`;
    if (x.state === 'pending') return `<span>${name}<span class="pending"><i></i>${T('还在计算')}</span></span>`;
    if (x.state === 'gone') return `<span>${name}${T('当时没有算完，现在又找不到这个 AI。')}</span>`;
    if (x.state === 'failed') return `<span>${name}${T('没有算成，原因在“查看过程”里')}${T('。')}</span>`;
    if (x.state === 'none') return `<span>${name}${T('剥离要素后，它已经不能做要比较的动作，没有这张表。')}</span>`;
    const thr = thrOf(x);
    const top = Object.entries(x.items).filter(([, v]) => Math.abs(v) >= thr).sort((p, q) => Math.abs(q[1]) - Math.abs(p[1]));
    const lean = Math.abs(x.total) < thr ? T('两边很接近') : T('偏向<b>{side}</b>', { side: x.total > 0 ? A : B });
    const nth = i => esc(T(top[i][0]));
    const why = f.riichi ? top.length > 1 ? T('，其他要素里影响最大的是{x}，其次是{y}', { x: nth(0), y: nth(1) }) : top.length ? T('，其他要素里影响最大的是{x}', { x: nth(0) }) : f.items.length ? T('，其他要素的影响都不明显') : ''
      : top.length > 1 ? T('，影响最大的是{x}，其次是{y}', { x: nth(0), y: nth(1) }) : top.length && Object.keys(x.items).length > 1 ? T('，影响最大的是{x}，其余的影响都不明显', { x: nth(0) }) : top.length ? T('，影响最大的是{x}', { x: nth(0) }) : f.items.length ? T('，拆出来的要素影响都不明显') : '';
    const other = x.prefers === 'other' ? T('（它首选 {tile}，不在这两边里）', { tile: esc(ctx.sayIn(d, x.best)) }) : '';
    return `<span>${name}${lean}<span class="num quiet">${signed(x.total)}</span>${why}${other}${T('。')}</span>`;
  };
  return `<div class="agree">${by.map(line).join('')}</div>${f.items.length ? '' : `<p class="lead">${f.riichi ? T('没有别的能单独剥离的要素。') : NOTHING()}</p>`}${safeNote(d, f, ctx)}
    <div class="bars"><div class="axis"><span></span><span class="ends"><span>‹ ${T('支持{side}', { side: B })}</span><span>${T('支持{side}', { side: A })} ›</span></span><span></span></div>
    ${rows.map(row).join('')}${total}</div>
    ${premiseNote(f, ctx.ais)}<p class="note">${share ? T('占比 = 这一项 ÷ 这个 AI 各项（含“{row}”）绝对值之和。各 AI 的数值尺度不同（Miai、Akochan 的倾向更极端），按占比才好并排比较。淡色表示影响不明显（{rule}）；各项会互相影响，这些都是把各种组合试过后的平均。', { row: rowName(f), rule }) : T('数值是两边倾向的对数比，几个 AI 的单位相同：+1 表示两边的倾向相差约 2.7 倍。灰带（±{n}）按主 AI 画，淡色表示影响不明显（{rule}）。', { n: fmtNum(f.clear), rule })}</p>${turnNote(f)}${skippedNote(f)}
    ${ctx.set.combos ? `<details open><summary>${T('全部 {n} 种组合的重跑结果（主 AI）', { n: f.combos.length })}</summary><div class="combos"><table>${f.combos.map(c => `<tr><td>${c.removed.length ? T('去掉{names}', { names: c.removed.map(x => esc(T(x))).join(T('、')) }) : T('原局面')}</td><td>${signed(c.value)}</td></tr>`).join('')}</table></div></details>` : ''}`;
}
