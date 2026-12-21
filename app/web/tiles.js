// 牌面全部自己画（SVG），不使用任何游戏的素材
import { T } from './i18n.js';
const INK = '#1d2b4f', RED = '#c8372d', GREEN = '#1c7a4a', BLUE = '#23539a';
const NUM = '一二三四五六七八九', SUIT = { m: '万', p: '饼', s: '索' };
const HONOR = { E: ['東', '东', INK], S: ['南', '南', INK], W: ['西', '西', INK], N: ['北', '北', INK], P: ['', '白', BLUE], F: ['發', '发', GREEN], C: ['中', '中', RED] };
const ACTION = { reach: '立直', chi_low: '吃', chi_mid: '吃', chi_high: '吃', pon: '碰', kan: '杠', hora: '和', ryukyoku: '九种九牌', pass: '不鸣', kita: '拔北' };

const glyph = (t, y, size, color) => `<text x="30" y="${y}" font-size="${size}" fill="${color}" text-anchor="middle" font-weight="700" font-family="'Noto Serif SC','Source Han Serif SC','STZhongsong','SimSun',serif">${t}</text>`;
const pip = (x, y, r, c) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/><circle cx="${x}" cy="${y}" r="${r * .62}" fill="none" stroke="#fffdf6" stroke-width="${r * .2}"/><circle cx="${x}" cy="${y}" r="${r * .18}" fill="#fffdf6"/>`;
const stick = (x, y, h, c, a = 0) => `<g transform="translate(${x} ${y}) rotate(${a})"><rect x="-3.4" y="${-h / 2}" width="6.8" height="${h}" rx="3.4" fill="${c}"/><path d="M-3.4 0h6.8" stroke="#fffdf6" stroke-width="1.6"/></g>`;

const L = 17, R = 43, X = 30;
const PIN = {
  1: [[X, 40, 19, RED]],
  2: [[X, 22, 12, GREEN], [X, 58, 12, BLUE]],
  3: [[15, 18, 10, BLUE], [X, 40, 10, RED], [45, 62, 10, GREEN]],
  4: [[L, 22, 11, BLUE], [R, 22, 11, GREEN], [L, 58, 11, GREEN], [R, 58, 11, BLUE]],
  5: [[16, 19, 10, BLUE], [44, 19, 10, GREEN], [X, 40, 10, RED], [16, 61, 10, GREEN], [44, 61, 10, BLUE]],
  6: [[L, 16, 10, GREEN], [R, 16, 10, GREEN], [L, 41, 10, RED], [R, 41, 10, RED], [L, 64, 10, RED], [R, 64, 10, RED]],
  7: [[14, 13, 7.5, GREEN], [X, 20, 7.5, GREEN], [46, 27, 7.5, GREEN], [L, 46, 9, RED], [R, 46, 9, RED], [L, 66, 9, RED], [R, 66, 9, RED]],
  8: [13, 31, 49, 67].flatMap(y => [[L, y, 8.5, BLUE], [R, y, 8.5, BLUE]]),
  9: [[16, GREEN], [40, RED], [64, BLUE]].flatMap(([y, c]) => [13, X, 47].map(x => [x, y, 8, c])),
};
const SOU = {
  2: [[X, 22, 28, GREEN], [X, 58, 28, GREEN]],
  3: [[X, 22, 28, GREEN], [L, 58, 28, GREEN], [R, 58, 28, GREEN]],
  4: [[L, 22, 28, GREEN], [R, 22, 28, BLUE], [L, 58, 28, BLUE], [R, 58, 28, GREEN]],
  5: [[14, 22, 28, GREEN], [46, 22, 28, BLUE], [X, 40, 28, RED], [14, 58, 28, BLUE], [46, 58, 28, GREEN]],
  6: [14, X, 46].flatMap(x => [[x, 22, 28, GREEN], [x, 58, 28, BLUE]]),
  7: [[X, 14, 19, RED], ...[14, X, 46].flatMap(x => [[x, 39, 19, GREEN], [x, 64, 19, BLUE]])],
  8: [[12, 22, 28, GREEN], [24, 22, 26, GREEN, -32], [36, 22, 26, GREEN, 32], [48, 22, 28, GREEN], [12, 58, 28, BLUE], [24, 58, 26, BLUE, 32], [36, 58, 26, BLUE, -32], [48, 58, 28, BLUE]],
  9: [[14, GREEN], [X, RED], [46, BLUE]].flatMap(([x, c]) => [15, 40, 65].map(y => [x, y, 20, c])),
};
const BIRD = `<path d="M18 66c-3-16 2-28 13-33l-3-8c-1-7 4-12 10-11 5 1 7 5 6 9l6 2-7 3c0 17-6 30-18 37z" fill="${GREEN}"/><path d="M24 60c1-11 5-18 12-22M30 62c3-6 6-12 7-18" stroke="#fffdf6" stroke-width="1.8" fill="none" stroke-linecap="round"/><circle cx="38" cy="20.5" r="1.9" fill="#fffdf6"/><path d="M18 66l-4 6M24 67l-1 6" stroke="${RED}" stroke-width="3" stroke-linecap="round"/>`;

function face(t) {
  if (t === 'back') return '';
  if (t === 'P') return `<rect x="12" y="13" width="36" height="54" rx="3" fill="none" stroke="${BLUE}" stroke-width="3.5"/>`;
  if (HONOR[t]) return glyph(HONOR[t][0], 55, 43, HONOR[t][2]);
  const n = +t[0], s = t[1], red = t.length === 3, c = x => red ? RED : x;
  if (s === 'm') return glyph(NUM[n - 1], 35, 31, c(INK)) + glyph('萬', 70, 31, RED);
  if (s === 'p') return PIN[n].map(([x, y, r, k]) => pip(x, y, r, c(k))).join('');
  return n === 1 ? BIRD : SOU[n].map(([x, y, h, k, a]) => stick(x, y, h, c(k), a)).join('');
}

const ALL = [...'mps'].flatMap(s => [1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => n + s)).concat(['5mr', '5pr', '5sr'], Object.keys(HONOR), 'back');
const symbol = t => {
  const [edge, body] = t === 'back' ? ['#17513b', '#2b7a5a'] : ['#c9bf9f', '#fffdf6'];
  return `<symbol id="t-${t}" viewBox="0 0 60 84"><rect width="60" height="84" rx="8" fill="${edge}"/><rect width="60" height="80" rx="8" fill="${body}"/><rect x=".6" y=".6" width="58.8" height="78.8" rx="7.5" fill="none" stroke="#00000024" stroke-width="1.2"/>${face(t)}</symbol>`;
};
const sprite = document.createElement('div');
sprite.hidden = true;
sprite.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg">${ALL.map(symbol).join('')}</svg>`;
document.body.prepend(sprite);

/** 牌或动作的名字，随界面语言变：5mr → 赤5万 / red 5m / 赤5萬 */
export const label = t => ACTION[t] ? T(ACTION[t]) : HONOR[t] ? T(HONOR[t][1] + ('ESWN'.includes(t) ? '#风' : '#牌')) : T((t.length === 3 ? '赤' : '') + t[0] + SUIT[t[1]]);
export const isTile = t => !ACTION[t];
export function tile(t, cls = '', note = '') {
  const name = (t === 'back' ? T('暗牌') : label(t)) + note;
  return `<span class="tile ${cls}" role="img" aria-label="${name}" title="${name}"><svg aria-hidden="true"><use href="#t-${t}"/></svg></span>`;
}
/** 切牌画牌，鸣牌、立直等写文字 */
export const act = (t, cls = '') => isTile(t) ? tile(t, cls) : `<span class="verb">${label(t)}</span>`;
/** 放进句子里：打 7万 / 立直 / 不鸣 */
export const say = t => isTile(t) ? T('打 {tile}', { tile: label(t) }) : label(t);
export const TILES = ALL.filter(t => t !== 'back');
