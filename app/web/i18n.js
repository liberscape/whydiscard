// 三语。代码里直接写中文原文，译文在 i18n.json（和后端共用）。模板写法见 app/i18n.py，两边规则必须一致。
export const LANGS = { zh: '中文', en: 'English', ja: '日本語' };
const CATALOG = await (await fetch('i18n.json')).json();

const guess = () => navigator.languages.map(x => x.slice(0, 2)).find(x => LANGS[x]) || 'en';
let current = localStorage.getItem('nazekiru-lang');
if (!LANGS[current]) current = guess();
document.documentElement.lang = current === 'zh' ? 'zh-CN' : current;

export const lang = () => current;
export function setLang(x) {
  current = x;
  localStorage.setItem('nazekiru-lang', x);
  document.documentElement.lang = x === 'zh' ? 'zh-CN' : x;
}

function lookup(s) {
  const plain = s.replace(/#[一-鿿]+$/, '');
  if (current === 'zh') return plain;
  if (CATALOG[s]) return CATALOG[s][current === 'en' ? 0 : 1];
  let m = /^([东南西北])(\d)局(?:(\d+)本场)?$/.exec(s);
  if (m) return T(m[3] ? '{wind}{n}局{h}本场' : '{wind}{n}局', { wind: T(m[1] + '#风'), n: m[2], h: m[3] });
  m = /^(赤?)([1-9])([万饼索])$/.exec(s);
  return m ? T(m[1] + '{n}' + m[3], { n: m[2] }) : plain;
}

/** T('第 {n} 巡', { n: 3 })。参数原样填入，来自使用者的文字要先 esc */
export function T(s, args) {
  const text = lookup(s);
  return args ? text.replace(/\{(\w+)(?::([^{}|]*)\|([^{}]*))?\}/g, (all, k, one, many) => !(k in args) ? all : one === undefined ? args[k] : args[k] == 1 ? one : many) : text;
}
