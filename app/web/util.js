// 界面共用的无状态小工具（独立成原生 ES Module，方便单测与维护，不依赖打包工具）

export const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
export const signed = v => (v < 0 ? '−' : '+') + Math.abs(v).toFixed(2);
export const pct = p => p >= .995 && p < 1 ? '>99%' : p > 0 && p < .01 ? '<1%' : Math.round(p * 100) + '%';
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const hex = c => /^#[0-9a-f]{6}$/i.test(c);
export const wait = ms => new Promise(r => setTimeout(r, ms));
export const fmtNum = v => Number(Number(v).toFixed(2)).toString();

/** 牌谱文件的内容。天凤 Windows 版的 .mjlog 是 gzip 压缩过的，先解压；太大的不像牌谱，不读完 */
export async function readLog(file, most = 20 * 1024 ** 2) {
  const head = new Uint8Array(await file.slice(0, 2).arrayBuffer());
  if (head[0] !== 0x1f || head[1] !== 0x8b) return file.text();
  const reader = file.stream().pipeThrough(new DecompressionStream('gzip')).getReader(), parts = [];
  let size = 0;
  for (let r; !(r = await reader.read()).done; parts.push(r.value)) if ((size += r.value.length) > most) { reader.cancel(); throw Error('too big'); }
  return new Blob(parts).text();
}

/** 提示框：先按 URL 切段再逐段 HTML 转义，避免 URL 中的 & 被转成 &#38; 后截断链接 */
export function notice(text) {
  const s = String(text ?? ''), re = /https?:\/\/[^\s<>"'，。；！？）】》]+/g;
  let out = '', last = 0, m;
  while ((m = re.exec(s))) {
    const url = m[0].replace(/[.,;:!?)}\]]+$/, '');
    out += esc(s.slice(last, m.index)) + `<a href="${esc(url)}" target="_blank" rel="noreferrer">${esc(url)}</a>`;
    last = m.index + url.length;
  }
  return `<div class="notice" role="alert">${out + esc(s.slice(last))}</div>`;
}

export const DEFAULTS = {
  best: 50, actual: 10, hands: true, timeline: false, raw: false, combos: false, manual: false, share: true,
  dbl: true, own: true, box0: true, box1: true, box2: true, bar0: true, bar1: true, bar2: true,      // 手牌上的标记：own 你打的，box / bar 是第 n 个 AI 的框和柱子
  hardMark: true, splitMark: true, resize: true, remember: true, premise: true, safe: true, flow: true, threat: true, compare: true, cold: true, solo: true, east: true, top: true, noiseClear: true,
  color0: '', color1: '', color2: '',                                          // 各 AI 的颜色，空的用默认（浅色深色各一套）
  keys: {}, clothL: '', clothR: '',                                            // 改过的快捷键（动作 → 键，空字符串是不用）；左键、右键点桌布做什么
};

export const LAYOUT = () => ({ cards: {} });

/** 计算该手（或该 AI）的有效“明显”门槛：开启 noiseClear 时取 max(基础门槛, 2 倍花色波动) */
export function effectiveClear(baseClear, noise, noiseClear) {
  const base = Number(baseClear ?? 0.5);
  if (!noiseClear || !Number.isFinite(noise)) return base;
  return Math.max(base, +((noise * 2).toFixed(2)));
}

/** 按设置对要素表套用 noiseClear 门槛，返回新的视图对象（不改动原始缓存） */
export function applyThreshold(f, noiseClear) {
  if (!f || f.pending || f.gone || f.failed || !Array.isArray(f.items)) return f;
  const thr = effectiveClear(f.clear, f.noise, noiseClear);
  if (thr <= f.clear) return f;
  const relabel = items => items.map(x => {
    const clear = Math.abs(x.value) >= thr;
    const solo = !clear && Math.abs(x.single) >= thr;
    const out = { ...x, clear };
    if (solo) out.solo = true; else delete out.solo;
    return out;
  });
  return { ...f, clear: thr, items: relabel(f.items) };
}

// 两种颜色看上去差多少（OKLab 距离 ×100，15 以下正常视力也容易看混），和背景的对比度
export const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
export const lab = c => {
  const [r, g, b] = rgb(c), [l, m, s] = [.4122 * r + .5363 * g + .0515 * b, .2119 * r + .6807 * g + .1074 * b, .0883 * r + .2817 * g + .63 * b].map(Math.cbrt);
  return [.2105 * l + .7936 * m - .0041 * s, 1.978 * l - 2.4286 * m + .4506 * s, .0259 * l + .7828 * m - .8087 * s];
};
export const apart = (x, y) => { const p = lab(x), q = lab(y); return 100 * Math.hypot(...p.map((v, i) => v - q[i])); };
export const lum = c => { const [r, g, b] = rgb(c); return .2126 * r + .7152 * g + .0722 * b; };
export const contrast = (x, y) => { const [p, q] = [lum(x), lum(y)].sort((a, b) => b - a); return (p + .05) / (q + .05); };
