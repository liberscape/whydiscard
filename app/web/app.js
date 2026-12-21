import { T, lang, setLang, LANGS } from './i18n.js';
import { put, stored } from './store.js';
import { tile, act, say, label, isTile, TILES } from './tiles.js';

const $ = id => document.getElementById(id);
const main = $('main');
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const signed = v => (v < 0 ? '−' : '+') + Math.abs(v).toFixed(2);
const pct = p => p >= .995 && p < 1 ? '>99%' : p > 0 && p < .01 ? '<1%' : Math.round(p * 100) + '%';

// ---------- 设置（存在这台电脑的数据文件夹里，见 store.js） ----------
const DEFAULTS = {
  best: 50, actual: 10, hands: true, timeline: false, raw: false, combos: false, manual: false, share: true,
  dbl: true, own: true, box0: true, box1: true, box2: true, bar0: true, bar1: true, bar2: true,      // 手牌上的标记：own 你打的，box / bar 是第 n 个 AI 的框和柱子
  hardMark: true, splitMark: true, resize: true, remember: true, premise: true, safe: true, compare: true, cold: true, solo: true, east: true, top: true,
  color0: '', color1: '', color2: '',                                          // 各 AI 的颜色，空的用默认（浅色深色各一套）
  keys: {}, clothL: '', clothR: '',                                            // 改过的快捷键（动作 → 键，空字符串是不用）；左键、右键点桌布做什么
};
const set = { ...DEFAULTS, ...stored('settings') };
const saveSettings = () => put('settings', set);

const LAYOUT = () => ({ cards: {} });                                        // 使用者拖出来的大小，都按占总体的比例存；没拖过的自动
let lay = { ...LAYOUT(), ...stored('layout') };
const saveLayout = () => put('layout', lay);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

const S = { analysis: null, hand: null, pending: null, llm: null, job: null, view: () => {} };
// 同时用几个 AI 时：第 n 个 AI 用第 n 种颜色，排第一的是主 AI。凡是用颜色区分 AI 的地方都取 --ai0～2 这三个变量，改一处全都跟着变
const hex = c => /^#[0-9a-f]{6}$/i.test(c);
function paint() {
  for (const n of [0, 1, 2]) document.documentElement.style.setProperty('--ai' + n, hex(set['color' + n]) ? set['color' + n] : '');
}
paint();
const AIS = () => S.analysis?.ais || [];
const multi = () => AIS().length > 1;
const dot = (n, tip) => `<i class="dot c${n % 3}"${tip ? ` title="${esc(tip)}"` : ''}></i>`;
const three = () => S.analysis?.players === 3;                                // 正在看的是三人麻将
const costText = (e, n, players) => (n > 1 ? T('同时用 {n} 个 AI。', { n }) : '') + T('预计：评估每一手的时间约为只用 {base} 的 {a} 倍，攻防难局的要素表约 {b} 倍（在后台继续算，可以先看别的）；内存最多多占约 {m} MB。', { base: players === 3 ? 'Hakugin' : 'Mortal', a: e.decide, b: e.factor, m: e.memory });
const wait = ms => new Promise(r => setTimeout(r, ms));

async function api(path, body) {
  let r;
  try {
    r = await fetch(`/api/${path}?lang=${lang()}`, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  } catch { throw Error(T('连不上本机程序，它可能已经关闭。请重新启动“为何切”。')); }
  const j = await r.json();
  if (!r.ok) throw Error(j.error || T('出错了'));
  return j;
}
const notice = text => `<div class="notice" role="alert">${esc(text).replace(/https?:\/\/[\w./%?=~-]+[\w/]/g, u => `<a href="${u}" target="_blank" rel="noreferrer">${u}</a>`)}</div>`;

// ---------- 首页：导入、选座位 ----------
async function welcome(error) {
  stopPlay();
  S.analysis = S.hand = S.pending = S.pos = null;
  S.view = () => welcome();                                               // 切换语言时重画当前这一页
  sessionStorage.removeItem('analysis');
  $('to-home').hidden = true;
  main.innerHTML = `<section class="welcome">
    <h1>${T('别的 AI 告诉你何切，<br>它告诉你为何切。')}</h1>
    <p>${T('导入一份牌谱，看看哪几手值得回想，以及立直、点数、亲家、宝牌各自起了多大作用。')}</p>
    <div id="msg">${error ? notice(error) : ''}</div>
    <div id="setup"></div>
    <label class="drop" id="drop"><input type="file" id="file" accept=".json,application/json"><b>${T('选择牌谱文件，或拖到这里')}</b><span class="quiet">${T('用本项目的雀魂脚本保存的 .json，四人、三人麻将都可以')}</span></label>
    <details class="howto"><summary>${T('怎么从雀魂保存牌谱')}</summary><ol>
      <li>${T('装浏览器扩展 {link}。在浏览器的扩展管理页打开它的“详细信息”，开启“允许运行用户脚本”（Edge 叫“允许用户脚本”）。不开启，脚本完全不会运行。', { link: '<a href="https://www.tampermonkey.net/" target="_blank" rel="noreferrer">Tampermonkey</a>' })}</li>
      <li>${T('点 {link}，会在默认浏览器里打开，在出现的页面点“安装”。Tampermonkey 装在别的浏览器里的话，把这个地址复制过去：{url}', { link: `<a href="majsoul_record_saver.user.js" target="_blank">${T('牌谱保存脚本')}</a>`, url: `<code>${location.origin}/majsoul_record_saver.user.js</code>` })}</li>
      <li>${T('刷新雀魂网页，顶部出现绿色提示就说明脚本在运行。之后打开一份牌谱（四人、三人都可以），会自动下载 .json，拖到上面的框里。')}</li></ol>
      <p class="note">${T('脚本只读取你自己打开的牌谱，不向服务器多发请求。雀魂官方未必认可，可能有账号风险。国服已实测；国际服和日服用同一套客户端，还没有试过。')}</p></details>
    <p class="quiet ai-line" id="ai-line"></p>
    <div class="after" id="after"><span>${T('没有牌谱？先看示例')}${T('：')}<button class="link" id="demo">${T('四人麻将')}</button> <button class="link" id="demo3">${T('三人麻将')}</button></span><span class="quiet">${T('牌谱只在这台电脑上分析。向 LLM 提问时，才会把那一手的局面发给你自己填的服务商')}</span></div>
    <section class="past" id="past"></section>
  </section>`;
  api('history').then(x => pastList(x), () => {});
  const drop = $('drop');
  $('file').onchange = e => e.target.files[0] && load(e.target.files[0]);
  $('demo').onclick = () => inspect({ demo: '4p' });
  $('demo3').onclick = () => inspect({ demo: '3p' });
  for (const n of ['dragover', 'dragleave', 'drop']) drop.addEventListener(n, e => { e.preventDefault(); drop.classList.toggle('over', n === 'dragover'); });
  drop.addEventListener('drop', e => e.dataTransfer.files[0] && load(e.dataTransfer.files[0]));
  const st = await api('status').catch(e => ({ problem: e.message }));
  if (!$('setup')) return;
  if (st.problem) $('msg').innerHTML = notice(st.problem);
  if (st.setup) setupGuide(st.setup, st.setup_3p);
  api('ais').then(aiLine, () => {});
}
const abroad = () => T('下载页打不开？它在海外网站 Hugging Face 上，有的地区要用网络代理才能打开。');
/** 第一次打开：还没有能用的 AI，引导使用者去原页面下载权重，再选进来。放好之前导入不了牌谱，先收起来。
 *  other：另一种人数的引导，可以换过去。done：放好以后做什么（导入到一半才发现缺 AI 时，接着导入） */
function setupGuide(x, other, done) {
  for (const id of ['drop', 'after']) if ($(id)) $(id).hidden = true;
  const sanma = x.players === 3, p = { file: `<code>${esc(x.file)}</code>`, m: x.size_mb, link: `<a href="${esc(x.url)}" target="_blank" rel="noreferrer">${sanma ? T('Hakugin 的下载页') : T('Mortal 298k 的下载页')}</a>` };
  $('setup').innerHTML = `<section class="setup"><h2>${T('还差一步：放入 AI 的权重')}</h2>
    <p>${sanma ? T('三人麻将要用专门的日麻 AI，推荐 Hakugin（白銀）。它由别人训练并公开，不能随本软件分发，需要你自己下载一次。') : T('分析要用日麻 AI 的权重文件。它由别人训练并公开，不能随本软件分发，需要你自己下载一次。')}</p>
    <ol><li>${sanma ? T('打开 {link}，在页面里找到 {file}（约 {m} MB），点它下载。使用条件写在那个项目的说明里：可以用来个人学习和复盘，不能商用。', p) : T('打开 {link}，点“Files and versions”，再点 {file} 右边的下载图标（约 {m} MB）。使用条件写在那一页。', p)}
        <br><span class="quiet">${sanma ? T('下载页打不开？它在海外网站 GitHub 上，有的地区要用网络代理才能打开。') : abroad()}</span></li>
      <li>${T('下载完成后，把文件拖到下面，或点一下选择它。')}</li></ol>
    <label class="drop small" id="wdrop"><input type="file" id="wfile" accept=".pth,.pt,.safetensors"><b>${T('放入权重文件')}</b><span class="quiet">${T('会复制到模型文件夹，并核对是否和原页面的一致')}</span></label>
    <div id="wmsg" role="status"></div>
    <p class="note">${T('想用别的 AI，或想自己放文件：')}<button class="link" id="setup-ai">${T('打开“日麻 AI”设置')}</button></p>
    ${other ? `<p class="note">${sanma ? T('想先分析四人麻将：') : T('想先分析三人麻将：')}<button class="link" id="setup-other">${sanma ? T('改放四人麻将的权重') : T('改放三人麻将的权重')}</button></p>` : ''}</section>`;
  $('setup-ai').onclick = () => showSettings('ai');
  if (other) $('setup-other').onclick = () => setupGuide(other, x);
  const drop = $('wdrop');
  const put = async f => {
    if (!f || drop.classList.contains('busy-drop')) return;
    if (!/\.(pth|pt|safetensors)$/i.test(f.name)) { $('wmsg').innerHTML = notice(T('请选权重文件（.pth、.pt 或 .safetensors）。')); return; }
    drop.classList.add('busy-drop');
    $('wmsg').innerHTML = `<div class="pending"><i></i>${T('正在复制并核对，通常只要几秒')}</div>`;
    try {
      const e = await importWeights(f), bad = e.problem;
      if (done && !bad && e.players === x.players) return done();
      if (done) throw Error(bad ? T('已放入 {name}，但还不能用：{why}', { name: e.name, why: bad }) : sanma ? T('已放入 {name}，但它不能分析三人麻将。', { name: e.name }) : T('已放入 {name}，但它不能分析四人麻将。', { name: e.name }));
      await welcome(bad ? T('已放入 {name}，但还不能用：{why}', { name: e.name, why: bad }) : '');
      if (!bad && $('msg')) $('msg').innerHTML = `<div class="hint" role="status">${esc(e.known ? T('已放好 {name}，文件和原页面的一致。现在可以导入牌谱，或先看示例。', { name: e.name }) : T('已放好 {name}。本软件不认识这份权重，没法核对它是否完整，但可以用。', { name: e.name }))}</div>`;
    } catch (e) { if ($('wmsg')) { $('wmsg').innerHTML = notice(e.message); drop.classList.remove('busy-drop'); } }
  };
  $('wfile').onchange = e => { put(e.target.files[0]); e.target.value = ''; };
  for (const n of ['dragover', 'dragleave', 'drop']) drop.addEventListener(n, e => { e.preventDefault(); drop.classList.toggle('over', n === 'dragover'); });
  drop.addEventListener('drop', e => put(e.dataTransfer.files[0]));
}
/** 文件直接作为请求内容发给本机程序，不经过网络，也不整份读进内存 */
async function importWeights(f) {
  let r;
  try { r = await fetch(`/api/ais/import?lang=${lang()}&name=${encodeURIComponent(f.name)}`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: f }); } catch { throw Error(T('文件没有读完整，请再试一次。')); }
  const j = await r.json();
  if (!r.ok) throw Error(j.error || T('出错了'));
  return j;
}
/** 主页下方：以前分析过的牌谱，点一下回看，不用重新分析 */
function pastList(x, all) {
  const el = $('past');
  if (!el) return;
  const when = t => new Date(t * 1000).toLocaleString(document.documentElement.lang, { year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  const row = i => {
    const name = i.names[i.seat];
    const info = [i.players === 3 && T('三人麻将'), T('第 {n} 位', { n: i.place }), T('{n} 点', { n: i.score }), T('{n} 局', { n: i.rounds }), i.total && T('{p}% 和 AI 一样', { p: Math.round(i.same / i.total * 100) }), i.asked && T('问过 {n} 次', { n: i.asked }), i.left && T('要素表还剩 {n} 项没算', { n: i.left })].filter(Boolean).join(' · ');
    return `<li><button class="open" data-open="${i.id}"><b>${esc(name || T('东1局坐{wind}', { wind: T('东南西北'[i.seat] + '#风') }))}</b><time title="${T('导入并分析的时间')}">${esc(when(i.time))}</time><small>${esc(info)}</small><small>${esc(i.ais.join(T('、')))}</small></button><button class="link quiet" data-forget="${i.id}">${T('删除')}</button></li>`;
  };
  const shown = all ? x.items : x.items.slice(0, 8);
  el.innerHTML = x.items.length ? `<h2>${T('分析过的牌谱')}</h2><ul>${shown.map(row).join('')}</ul>${shown.length < x.items.length ? `<button class="link" id="past-all">${T('显示全部 {n} 份', { n: x.items.length })}</button>` : ''}` : '';
  el.querySelectorAll('[data-open]').forEach(b => b.onclick = async () => {
    S.view = () => { main.innerHTML = `<div class="busy" role="status"><i></i>${T('正在打开')}</div>`; };
    S.view();
    try { review(await api('analyses/' + b.dataset.open)); } catch (e) { welcome(e.message); }
  });
  el.querySelectorAll('[data-forget]').forEach(b => sure(b, async () => {
    try { pastList(await api(`history/${b.dataset.forget}/delete`, {}), all); } catch (e) { $('msg').innerHTML = notice(e.message); }
  }));
  if ($('past-all')) $('past-all').onclick = () => pastList(x, true);
}
/** 删东西要点两次 */
function sure(b, run) {
  b.onclick = () => {
    if (!b.dataset.sure) { b.dataset.sure = '1'; b.textContent = T('确定删除？再点一次'); b.classList.add('danger'); return; }
    b.disabled = true;
    run();
  };
}

const load = async f => inspect({ text: await f.text() });
for (const n of ['dragover', 'drop']) addEventListener(n, e => e.preventDefault());   // 拖到框外也不要让窗口直接打开这个文件

async function inspect(source) {
  try {
    const x = await api('inspect', source);
    if (x.setup) needAi(x, source); else pickSeat(x, source);
  } catch (e) { welcome(e.message); }
}
/** 四人、三人麻将的 AI 不通用：缺了能分析这份牌谱的，先放进来再接着导入 */
function needAi(info, source) {
  S.view = () => needAi(info, source);
  main.innerHTML = `<section class="welcome"><h1>${info.players === 3 ? T('这份是三人麻将的牌谱') : T('这份是四人麻将的牌谱')}</h1><div id="setup"></div><p><button class="link" id="back">${T('回到主页')}</button></p></section>`;
  $('back').onclick = () => welcome();
  setupGuide(info.setup, null, () => inspect(source));
}

function pickSeat(info, source) {
  S.pending = source;
  S.view = () => pickSeat(info, source);
  main.innerHTML = `<section class="welcome"><h1>${T('哪一位是你？')}</h1><p>${T('共 {n} 局。', { n: info.rounds })}${source.demo ? T('示例是电脑之间的对局，选谁都可以。') : ''}</p>
      <div class="seats-pick">${info.names.map((n, i) => `<button data-seat="${i}"><small>${T('东1局坐{wind}', { wind: T('东南西北'[i] + '#风') })}</small>${esc(n || T('（没有昵称）'))}</button>`).join('')}</div>
      <button class="link" id="back">${T('回到主页')}</button></section>`;
  $('back').onclick = () => welcome();
  main.querySelectorAll('[data-seat]').forEach(b => b.onclick = () => runAnalysis(() => api('analyses', { ...S.pending, seat: +b.dataset.seat, remember: set.remember }), info.players));
}

/** 分析要等一会儿：显示做到哪一步；用了几个 AI 或较慢的 AI 时，说一句大概要多久 */
async function runAnalysis(start, players) {
  stopPlay();
  let x = null;
  try { x = await api('ais'); } catch { /* 只影响提示 */ }
  const g = x?.groups.find(v => v.players === players), chosen = g ? g.selected.map(id => x.entries.find(e => e.id === id)).filter(Boolean) : [];
  const slow = chosen.length > 1 || chosen.some(e => (e.cost || x.cost[e.kind] || {}).decide > 1);
  S.analysis = S.hand = null;
  S.view = () => { main.innerHTML = `<div class="busy" role="status"><i></i>${slow ? T('正在分析') : T('正在分析，通常十秒左右，慢一些的电脑会更久')}<span class="more" id="progress"></span>${slow ? `<span class="more">${esc(costText(g.estimate, chosen.length, players))}</span>` : ''}</div>`; };
  S.view();
  const timer = setInterval(() => api('progress').then(p => { if ($('progress')) $('progress').textContent = p.text || ''; }, () => {}), 700);
  try { review(await start()); } catch (e) { welcome(e.message); } finally { clearInterval(timer); }
}

// ---------- 复盘页：整局逐步回放 ----------
// 位置 S.pos = {round, step}：step 是这一局第几条事件之后的牌桌，step == steps.length 是局结果。
// 决策（Mortal 评估过的选择）用 overview 里的 step 对到回放上；同一步可能有两个（要不要立直、立直时切哪张）。
const isMistake = h => !h.same && h.p_best > set.best / 100 && h.p_actual < set.actual / 100;
const isOpen = (r, e) => !!S.hand && S.hand.round === r && S.hand.event === e;
// 各家按“相对你”排：四人是 你、下家、对面、上家，三人没有对面
const who = r => r == null ? '' : T((three() ? ['你', '下家', '上家'] : ['你', '下家', '对面', '上家'])[r]);
const placeOf = r => three() && r === 2 ? 3 : r;                               // 画在牌桌的哪一边：三人时上家仍在左边，对面空着
const decsAt = (r, s) => S.decs.filter(h => h.round === r && h.step === s);
const keyOf = h => `${h.round},${h.event}`;
const posKey = (r, s) => r * 100000 + s;
const signedPts = v => v > 0 ? '+' + v : v < 0 ? '−' + -v : '±0';

function review(o, at) {
  stopPlay();
  S.analysis = o;
  S.rounds = []; S.rd = []; S.details = {}; S.hand = null; S.working = null; S.cmp = {}; S.picking = null;
  S.decs = [...o.hands].sort((a, b) => a.round - b.round || a.step - b.step || a.after_reach - b.after_reach);
  sessionStorage.setItem('analysis', o.id);
  $('to-home').hidden = false;
  if (!S.llm) api('llm').then(x => { S.llm = x; if (S.hand?.d) renderDetail(); }, () => {});
  main.innerHTML = `<div class="replay"><div class="stage"><p class="status" id="status"></p><section class="board" id="board"></section><section class="mine" id="mine" aria-label="${T('你的手牌')}"></section><div class="controls" id="controls"></div></div>
      <div class="right"><section class="timeline" id="timeline" aria-label="${T('时间轴')}"></section><div class="detail" id="detail"></div></div></div>`;
  $('board').ondblclick = e => {                                         // 双击其他三家的手牌：全部显示或隐藏
    if (!set.dbl || !e.target.closest('.hand-row .hand') || S.pos.step >= S.rd[S.pos.round].steps.length) return;
    getSelection()?.removeAllRanges();
    toggleHands();
  };
  const cloth = (e, k) => {                                              // 点桌布：各家手牌和副露以外的地方
    if (!ACTIONS[k] || !S.pos || e.target.closest('.hand-row')) return;
    e.preventDefault();
    nav(k);
  };
  $('board').onclick = e => cloth(e, set.clothL);
  $('board').oncontextmenu = e => cloth(e, set.clothR);
  S.view = () => { renderControls(); renderTimeline(); if (S.pos) render(); };      // 第一局还没载入时没有位置
  renderControls();
  renderTimeline();
  go(at ? at[0] : 0, at ? at[1] : 0);
  if (o.factors_left) pollFactors();
}

// ---------- 后台的要素表 ----------
// 较慢的 AI（如 Miai）的要素表在后台一手一手算，算好一手，界面就更新那一手
const sigOf = d => !d?.factors ? '' : ['pending', 'gone', 'failed'].find(k => d.factors[k]) || (d.factors.by ? d.factors.by.map(x => x.state).join() : 'ready');
const sigNow = x => x.ais[0] === 'none' ? '' : x.ais[0] !== 'ready' ? x.ais[0] : x.ais.length > 1 ? x.ais.join() : 'ready';
function pollFactors() {
  const id = S.analysis.id;
  clearTimeout(S.fpoll);
  S.fpoll = setTimeout(async () => {
    if (S.analysis?.id !== id) return;
    let st;
    try { st = await api(`analyses/${id}/factors`); } catch { return; }
    if (S.analysis?.id !== id) return;
    let marks = false, reopen = false;
    for (const h of S.decs) {
      const x = st.hands[keyOf(h)];
      if (!x) continue;
      const was = h.factors ? (h.factors.pending ? 'p' : 'r') : '', now = x.state === 'none' ? '' : x.state === 'pending' ? 'p' : 'r';
      if (was !== now || (now === 'r' && h.factors.total !== x.total)) {
        h.factors = now ? { why: h.factors?.why, attack_defense: h.factors?.attack_defense, total: x.total, ...(now === 'p' ? { pending: true } : {}) } : null;
        marks = true;
      }
      const d = S.details[keyOf(h)];
      if (d && sigOf(d) !== sigNow(x)) { if (isOpen(h.round, h.event)) d.stale = reopen = true; else delete S.details[keyOf(h)]; }
    }
    S.analysis.factors_left = st.left;
    S.working = st.working;
    if (!$('board')) return;
    if (marks) renderTimeline();
    if (reopen) render(); else showWorking();
    if (st.left > 0) pollFactors();
  }, 1500);
}
const workingText = () => T('后台还在算要素表（剩 {n} 项）', { n: S.analysis.factors_left }) + (S.working ? T('：') + S.working : '');
function showWorking() {
  const el = $('working');
  if (!el) return;
  if (S.analysis?.factors_left) el.textContent = workingText(); else el.remove();
}
const eastBlind = () => S.analysis?.east && set.east ? AIS().filter(x => !x.east).map(x => x.short).join(T('、')) : '';     // 把东风战当成半庄的 AI
const foot = () => `<div class="foot"><span class="quiet">${multi() ? T('数值反映这几个 AI 的偏好，不是标准答案') : T('数值反映 {ai} 的偏好，不是标准答案', { ai: esc(AIS()[0]?.name || 'Mortal') })}${eastBlind() ? `<br>${T('东风战：{ai} 把它当成半庄，越接近终局越不准', { ai: esc(eastBlind()) })}` : ''}${S.analysis?.factors_left ? `<br><span id="working">${esc(workingText())}</span>` : ''}</span><button class="link quiet" id="trace">${T('查看过程')}</button></div>`;

function loadRound(r) {
  if (!S.analysis || r < 0 || r >= S.analysis.rounds.length) return Promise.resolve(null);
  const id = S.analysis.id;
  S.rounds[r] ??= api(`analyses/${id}/rounds/${r}`).then(x => { if (S.analysis?.id === id) S.rd[r] = x; return x; }, e => { S.rounds[r] = null; throw e; });
  return S.rounds[r];
}

async function go(round, step, pick = 0) {
  const o = S.analysis;
  round = Math.max(0, Math.min(o.rounds.length - 1, round));
  let rd;
  try { rd = await loadRound(round); } catch (e) { $('detail').innerHTML = notice(e.message); return; }
  if (S.analysis !== o || !$('board')) return;                           // 已经换了牌谱或离开了这一页
  S.pos = { round, step: Math.max(0, Math.min(rd.steps.length, step)) };
  S.pick = Math.max(0, Math.min(pick, decsAt(S.pos.round, S.pos.step).length - 1));
  sessionStorage.setItem('pos', `${S.pos.round},${S.pos.step}`);
  render();
  loadRound(round + 1).catch(() => {});                                  // 先把下一局取来，翻页不用等
}

// ---------- 前后移动 ----------
const ownTurn = w => w.who === 0 && ['zimo', 'gangzimo', 'chi', 'pon'].includes(w.type);
const kindAt = (rd, s) => s >= rd.steps.length ? 'end' : rd.steps[s].what.type;

async function stepBy(dir) {
  const { round, step } = S.pos, rd = S.rd[round];
  let s = step + dir;
  while (s > 0 && s < rd.steps.length && kindAt(rd, s) === 'kaigang') s += dir;      // 翻宝牌并进相邻的一步
  if (s < 0) { if (round > 0) { const p = await loadRound(round - 1); go(round - 1, p.steps.length); } return; }
  if (s > rd.steps.length) { if (round < S.analysis.rounds.length - 1) go(round + 1, 0); else stopPlay(); return; }
  go(round, s);
}

async function turnBy(dir) {
  const { round, step } = S.pos;
  for (let r = round; r >= 0 && r < S.analysis.rounds.length; r += dir) {
    const rd = await loadRound(r);
    for (let s = r === round ? step + dir : dir > 0 ? 0 : rd.steps.length - 1; s >= 0 && s < rd.steps.length; s += dir)
      if (ownTurn(rd.steps[s].what)) return go(r, s);
  }
}

/** 按条件找下一处（或上一处）决策；同一步里已经在看第一个时，第二个也算“下一处” */
function findDec(test, dir, wrap) {
  const here = posKey(S.pos.round, S.pos.step), list = S.decs.filter(test);
  const cur = S.hand && S.decs.find(h => isOpen(h.round, h.event));
  const after = h => posKey(h.round, h.step) > here || (cur && h.step === cur.step && h.round === cur.round && h.after_reach > cur.after_reach);
  const before = h => posKey(h.round, h.step) < here || (cur && h.step === cur.step && h.round === cur.round && h.after_reach < cur.after_reach);
  const hit = dir > 0 ? list.find(after) : list.findLast(before);
  return hit || (wrap ? (dir > 0 ? list[0] : list[list.length - 1]) : null);
}
const jump = h => h && go(h.round, h.step, decsAt(h.round, h.step).indexOf(h));
const KINDS = {
  diff: { test: h => !h.same, name: () => T('和 AI 不一致') },
  bad: { test: isMistake, name: () => T('明显失误') },
  hard: { test: h => !!h.factors?.attack_defense, name: () => T('攻防难局') },
  dealin: { test: h => h.dealin, name: () => T('放铳') },
  split: { test: h => !!h.split, name: () => T('AI 之间意见不一'), multi: true },
};
const kinds = () => Object.keys(KINDS).filter(k => !KINDS[k].multi || multi());

function nav(k) {
  if (k === 'play') return togglePlay();
  if (k === 'hands') return toggleHands();
  if (k === 'timeline') { set.timeline = !set.timeline; saveSettings(); renderControls(); renderTimeline(); return; }
  stopPlay();
  const { round } = S.pos || { round: 0 };
  ({
    'step-': () => stepBy(-1), 'step+': () => stepBy(1), 'turn-': () => turnBy(-1), 'turn+': () => turnBy(1),
    'round-': () => go(round - 1, 0), 'round+': () => go(round + 1, 0),
    'diff-': () => jump(findDec(KINDS.diff.test, -1)), 'diff+': () => jump(findDec(KINDS.diff.test, 1)),
    'bad-': () => jump(findDec(KINDS.bad.test, -1)), 'bad+': () => jump(findDec(KINDS.bad.test, 1)),
    'hard-': () => jump(findDec(KINDS.hard.test, -1)), 'hard+': () => jump(findDec(KINDS.hard.test, 1)),
  })[k]?.();
}
function toggleHands() {
  set.hands = !set.hands;
  saveSettings();
  const rd = S.pos && S.rd[S.pos.round];
  if (rd) { renderStatus(rd, S.pos.step); renderBoard(); }
}
// 快捷键和点桌布都能用的动作：[名字, 默认的键]
const ACTIONS = {
  'step-': [() => T('上一步'), 'ArrowLeft'], 'step+': [() => T('下一步'), 'ArrowRight'],
  'turn-': [() => T('上一巡（上一次轮到你）'), 'ArrowUp'], 'turn+': [() => T('下一巡（下一次轮到你）'), 'ArrowDown'],
  'round-': [() => T('上一局'), 'PageUp'], 'round+': [() => T('下一局'), 'PageDown'],
  'diff-': [() => T('上一处和 AI 不一致的选择'), 'Shift+ArrowLeft'], 'diff+': [() => T('下一处和 AI 不一致的选择'), 'Shift+ArrowRight'],
  'bad-': [() => T('上一处明显失误'), ''], 'bad+': [() => T('下一处明显失误'), ''],
  'hard-': [() => T('上一处攻防难局'), ''], 'hard+': [() => T('下一处攻防难局'), ''],
  play: [() => T('开始或暂停自动播放'), 'Space'], hands: [() => T('显示或隐藏别家的手牌'), ''], timeline: [() => T('显示或隐藏时间轴'), ''],
};

function togglePlay() {
  if (S.play) return stopPlay();
  S.play = setInterval(() => {
    const rd = S.pos && S.rd[S.pos.round];
    if (!rd || !$('board') || S.pos.step >= rd.steps.length) return stopPlay();        // 走到局结果就停
    stepBy(1);
  }, 900);
  renderControls();
}
function stopPlay() {
  if (!S.play) return;
  clearInterval(S.play);
  S.play = null;
  if ($('controls')) renderControls();
}

// 键的写法：Ctrl+Alt+Shift+KeyA，按键盘上的位置（KeyboardEvent.code）记，不受输入法和大小写影响
const KEYS = { ArrowLeft: '←', ArrowRight: '→', ArrowUp: '↑', ArrowDown: '↓', Minus: '-', Equal: '=', BracketLeft: '[', BracketRight: ']', Backslash: '\\', Semicolon: ';', Quote: "'", Comma: ',', Period: '.', Slash: '/', Backquote: '`' };
const keyText = k => k.split('+').map(x => x === 'Space' ? T('空格') : KEYS[x] || x.replace(/^(Key|Digit)/, '').replace(/^Numpad/, 'Num ')).join(' + ');
function keyCode(e) {
  if (!e.code || /^(Control|Shift|Alt|Meta|OS|Fn|CapsLock|NumLock)/.test(e.code)) return '';
  const code = /^Numpad/.test(e.code) && e.key.length > 1 && e.key !== 'Enter' ? e.key : e.code;      // 关掉 NumLock 的小键盘当方向键用
  return [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', code].filter(Boolean).join('+');
}
const keyFor = k => set.keys?.[k] ?? ACTIONS[k][1];
const keyTag = k => keyFor(k) ? T('（{key}）', { key: keyText(keyFor(k)) }) : '';

addEventListener('keydown', e => {
  if (!S.analysis || !$('controls') || !$('drawer').hidden || !$('settings').hidden || e.metaKey || e.isComposing || e.target.closest?.('input, textarea, select, [contenteditable]')) return;
  const code = keyCode(e), k = code && Object.keys(ACTIONS).find(a => keyFor(a) === code);
  if (!k || (/^(Space|Enter)$/.test(code) && e.target.matches?.('button:focus-visible, summary:focus-visible, a:focus-visible'))) return;      // 用 Tab 选中了按钮时，空格和回车是按那个按钮
  e.preventDefault();
  if (!e.repeat || /[-+]$/.test(k)) nav(k);                                // 按住不放：前进后退连着走，开关类的只算一次
});

// ---------- 画面 ----------
function render() {
  const { round, step } = S.pos, rd = S.rd[round], decs = decsAt(round, step), h = decs[S.pick];
  S.hand = h ? { round: h.round, event: h.event, h, d: S.details[keyOf(h)] } : null;
  if (!h || S.picking?.key !== keyOf(h)) S.picking = null;
  renderStatus(rd, step);
  renderBoard();
  updateControls();
  markTimeline();
  if (!h) return renderIdle(rd, step);
  if (S.hand.d) renderDetail(); else $('detail').innerHTML = `<div class="busy small" role="status"><i></i></div>`;
  if (S.hand.d && !S.hand.d.stale) return;                               // 后台又算出了新结果：先留着旧的，取到新的再换，免得闪一下
  api(`analyses/${S.analysis.id}/hands/${h.round}/${h.event}`).then(d => {
    S.details[keyOf(h)] = d;
    if (!isOpen(h.round, h.event)) return;                                 // 已经走到别处
    S.hand.d = d;
    renderBoard();
    renderDetail();
  }, e => { if (isOpen(h.round, h.event)) $('detail').innerHTML = notice(e.message); });
}

const turnAt = (rd, step) => 1 + rd.steps.slice(1, step).filter(s => s.what.type === 'dapai' && s.what.who === 0).length;

function describe(w) {
  const t = w.t && label(w.t), p = { who: who(w.who), tile: t };
  switch (w.type) {
    case 'qipai': return T('配牌');
    case 'zimo': return w.who === 0 || set.hands ? T('{who}摸到 {tile}', p) : T('{who}摸牌', p);
    case 'gangzimo': return w.who === 0 || set.hands ? T('{who}从岭上摸到 {tile}', p) : T('{who}从岭上摸牌', p);
    case 'dapai': return (w.riichi ? T('{who}立直，打 {tile}', p) : T('{who}打 {tile}', p)) + (w.tsumogiri ? T('（摸切）') : '');
    case 'chi': return T('{who}吃 {tile}', p);
    case 'pon': return T('{who}碰 {tile}', p);
    case 'minkan': return T('{who}明杠 {tile}', p);
    case 'ankan': return T('{who}暗杠 {tile}', p);
    case 'kakan': return T('{who}加杠 {tile}', p);
    case 'kita': return T('{who}拔北', p);
    case 'kaigang': return T('翻开新的宝牌指示牌 {tile}', p);
    default: return '';
  }
}

function describeEnd(e) {
  if (e.type === '荒牌流局') return T('荒牌流局');
  if (e.type !== '和') return T('途中流局');
  const wins = e.win.map(w => w.tsumo ? T('{who}自摸和了 {tile}', { who: who(w.who), tile: label(w.t) }) : T('{who}荣和 {tile}', { who: who(w.who), tile: label(w.t) }));
  return wins.join(T('；')) + (e.dealin != null ? T('，{who}放铳', { who: who(e.dealin) }) : '');
}

function renderStatus(rd, step) {
  const end = step >= rd.steps.length, r = S.analysis.rounds[S.pos.round];
  $('status').innerHTML = `<b>${esc(T(rd.name))}</b><span>${end ? T('局结束') : step ? T('第 {n} 巡', { n: turnAt(rd, step) }) : ''}</span>
    <span class="what">${esc(end ? describeEnd(rd.end) : describe(rd.steps[step].what))}</span><span class="quiet num">${T('第 {i}/{n} 步', { i: step + 1, n: r.steps })}</span>`;
}

const meld = m => `<span class="meld">${m.map(x => tile(x.back ? 'back' : x.t, x.rot ? 'side' : '')).join('')}</span>`;
const NEXT = { 9: 1, E: 'S', S: 'W', W: 'N', N: 'E', P: 'F', F: 'C', C: 'P' };
const doraOf = t => t === '1m' && three() ? '9m' : t.length === 1 ? NEXT[t] : (NEXT[+t[0]] || +t[0] + 1) + t[1];
/** 拔出来的北，和副露放在一起 */
const kitaOf = s => s.kita ? `<span class="meld kita" title="${T('拔北 {n} 张', { n: s.kita })}">${tile('N').repeat(s.kita)}</span>` : '';

function renderBoard() {
  const { round, step } = S.pos, rd = S.rd[round], end = step >= rd.steps.length;
  const snap = rd.steps[Math.min(step, rd.steps.length - 1)], w = end ? { type: 'end' } : snap.what, d = S.hand?.d;
  const wins = end && rd.end.win ? rd.end.win : [];
  const shown = r => r === 0 || set.hands || end;                       // 局结束时全部亮开
  const riverTile = (x, last) => tile(x.t, [x.riichi && 'side', x.tsumogiri && 'tsumo', x.called && 'called', last && (end ? 'win' : 'last')].filter(Boolean).join(' '),
    (x.tsumogiri ? T('，摸切') : T('，手切')) + (x.riichi ? T('，立直宣言') : '') + (x.called ? T('，被鸣走') : '') + (last && end ? T('，和了牌') : ''));
  const lastW = rd.steps[rd.steps.length - 1].what, ronTile = end && rd.end.dealin != null && lastW.type === 'dapai' && lastW.who === rd.end.dealin;
  const river = (s, r) => {
    const last = (w.type === 'dapai' && w.who === r) || (ronTile && r === rd.end.dealin) ? s.river.length - 1 : -1;
    return [0, 6, 12].map((a, k) => `<div>${s.river.slice(a, k < 2 ? a + 6 : undefined).map((x, i) => riverTile(x, a + i === last)).join('')}</div>`).join('');
  };
  const winTile = r => { const x = wins.find(v => v.who === r && !v.tsumo); return x ? tile(x.t, 'drawn win', T('，和了牌')) : ''; };
  const handTiles = (s, r) => {
    if (!shown(r)) return Array.from({ length: s.hand.length + (s.drawn ? 1 : 0) }, () => tile('back')).join('');
    const won = wins.some(v => v.who === r && v.tsumo);
    return s.hand.map(x => tile(x)).join('') + (s.drawn ? tile(s.drawn, 'drawn ' + (won ? 'win' : ''), won ? T('，和了牌') : T('，刚摸到')) : '') + winTile(r);
  };
  const seat = (s, r) => `<div class="seat r${placeOf(r)}"><div class="river">${river(s, r)}</div>${r ? `<div class="hand-row"><span class="hand">${handTiles(s, r)}</span><span class="melds">${kitaOf(s)}${s.melds.map(meld).join('')}</span></div>` : ''}</div>`;
  const scores = end ? rd.end.scores : snap.seats.map(s => s.score);
  const pinfo = (s, r) => { const st = rd.seats[r]; return `<span class="p p${placeOf(r)}${st.dealer ? ' dealer' : ''}" title="${st.dealer ? T('{who}（亲家）', { who: who(r) }) : who(r)}"><em>${T(st.wind + '#风')}</em>${scores[r]}${s.riichi ? `<mark>${T('立直')}</mark>` : ''}</span>`; };
  $('board').innerHTML = `<div class="table">${snap.seats.map(seat).join('')}
      <div class="center"><div class="mid"><b>${T(rd.round)}</b><small>${T('{n} 本场', { n: rd.honba })}${snap.kyotaku ? `<span class="dot"> · </span><span>${T('供托 {n}', { n: snap.kyotaku })}</span>` : ''}</small>
        <div class="indicators" title="${T('宝牌指示牌。宝牌是 {tiles}', { tiles: snap.indicators.map(x => label(doraOf(x.slice(0, 2)))).join(T('、')) })}">${snap.indicators.map(x => tile(x, '', T('，宝牌指示牌'))).join('')}</div><small>${T('余 {n} 张', { n: snap.left })}</small></div>${snap.seats.map(pinfo).join('')}</div></div>`;
  renderMine(snap.seats[0], end ? null : S.hand?.d, rd.steps[step + 1]?.what, end ? { won: wins.some(v => v.who === 0 && v.tsumo), tail: winTile(0) } : {});
  layout();
}

/** 自己的手牌。各 AI 的首选用各自的颜色框住，你打的用粗黑框；牌上方的柱子越高，那个 AI 越倾向打这张。
 *  立直和鸣牌不对应手里的某一张，在手牌旁边用文字块表示 */
function renderMine(me, d, next, { won, tail = '' }) {
  const names = AIS().map(a => a.short), n = names.length, boxes = names.map((_, k) => set['box' + k]), bars = names.map((_, k) => set['bar' + k]);
  const bests = !d ? [] : multi() ? d.ais.map(x => x.best) : [d.best];
  const tsumogiri = next?.type === 'dapai' && next.who === 0 && next.tsumogiri;
  // 同样的牌有好几张时只标一张；你摸切的就标刚摸到的那张
  const onDrawn = t => t === me.drawn && (!me.hand.includes(t) || (t === d.actual && tsumogiri));
  const at = t => onDrawn(t) ? me.hand.length : me.hand.indexOf(t);
  const slot = (c, body, cls = '') => {
    const p = c ? c.by || [c.p] : [], own = c && set.own && c.act === d.actual, rings = !c ? [] : bests.flatMap((b, k) => b === c.act && boxes[k] ? [k] : []);
    const tip = c && [isTile(c.act) ? label(c.act) : sayIn(d, c.act), c.act === d.actual && T('你选的'), ...names.map((x, k) => `${x}${T('：')}${p[k] == null ? '—' : pct(p[k])}${bests[k] === c.act ? T('（首选）') : ''}`)].filter(Boolean).join('\n');
    return `<span class="slot ${cls}" style="--r:${rings.length}"${c ? ` data-tip="${esc(tip)}"` : ''}>
      <span class="pbars ${n > 1 ? '' : 'one'}">${c ? names.map((_, k) => bars[k] ? `<i class="c${k % 3}" style="height:${p[k] >= .005 ? Math.max(4, p[k] * 100) : 0}%"></i>` : '').join('') : ''}</span>
      <span class="face">${c ? body.replace(/ title="[^"]*"/, '') : body}${rings.map((k, i) => `<i class="ring c${k % 3}" style="--i:${i}"></i>`).join('')}${own ? '<i class="ring own"></i>' : ''}</span></span>`;
  };
  const mark = {};
  if (d) for (const c of d.candidates) if (isTile(c.act) && at(c.act) >= 0) mark[at(c.act)] = c;
  const all = [...me.hand.map((x, i) => slot(mark[i], tile(x))), me.drawn ? slot(mark[me.hand.length], tile(me.drawn, won ? 'win' : '', won ? T('，和了牌') : T('，刚摸到')), 'drawn') : ''].join('');
  const others = !d || !(set.own || boxes.some(Boolean) || bars.some(Boolean)) ? [] : d.candidates.filter(c => !isTile(c.act) && (c.act === d.actual || bests.includes(c.act) || (c.by || [c.p]).some(p => p >= .01)));
  const key = (cls, text) => `<span><i class="${cls}"></i>${text}</span>`;
  const ais = names.map((x, k) => boxes[k] || bars[k] ? key(`key c${k % 3}`, esc(x)) : '').join('');
  $('mine').innerHTML = `<div class="myhand ${bars.some(Boolean) ? '' : 'flat'}">${all}${tail}${me.melds.map(meld).join('')}${kitaOf(me)}${others.length ? `<span class="acts">${others.map(c => slot(c, actIn(d, c.act))).join('')}</span>` : ''}</div>
    <p class="legend">${d ? (set.own ? key('key own', T('你打的')) : '') + ais + (bars.some(Boolean) ? `<span>${T('柱子越高越想打')}</span>` : '') : ''}${key('last', T('刚打出的牌'))}<span>${T('变暗的牌是摸切')}</span></p>`;
  $('mine').querySelectorAll('[data-tip]').forEach(bindTip);
}

// ---------- 各部分的大小 ----------
// 牌桌、手牌、按钮、时间轴、右边的每张卡片都可以拖边缘或角来调大小：右侧一整条竖缝调左右，部分之间的横缝调上下。
// 没有画出把手，鼠标移到边上指针会变；在边上双击就回到自动大小。宽度不到 900 时改成一列：牌桌按高度缩小，不用滚动就能看到手牌和按钮，也不能拖。
const PAD = 20, GUT = 18, GAP = 8, STATUS = 28;
function layout() {
  const root = main.querySelector('.replay');
  if (!root || main.hidden) return;
  const flow = innerWidth < 900, W = root.clientWidth - 2 * PAD, H = flow ? clamp(innerHeight - 76, 440, 700) : root.clientHeight - 2 * 12;
  root.classList.toggle('flow', flow);
  const low = clamp(H * .05, 33, 46);                                                  // 按钮那一条自动时的高度
  const handOf = c => clamp(!flow && lay.hand ? lay.hand * H : clamp(H * .19, 124, 210), 80, Math.max(90, H - STATUS - c - 3 * GAP - 160));
  const tableOf = c => flow ? Math.min(Math.min(W, 640) * 498 / 528, Math.max(240, innerHeight - 72 - STATUS - handOf(c) - c - 3 * GAP)) : H - STATUS - handOf(c) - c - 3 * GAP;
  const left = flow ? W : clamp(lay.col ? lay.col * W : Math.max(tableOf(low) * 528 / 498, W - GUT - 760), 320, W - GUT - 320);
  const bar = $('controls').firstElementChild, fit = bar && fitButtons(bar, left, H);
  if (lay.ctrl && fit) { lay.btn = fit.at(lay.ctrl * H) / fit.auto; delete lay.ctrl; saveLayout(); }      // 以前的版本存的是高度
  const ctrl = lay.btn && fit ? Math.max(18, fit.high(fit.size(lay.btn))) : low, hand = handOf(ctrl), table = tableOf(ctrl);
  S.size = { W, H, ctrl, hand, table, left, fit };
  root.style.cssText = `--left:${left}px;--table:${table}px;--hand:${hand}px;--ctrl:${ctrl}px`;
  const zoom = (el, z) => { if (el) el.style.zoom = z.toFixed(4); };
  zoom($('board').firstElementChild, Math.min(left / 528, table / 498));
  const mine = $('mine').firstElementChild, legend = $('mine').lastElementChild;
  if (mine) {                                                                          // 先定牌的大小，余下的高度都给柱子
    const flat = mine.classList.contains('flat'), low = flat ? 8 : 24, room = hand - legend.offsetHeight;
    mine.style.cssText = `--bar:${low}px;zoom:1`;
    const h = mine.offsetHeight, z = Math.min(left / Math.max(560, mine.offsetWidth + 4), room / h, 2.4);
    mine.style.setProperty('--bar', (flat ? low : clamp(room / z - h + low, low, 84)) + 'px');
    zoom(mine, z);
  }
  if (fit) fit.apply(lay.btn || 1);
  const tl = $('timeline');
  tl.style.height = !flow && lay.tl ? clamp(lay.tl * H, 64, H - 150) + 'px' : '';
  sizeCards();
}
/** 手牌下方的按钮：大小 = 自动的大小 × 倍数。一行放不下就换行，最大到最宽的那一组占满左栏 */
function fitButtons(bar, left, H) {
  bar.style.zoom = 1;
  bar.style.maxWidth = 'none';
  const ws = [...bar.children].map(g => Math.ceil(g.getBoundingClientRect().width)), h = bar.firstElementChild.offsetHeight, X = 10, Y = 6;
  const rows = z => ws.reduce(([n, x], w) => x && x + X + w > left / z ? [n + 1, w] : [n, x ? x + X + w : w], [1, 0])[0];
  const high = z => (rows(z) * (h + Y) - Y) * z;
  const auto = Math.min((left - 1) / (ws.reduce((s, w) => s + w + X, -X)), clamp(H * .05, 33, 46) / h, 2.4);
  const down = (z, ok) => { while (z > .4 && !ok(z)) z -= .01; return z; };
  const top = down(Math.min((left - 1) / Math.max(...ws), 4), z => high(z) <= H * .3);
  return {
    auto, high, size: m => clamp(auto * m, .4, Math.max(auto, top)),
    at: c => down(Math.max(auto, top), z => high(z) <= c),                              // 给这么高，最大能画多大
    apply(m) { const z = this.size(m); bar.style.maxWidth = left / z + 'px'; bar.style.zoom = z.toFixed(4); },
  };
}
function sizeCards() {
  if (!S.size) return;
  const flow = innerWidth < 900;
  $('detail').querySelectorAll('[data-card]').forEach(el => {
    const h = !flow && lay.cards[el.dataset.card], px = h ? Math.max(56, h * S.size.H) + 'px' : '';
    el.classList.toggle('sized', !!h);
    el.style[el.dataset.card === 'ask' ? 'height' : 'maxHeight'] = px;                // 提问框拖大了，输入框跟着变大；别的卡片内容有多少就最多多高
  });
}
addEventListener('resize', layout);

/** 鼠标在哪条边上：x 是左右之间的竖缝，y 是某条横缝，都有就是角 */
function edgeAt(x, y) {
  const root = main.querySelector('.replay');
  if (!root || main.hidden || !set.resize || root.classList.contains('flow') || !$('drawer').hidden) return null;
  const box = el => el.getBoundingClientRect(), L = box(main.querySelector('.stage')), R = box(main.querySelector('.right'));
  if (y < L.top || y > L.bottom || x < L.left || x > R.right) return null;
  const inX = x >= L.right - 4 && x <= R.left + 4, rows = [];
  const add = (name, top, bottom, side) => rows.push({ name, top, bottom, side });
  add('hand', box($('board')).bottom - 5, box($('mine')).top + 5, 0);
  add('ctrl', box($('mine')).bottom - 3, box($('controls')).top + 1, 0);
  if (!$('timeline').hidden) add('tl', box($('timeline')).bottom - 5, box($('detail')).top + 3, 1);
  const D = box($('detail'));
  if (x < D.left + $('detail').clientWidth) $('detail').querySelectorAll('[data-card]').forEach(el => { const b = box(el); if (b.bottom > D.top + 10 && b.bottom < D.bottom) add('card:' + el.dataset.card, b.bottom - 5, b.bottom + 8, 1); });
  const more = inX ? 5 : 0, nearX = x >= L.right - 12 && x <= R.left + 12;                // 角的范围放宽一点，好对准
  const hit = rows.find(r => y >= r.top - more && y <= r.bottom + more && (inX || (r.side ? x > R.left : x < L.right)));
  return inX || hit ? { x: inX || !!(hit && nearX), y: hit?.name } : null;
}
const edgeName = e => !e ? '' : e.x && e.y ? 'xy' : e.x ? 'x' : 'y';
let drag = null, lastDown = { t: 0 };
addEventListener('pointermove', e => {
  if (drag) return moveEdge(e);
  if (e.buttons) return;
  const name = edgeName(edgeAt(e.clientX, e.clientY)), el = document.documentElement;
  if ((el.dataset.edge || '') !== name) name ? el.dataset.edge = name : delete el.dataset.edge;
});
addEventListener('pointerdown', e => {
  const at = e.button === 0 && edgeAt(e.clientX, e.clientY);
  if (!at) return;
  e.preventDefault();
  e.stopPropagation();
  $('tip').hidden = true;
  const key = (at.x ? 'x' : '') + (at.y || '');
  if (lastDown.key === key && e.timeStamp - lastDown.t < 400) {                            // 双击：恢复自动
    if (at.x) delete lay.col;
    if (at.y?.startsWith('card:')) delete lay.cards[at.y.slice(5)]; else if (at.y) delete lay[at.y === 'ctrl' ? 'btn' : at.y];
    lastDown = { t: 0 };
    saveLayout();
    return layout();
  }
  lastDown = { key, t: e.timeStamp };
  const card = at.y?.startsWith('card:') && $('detail').querySelector(`[data-card="${at.y.slice(5)}"]`);
  drag = { ...at, card, x0: e.clientX, y0: e.clientY, size: { ...S.size }, tl: $('timeline').offsetHeight, h: card?.offsetHeight, full: card?.scrollHeight + 2 };
  try { main.setPointerCapture(e.pointerId); } catch { /* 没有也能拖 */ }
}, true);
function moveEdge(e) {
  const { size: z, x0, y0 } = drag, dy = e.clientY - y0;
  if (!drag.moved && Math.abs(e.clientX - x0) + Math.abs(dy) < 3) return;
  drag.moved = true;
  if (drag.x) lay.col = clamp(z.left + e.clientX - x0, 320, z.W - GUT - 320) / z.W;
  if (drag.y === 'hand') lay.hand = clamp(z.hand - dy, 80, z.hand + z.table - 160) / z.H;
  if (drag.y === 'ctrl' && z.fit) {
    const c = clamp(z.ctrl - dy, 18, z.ctrl + z.hand - 80), b = z.fit.at(c);
    lay.btn = b / z.fit.auto;
    lay.hand = (z.hand + z.ctrl - z.fit.high(b)) / z.H;
  }
  if (drag.y === 'tl') lay.tl = clamp(drag.tl + dy, 64, z.H - 150) / z.H;
  if (drag.card) {
    const k = drag.card.dataset.card, h = Math.max(56, drag.h + dy);
    if (k !== 'ask' && h >= drag.full) delete lay.cards[k]; else lay.cards[k] = h / z.H;
  }
  layout();
}
for (const n of ['pointerup', 'pointercancel']) addEventListener(n, () => {
  if (!drag) return;
  if (drag.moved) saveLayout();
  drag = null;
  S.swallow = true;                                                                     // 拖完松手不要算成点了下面的按钮
  setTimeout(() => { S.swallow = false; });
});
addEventListener('click', e => { if (S.swallow) { e.preventDefault(); e.stopPropagation(); } }, true);

const CTRL = [
  ['round-', () => '‹ ' + T('局#按钮')], ['turn-', () => '‹ ' + T('巡#按钮')], ['step-', () => '‹', 'big'], ['step+', () => '›', 'big'], ['turn+', () => T('巡#按钮') + ' ›'], ['round+', () => T('局#按钮') + ' ›'], null,
  ['diff-', () => '‹ ' + T('分歧')], ['diff+', () => T('分歧') + ' ›'], null,
  ['play', () => S.play ? '❚❚' : '▶'], ['timeline', () => T('时间轴')],
];
const ctrlTip = k => (k === 'play' ? (S.play ? T('暂停') : T('自动播放')) + T('：每 0.9 秒走一步，到局末停下') : k === 'timeline' ? T('每一次选择的位置，点一下跳过去') : ACTIONS[k][0]()) + keyTag(k);
function controlsHtml() {
  const groups = [[]];
  for (const c of CTRL) c ? groups[groups.length - 1].push(c) : groups.push([]);
  return `<div class="ctl">${groups.map(g => `<div class="group">${g.map(([k, text, cls]) =>
    `<button class="${[cls, k === 'timeline' && set.timeline && 'on', k === 'play' && S.play && 'on'].filter(Boolean).join(' ')}" data-nav="${k}" title="${esc(ctrlTip(k))}" aria-label="${esc(ctrlTip(k))}"${k === 'timeline' ? ` aria-expanded="${!!set.timeline}"` : ''}>${text()}</button>`).join('')}</div>`).join('')}</div>`;
}
function renderControls() {
  $('controls').innerHTML = controlsHtml();
  $('controls').querySelectorAll('[data-nav]').forEach(b => b.onclick = () => nav(b.dataset.nav));
  updateControls();
  layout();
}
function updateControls() {
  if (!S.pos || !S.rd[S.pos.round]) return;
  const { round, step } = S.pos, last = S.analysis.rounds.length - 1, rd = S.rd[round];
  const off = {
    'round-': round === 0, 'step-': round === 0 && step === 0, 'turn-': round === 0 && step === 0,
    'round+': round === last, 'step+': round === last && step >= rd.steps.length, 'turn+': round === last && step >= rd.steps.length,
    'diff-': !findDec(KINDS.diff.test, -1), 'diff+': !findDec(KINDS.diff.test, 1),
  };
  $('controls').querySelectorAll('[data-nav]').forEach(b => { b.disabled = !!off[b.dataset.nav]; });
}

// ---------- 时间轴 ----------
function roundResult(r) {
  if (r.type === '荒牌流局') return { text: T('流局'), delta: r.delta };
  if (r.type !== '和') return { text: T('途中流局'), delta: 0 };
  if (r.win.includes(0)) return { text: r.tsumo ? T('自摸') : T('和了'), delta: r.delta, cls: 'pos' };
  if (r.dealin === 0) return { text: T('放铳'), delta: r.delta, cls: 'neg' };
  if (r.tsumo) return { text: T('被自摸'), delta: r.delta };
  return { text: T('他家和了'), delta: r.delta };
}

function tickTip(h) {
  const tags = kinds().filter(k => k !== 'diff' && KINDS[k].test(h)).map(k => KINDS[k].name());
  const ais = multi() ? AIS().map((a, k) => `${a.short} ${h.bests[k] ? say(h.bests[k]) : '—'}`).join(' · ') : h.same ? T('AI 也一样') : `AI ${say(h.best)}`;
  return `${T(h.name)} · ${T('第 {n} 巡', { n: h.turn })} · ${T('{n} 点', { n: h.score })}\n${T('你')} ${say(h.actual)}${multi() ? '\n' : ' · '}${ais}${tags.length ? '\n' + tags.join(T('、')) : ''}`;
}

/** 一次选择一格。短线的颜色和高低：你和（主）AI 差多少；底色连成一片的是攻防难局；短线空心的是几个 AI 意见不一 */
function renderTimeline() {
  const o = S.analysis, el = $('timeline');
  el.hidden = !set.timeline;
  if (!set.timeline) return layout();
  const types = { same: ['', T('一致'), h => h.same], diff: ['diff', T('不一致'), KINDS.diff.test], bad: ['diff bad', T('明显失误'), isMistake] };
  if (set.hardMark) types.hard = ['hard', T('攻防难局'), KINDS.hard.test];
  if (set.splitMark && multi()) types.split = ['split', T('AI 之间意见不一'), KINDS.split.test];
  if (!types[S.only]) S.only = null;
  const cls = h => [!h.same && 'diff', isMistake(h) && 'bad', types.hard && types.hard[2](h) && 'hard', types.split && h.split && 'split', S.only && !types[S.only][2](h) && 'dim'].filter(Boolean).join(' ');
  el.innerHTML = `<div class="tl-head"><span>${T('{n} 次选择，{p}% 和 AI 一样', { n: o.total, p: Math.round(o.same / o.total * 100) })}</span>
      <span class="tl-legend">${Object.entries(types).map(([k, [c, name, test]]) => `<button data-only="${k}" aria-pressed="${S.only === k}" title="${esc(T('点一下只突出这一类，再点一次取消'))}"><i class="tick ${c}"></i>${name} <span class="num">${S.decs.filter(test).length}</span></button>`).join('')}</span></div>
    <div class="tl-rows">${o.rounds.map((r, i) => {
      const res = roundResult(r);
      return `<div class="tl-row" data-round="${i}"><button class="tl-name" data-go="${i},0" title="${esc(T('跳到这一局开头'))}">${esc(T(r.name))}<small>${r.start}</small></button>
        <div class="tl-ticks">${S.decs.filter(h => h.round === i).map(h => `<button class="tick ${cls(h)}" data-h="${S.decs.indexOf(h)}" data-tip="${esc(tickTip(h))}" aria-label="${esc(tickTip(h))}"></button>`).join('')}</div>
        <button class="tl-res ${res.cls || ''}" data-go="${i},${r.steps - 1}" title="${esc(T('跳到这一局的结果'))}">${res.text}${res.delta ? ` <span class="num">${signedPts(res.delta)}</span>` : ''}</button></div>`;
    }).join('')}</div>`;
  el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { stopPlay(); go(...b.dataset.go.split(',').map(Number)); });
  el.querySelectorAll('[data-h]').forEach(b => { b.onclick = () => { stopPlay(); jump(S.decs[+b.dataset.h]); }; bindTip(b); });
  el.querySelectorAll('[data-only]').forEach(b => b.onclick = () => { S.only = S.only === b.dataset.only ? null : b.dataset.only; renderTimeline(); });
  markTimeline();
  layout();
}
function markTimeline() {
  const el = $('timeline');
  if (!S.pos || !el || el.hidden) return;
  el.querySelectorAll('.tl-row').forEach(row => row.classList.toggle('here', +row.dataset.round === S.pos.round));
  el.querySelectorAll('[data-h]').forEach(b => { const h = S.decs[+b.dataset.h]; b.classList.toggle('here', isOpen(h.round, h.event)); });
}

// ---------- 右侧：没有选择的一步、局结果 ----------
function keyHint() {
  const pair = (k, text) => { const x = [keyFor(k + '-'), keyFor(k + '+')].filter(Boolean).map(keyText).join('  '); return x && text({ k: `<b>${esc(x)}</b>` }); };
  const all = [pair('step', x => T('{k} 一步一步走', x)), pair('turn', x => T('{k} 跳到上一次或下一次轮到你', x)), pair('diff', x => T('{k} 跳到和 AI 不一致的地方', x)), pair('round', x => T('{k} 换局', x))].filter(Boolean);
  return all.length ? all.join(T('，')) + T('。') : '';
}
/** 最值得回想的几手：AI 的首选和你选的，倾向差得最多的 */
const worth = () => S.decs.filter(h => !h.same).sort((x, y) => (y.p_best - y.p_actual) - (x.p_best - x.p_actual) || y.gap - x.gap).slice(0, 3);
function topCard() {
  const list = set.top ? worth() : [];
  return list.length ? `<div class="card"><h3>${T('先看这几手')}</h3><p class="note">${T('AI 的首选和你选的，倾向差得最多的。')}</p>
      <ul class="worth">${list.map((h, i) => `<li><button data-worth="${i}"><b>${esc(T(h.name))} · ${T('第 {n} 巡', { n: h.turn })}</b><span class="choice">${isTile(h.actual) ? T('你打') : T('你选')} ${act(h.actual)}</span><span class="choice">${isTile(h.best) ? T('AI 打') : T('AI 选')} ${act(h.best)}</span><small class="num">${T('{a} 对 {b}', { a: esc(pct(h.p_actual)), b: esc(pct(h.p_best)) })}</small></button></li>`).join('')}</ul></div>` : '';
}
/** 和牌的役和点数。牌谱里没有直接记，由手牌算出来、和点数变化对得上才有 */
const span = (a, b) => b > a ? `${a}～${b}` : `${a}`;
function yakuList(e) {
  return (e.win || []).map(w => {
    const s = w.score, name = e.win.length > 1 ? `${who(w.who)} · ` : '';
    if (!s) return `<p class="note">${name}${T('役种没有算出来：按手牌算的点数和牌谱里的对不上。')}</p>`;
    const size = s.han ? T('{n} 番', { n: span(s.han, s.upto) }) + (s.han < 5 ? ' ' + T('{n} 符', { n: s.fu }) : '') : '', limit = s.limit ? (s.times > 1 ? T('{n} 倍役满', { n: s.times }) : T(s.limit)) : '';
    return `<p class="yaku"><b>${name}${[size, limit].filter(Boolean).join(' · ')} · ${T('{n} 点', { n: s.points })}</b>${s.yaku.map(y => `<span>${esc(T(y.name))}${y.han || y.upto ? ` <small class="num">${span(y.han, y.upto)}</small>` : ''}</span>`).join('')}</p>${s.yaku.some(y => y.upto) ? `<p class="note">${T('这份牌谱没有记里宝牌，张数是从点数反推的；满贯以上多一番点数也一样，只能推出范围。')}</p>` : ''}`;
  }).join('');
}
function renderIdle(rd, step) {
  const end = step >= rd.steps.length, o = S.analysis;
  const jumpBtn = k => { const n = S.decs.filter(KINDS[k].test).length; return `<button class="ghost" data-kind="${k}" ${n ? '' : 'disabled'}>${KINDS[k].name()} <span class="num">${n}</span></button>`; };
  const result = end ? `<div class="card"><h3>${esc(describeEnd(rd.end))}</h3>${yakuList(rd.end)}<table class="result-table">${rd.seats.map((s, r) => `<tr><td>${who(r)}<small>${T(s.wind + '#风')}${s.dealer ? ' · ' + T('亲家') : ''}</small></td>
      <td class="num ${rd.end.delta[r] > 0 ? 'pos' : rd.end.delta[r] < 0 ? 'neg' : ''}">${signedPts(rd.end.delta[r])}</td><td class="num">${rd.end.scores[r]}</td></tr>`).join('')}</table></div>` : '';
  const east = o.east && set.east ? `<p class="hint">${eastBlind() ? three() ? T('这份是东风战。{ai} 把对局当成半庄，以为后面还有南场，所以点数和终局的影响会被低估，东 2、东 3 局尤其明显。', { ai: esc(eastBlind()) }) : T('这份是东风战。{ai} 把对局当成半庄，以为后面还有南场，所以点数和终局的影响会被低估，东 3、东 4 局尤其明显。用半庄牌谱试过：让 Mortal 298k 把南 4 局当成东 4 局，六手里约有一手首选会变。', { ai: esc(eastBlind()) }) : T('这份是东风战，AI 也知道。只是“接近终局”不会单独拆出来，它的影响算在“局面本身”里。')}</p>` : '';
  $('detail').innerHTML = `${east}${result}${topCard()}<div class="card"><h3>${end ? T('这一局结束了') : T('这一步不需要你做选择')}</h3>
      <p class="lead">${T('{n} 次选择，{p}% 和 AI 一样', { n: o.total, p: Math.round(o.same / o.total * 100) })}${T('。')}${T('跳到下一处：')}</p>
      <div class="jumps">${kinds().map(jumpBtn).join('')}</div>
      <p class="note">${keyHint()} <button class="link quiet" id="to-keys">${T('改快捷键')}</button>${set.resize && innerWidth >= 900 ? ' ' + T('把鼠标移到各部分的边缘或角上可以拖动调整大小，双击边缘恢复。') : ''}</p></div>
    ${foot()}`;
  $('to-keys').onclick = () => showSettings('keys');
  $('detail').querySelectorAll('[data-worth]').forEach(b => b.onclick = () => { stopPlay(); jump(worth()[+b.dataset.worth]); });
  $('detail').querySelectorAll('[data-kind]').forEach(b => b.onclick = () => { stopPlay(); jump(findDec(KINDS[b.dataset.kind].test, 1, true)); });
  $('trace').onclick = showTrace;
}

// ---------- 右侧：这一步的选择 ----------
function renderDetail() {
  const d = S.hand.d, h = S.hand.h, decs = decsAt(h.round, h.step);
  const you = t => isTile(t) ? T('你打') : T('你选'), ai = t => isTile(t) ? T('AI 打') : T('AI 选'), show = t => actIn(d, t);
  const tabs = decs.length > 1 ? `<div class="tabs" role="tablist">${decs.map((x, i) => `<button role="tab" data-pick="${i}" aria-selected="${i === S.pick}">${x.after_reach ? T('立直时切哪张') : T('要不要立直')}${x.same ? '' : ' ·'}</button>`).join('')}</div>` : '';
  const picks = multi() ? `<div class="picks">${d.ais.map((x, n) => `<span class="choice" title="${esc(x.name)}">${dot(n)}<small>${esc(AIS()[n].short)}</small>${x.best ? show(x.best) : '—'}</span>`).join('')}</div>` : '';
  $('detail').innerHTML = `${tabs}<header><h2><span class="choice">${you(d.actual)} ${show(d.actual)}</span>${multi() ? '' : `<span class="choice">${d.actual === d.best ? T('AI 也一样') : `${ai(d.best)} ${show(d.best)}`}</span>`}
      ${isMistake(h) ? `<span class="tag bad">${T('明显失误')}</span>` : ''}${KINDS.hard.test(d) ? `<span class="tag">${T('攻防难局')}</span>` : ''}${h.dealin ? `<span class="tag bad">${T('放铳')}</span>` : ''}${h.split ? `<span class="tag">${T('AI 之间意见不一')}</span>` : ''}</h2>${picks}</header>
    ${d.factors ? factorCard(d) + askCard(d) + candidateCard(d) : candidateCard(d) + factorCard(d) + askCard(d)}${set.manual ? '<div class="card" id="manual" data-card="manual"></div>' : ''}
    ${foot()}`;
  $('detail').querySelectorAll('[data-pick]').forEach(b => b.onclick = () => { S.pick = +b.dataset.pick; render(); });
  $('detail').querySelectorAll('[data-share]').forEach(b => b.onclick = () => { set.share = b.dataset.share === '1'; saveSettings(); renderDetail(); });
  bindPair(d);
  askSafe(d);
  $('trace').onclick = showTrace;
  bindAsk(d);
  $('detail').querySelectorAll('[data-tip]').forEach(bindTip);
  if (set.manual) manualCard(d);
  sizeCards();
}

/** 同一张牌有几种吃法时，写出用手里哪两张；只有一种就写“吃” */
const CHI = { chi_low: [1, 2], chi_mid: [-1, 1], chi_high: [-2, -1] };
function chiWith(d, t) {
  const x = d?.table.asked?.t;
  return CHI[t] && x && d.candidates.filter(c => CHI[c.act]).length > 1 ? CHI[t].map(n => +x[0] + n + x[1]) : null;
}
const sayIn = (d, t) => chiWith(d, t) ? T('用{tiles}吃', { tiles: chiWith(d, t).map(label).join('') }) : say(t);
const actIn = (d, t) => chiWith(d, t) ? `<span class="verb with">${label(t)}${chiWith(d, t).map(x => tile(x)).join('')}</span>` : act(t);

// ---------- 候选与计算器事实 ----------
const spaced = s => lang() === 'zh' && /^\d/.test(s) ? ' ' + s : s;            // 中文里数字前面留一个空格：都是 3 向听
const shanten = n => n === 0 ? T('听牌') : T('{n} 向听', { n });
const danger = n => `<span title="${T('朴素危险度 {n}：0 是现物，9 最危险', { n })}"><span class="word">${n === 0 ? T('现物') : n <= 3 ? T('较安全') : n <= 6 ? T('有风险') : T('危险')} </span>${n}</span>`;

function candidateCard(d) {
  if (multi()) return candidateCardMulti(d);
  const keep = d.candidates.filter((c, i) => i < 5 || c.act === d.actual), rest = d.candidates.filter(c => !keep.includes(c));
  const calc = d.candidates.some(c => c.calc);
  const row = c => `<tr><td><span>${actIn(d, c.act)}<span class="who">${[c.act === d.actual && T('你'), c.act === d.best && T('AI 首选')].filter(Boolean).join(' · ')}</span></span></td>
    <td><span class="meter c0"><i style="width:${c.p * 100}%"></i></span><span class="pct">${pct(c.p)}</span></td>
    ${set.raw ? `<td>${c.q.toFixed(2).replace('-', '−')}</td>` : ''}${calc ? `<td>${c.calc ? c.calc.xiangting || T('听牌') : ''}</td><td>${c.calc ? c.calc.accept : ''}</td>` : ''}${calc && d.riichi ? `<td>${c.calc ? danger(c.calc.danger) : ''}</td>` : ''}</tr>`;
  return `<div class="card" data-card="cand"><h3>${T('AI 怎么看这几个选择')}</h3><table class="cand"><thead><tr><th>${T('选择')}</th>
      <th data-tip="${T('{ai} 对每个选择的倾向。不是胜率，也不是得点。', { ai: esc(AIS()[0].name) })}">${T('倾向')}</th>${set.raw ? `<th data-tip="${T('{ai} 的原始输出，只能在同一手里互相比较。', { ai: esc(AIS()[0].name) })}">${T('原始评分')}</th>` : ''}
      ${calc ? `<th>${T('向听')}</th><th data-tip="${T('能让向听前进的牌，扣掉自己看得见的，还剩几枚。')}">${T('进张')}</th>` : ''}${calc && d.riichi ? `<th data-tip="${T('只看现物、筋和字牌枚数的简单估计，不含读牌。')}">${T('危险度')}</th>` : ''}</tr></thead>
    <tbody>${keep.map(row).join('')}</tbody></table>
    ${rest.length ? `<p class="note">${T('另有 {n} 个选择，倾向合计 {p}', { n: rest.length, p: esc(pct(rest.reduce((s, c) => s + c.p, 0))) })}</p>` : ''}${facts(d)}</div>`;
}

const aiLegend = () => `<div class="ai-legend">${AIS().map((a, k) => `<span>${dot(k)}${esc(a.name)}${k ? '' : ` <b>${T('主 AI')}</b>`}</span>`).join('')}</div>`;

/** 几个 AI 并排：每个选择一行，每个 AI 一根柱子。行取主 AI 的前五名、你选的、以及各 AI 的前三名 */
function candidateCardMulti(d) {
  const keep = d.candidates.filter((c, i) => i < 5 || c.act === d.actual || c.rank.some(r => r != null && r <= 3)), rest = d.candidates.filter(c => !keep.includes(c));
  const calc = d.candidates.some(c => c.calc), names = AIS().map(a => a.short);
  const raw = v => v == null ? '—' : v.toFixed(2).replace('-', '−');
  const row = c => `<tr><td><span>${actIn(d, c.act)}<span class="bests">${c.rank.map((r, k) => r === 1 ? dot(k, T('{ai} 首选', { ai: names[k] })) : '').join('')}</span><span class="who">${c.act === d.actual ? T('你') : ''}</span></span></td>
    <td><div class="multi">${c.by.map((p, k) => `<span class="c${k % 3}" title="${esc(`${names[k]}${T('：')}${p == null ? '—' : pct(p)}`)}"><span class="meter"><i style="width:${(p || 0) * 100}%"></i></span><span class="pct">${p == null ? '—' : pct(p)}</span></span>`).join('')}</div></td>
    ${set.raw ? `<td><span class="raws">${c.raw.map(v => `<span>${raw(v)}</span>`).join('')}</span></td>` : ''}${calc ? `<td>${c.calc ? c.calc.xiangting || T('听牌') : ''}</td><td>${c.calc ? c.calc.accept : ''}</td>` : ''}${calc && d.riichi ? `<td>${c.calc ? danger(c.calc.danger) : ''}</td>` : ''}</tr>`;
  return `<div class="card" data-card="cand"><h3>${T('AI 怎么看这几个选择')}</h3>${aiLegend()}<table class="cand many"><thead><tr><th>${T('选择')}</th>
      <th data-tip="${T('各 AI 的选择倾向：Mortal 由它的评分换算，Miai 是它直接给出的概率。不是胜率，也不是得点。')}">${T('倾向')}</th>${set.raw ? `<th data-tip="${three() ? T('各 AI 的原始输出（Hakugin 是 Q 值 ÷ 0.2，Miai 是 logit），只能在同一个 AI、同一手里互相比较。') : T('各 AI 的原始输出（Mortal 是 Q 值，Miai 是 logit），只能在同一个 AI、同一手里互相比较。')}">${T('原始评分')}</th>` : ''}
      ${calc ? `<th>${T('向听')}</th><th data-tip="${T('能让向听前进的牌，扣掉自己看得见的，还剩几枚。')}">${T('进张')}</th>` : ''}${calc && d.riichi ? `<th data-tip="${T('只看现物、筋和字牌枚数的简单估计，不含读牌。')}">${T('危险度')}</th>` : ''}</tr></thead>
    <tbody>${keep.map(row).join('')}</tbody></table>
    ${rest.length ? `<p class="note">${T('另有 {n} 个选择，主 AI 的倾向合计 {p}', { n: rest.length, p: esc(pct(rest.reduce((s, c) => s + c.p, 0))) })}</p>` : ''}${facts(d)}</div>`;
}

/** 切掉 p 和切掉 q 之后，向听、进张、危险度差在哪 */
function differ(d, p, q) {
  const of = t => d.candidates.find(c => c.act === t)?.calc, x = of(p), y = of(q);
  if (!x || !y) return {};
  const out = [x.xiangting === y.xiangting
    ? T('两种打法都是{x}，进张 {a} 枚对 {b} 枚', { x: spaced(shanten(x.xiangting)), a: x.accept, b: y.accept })
    : T('{x}后{m}，{y}后{n}', { x: say(p), m: spaced(shanten(x.xiangting)), y: say(q), n: spaced(shanten(y.xiangting)) })];
  if (d.riichi) out.push(T('危险度 {a} 对 {b}', { a: x.danger, b: y.danger }));
  return { x, y, out };
}
/** 只陈述算出来的差别；差别解释不了 AI 的选择时，直接说解释不了 */
function facts(d) {
  const { x, y, out } = differ(d, d.actual, d.best);
  if (d.actual === d.best || !out) return '';
  const explained = y.xiangting < x.xiangting || (y.xiangting === x.xiangting && y.accept > x.accept + 2) || (d.riichi && y.danger <= x.danger - 2);
  return `<p class="facts">${out.join(T('；'))}${T('。')}${explained || d.factors ? '' : T('这几项解释不了 AI 的选择，没有找到明确原因。')}</p>`;
}

// ---------- 要素表 ----------
const WHAT = {
  点数状况: () => three() ? T('三家点数如果相同') : T('四家点数如果相同'), 接近终局: () => T('如果还在本场风的第 1 局'), 自己是亲家: () => T('亲家如果是别人'), 立直家是亲家: () => T('立直的那家如果不是亲家'), 手里的宝牌: () => T('手里如果没有宝牌和赤 5'),
  自己拔的北: () => T('你如果没有拔北'), 立直家拔的北: () => T('立直的那家如果没有拔北'),
};
/** 合计那一行的说明 */
const noiseTip = n => three() ? T('原局面下两边的评分差。同一局面换成等价的牌重跑（比如 1 万和 9 万对调），数值约有 ±{n} 的波动（黑线）。', { n: n.toFixed(2) }) : T('原局面下两边的评分差。同一局面换花色重跑，数值约有 ±{n} 的波动（黑线）。', { n: n.toFixed(2) });
const what = name => WHAT[name] ? WHAT[name]() : /立直$/.test(name) ? T('{who}如果没有立直', { who: T(name.slice(0, 2)) }) : T('去掉这一项');
const sideSay = (d, s) => s.length === 1 ? sayIn(d, s[0]) : T('打 {tile}', { tile: s.map(label).join(T('、')) });
/** 两边的名字 [a, b]。只有别家立直、两边危险度差得多时才说“进攻 / 防守” */
function sideNames(d, f) {
  const a = sideSay(d, f.a), b = sideSay(d, f.b);
  if (!f.attack_defense) return [a, b];
  const hot = x => T('{side}（进攻）', { side: x }), cool = x => T('{side}（防守）', { side: x });
  return f.attack === 'b' ? [cool(a), hot(b)] : [hot(a), cool(b)];
}

// ---------- 自选两个选择做对比 ----------
// S.cmp[哪一手] = { a, b, f, error, busy }：使用者自选的两个选择和它们的要素表，正数支持 a。没有这一项就是默认的两边
const cmpOf = d => S.cmp[keyOf(d)];
/** 要素表的两种看法：默认把别家立直当作前提，只比较其余要素（有 f.riichi）；设置里关掉后，立直和别的要素一起比。后端两种都算好了，换着看不用重算 */
const lens = f => set.premise && f?.given ? { ...f, ...f.given } : f;
const factorsOf = d => lens(cmpOf(d) ? cmpOf(d).f : d.factors);
const rowName = f => f?.riichi ? T('含立直的局面') : T('局面本身');
const choices = d => d.candidates.filter(c => c.q != null);                   // 主 AI 认为能做的；按它的倾向排好了
const waiting = f => !f || f.pending || f.by?.some(x => x.state === 'pending');

/** 正在比较的两边 [左, 右]：左边是负数支持的 b，右边是正数支持的 a，和图的方向一致 */
function pairNow(d) {
  const c = cmpOf(d);
  if (c) return [[c.b], [c.a]];
  if (d.factors) return [d.factors.b, d.factors.a];
  const acts = choices(d).map(x => x.act), mine = acts.includes(d.actual) ? d.actual : acts[0];
  return [[mine], [[d.best, ...(d.ais || []).map(x => x.best), ...acts].find(x => x !== mine && acts.includes(x))]];      // 你选的，对 AI 的首选；一样时对别的 AI 的首选，再没有就对第二名
}

/** 换掉一边。选到了另一边那张，就两边对调 */
function setSide(d, side, x) {
  const one = s => s.length === 1 ? s[0] : choices(d).find(c => s.includes(c.act)).act;      // 默认的一边可能是好几张，留下 AI 最想打的那张
  let [b, a] = pairNow(d).map(one);
  if (side === 'a') { if (x === b) b = a; a = x; } else { if (x === a) a = b; b = x; }
  const f = d.factors;
  S.picking = null;
  if (f && f.a.length === 1 && f.b.length === 1 && f.a[0] === a && f.b[0] === b) delete S.cmp[keyOf(d)]; else S.cmp[keyOf(d)] = { a, b };
  renderDetail();
  $('detail').querySelector(`[data-side="${side}"]`)?.focus({ preventScroll: true });
}

/** 去要自选对比的结果。后台还没算好就隔一会儿再问；离开这一手就不问了，回来时接着问 */
async function follow(d) {
  const c = cmpOf(d), id = S.analysis.id, key = keyOf(d), live = () => S.analysis?.id === id && S.cmp[key] === c && isOpen(d.round, d.event) && !!$('detail');
  if (!c || c.busy || c.error || !waiting(c.f)) return;
  c.busy = true;
  try {
    while (live() && waiting(c.f)) {
      if (c.f) await wait(800);
      const was = sigOf({ factors: c.f });
      c.f = await api(`analyses/${id}/hands/${d.round}/${d.event}/compare/${c.a}/${c.b}`);
      if (live() && S.hand.d && sigOf({ factors: c.f }) !== was) renderDetail();
    }
  } catch (e) { c.error = e.message; if (live() && S.hand.d) renderDetail(); }
  c.busy = false;
}

/** “比较 ○ 和 ○”：点一边，下面展开这一手能做的全部选择 */
function pairRow(d) {
  const [b, a] = pairNow(d), names = AIS().map(x => x.short), open = S.picking?.side, now = open === 'a' ? a : b;
  const btn = (side, s) => `<button class="side-pick" data-side="${side}" aria-expanded="${open === side}" title="${T('点一下换成别的选择')}">${s.map(x => actIn(d, x)).join('')}</button>`;
  const one = c => {
    const p = c.by || [c.p];
    return `<button data-choose="${c.act}" aria-pressed="${now.includes(c.act)}" title="${esc(sayIn(d, c.act))}">${actIn(d, c.act)}<small>${p.map((x, k) => `<span title="${esc(names[k])}">${multi() ? dot(k) : ''}${x == null ? '—' : pct(x)}</span>`).join('')}</small>${c.act === d.actual ? `<em>${T('你')}</em>` : ''}</button>`;
  };
  return `<div class="pair"><span>${T('比较 {a} 和 {b}', { a: btn('b', b), b: btn('a', a) })}</span>${cmpOf(d) ? `<button class="link quiet" id="pair-reset">${T('恢复默认')}</button>` : ''}</div>
    ${open ? `<div class="picker" role="group" aria-label="${T('换成哪个选择')}">${choices(d).map(one).join('')}</div>` : ''}`;
}
function bindPair(d) {
  const el = $('detail');
  el.querySelectorAll('[data-side]').forEach(b => b.onclick = () => {
    S.picking = S.picking?.side === b.dataset.side ? null : { key: keyOf(d), side: b.dataset.side };
    renderDetail();
    $('detail').querySelector(`[data-side="${b.dataset.side}"]`)?.focus({ preventScroll: true });
  });
  el.querySelectorAll('[data-choose]').forEach(b => b.onclick = () => setSide(d, S.picking.side, b.dataset.choose));
  if ($('pair-reset')) $('pair-reset').onclick = () => { delete S.cmp[keyOf(d)]; S.picking = null; renderDetail(); };
  if ($('take-apart')) $('take-apart').onclick = () => { const [[b], [a]] = pairNow(d); S.cmp[keyOf(d)] = { a, b }; S.picking = null; renderDetail(); };
  if ($('retry')) $('retry').onclick = async () => {
    $('retry').disabled = true;
    try { await api(`analyses/${S.analysis.id}/hands/${d.round}/${d.event}/retry`, {}); } catch (e) { $('retry').insertAdjacentHTML('afterend', notice(e.message)); return; }
    const c = cmpOf(d);
    if (c) { delete c.f; renderDetail(); }
    d.stale = true;
    render();
    pollFactors();
  };
  follow(d);
}

/** 选到了 AI 几乎不考虑的选择：数值没那么可靠，要说出来 */
function coldNote(d, f) {
  if (!set.cold || !f.cold?.length) return '';
  const one = x => T('{ai} 几乎不考虑{side}（倾向不到 1%）', { ai: x.ais.map(k => esc(AIS()[k].short)).join(T('、')), side: sideSay(d, f[x.side]) });
  return `<p class="cold">${f.cold.map(one).join(T('；'))}${T('。')}${T('这类冷门选择的数值波动更大，也更容易有偏差，只能当参考。')}</p>`;
}
/** 平均下来不明显、单独去掉却明显的要素：图上看着没用，悬停的数字却变很多，要说清楚。几个 AI 并排时说的是主 AI */
function soloNote(f) {
  const list = set.solo ? f.items.filter(x => x.solo) : [];
  return list.length ? `<p class="cold">${list.map(x => T('{name}平均下来不明显，但其余不变、只去掉它，合计会从 {a} 变成 {b}', { name: `<b>${esc(T(x.name))}</b>`, a: signed(f.total), b: signed(f.total - x.single) })).join(T('；'))}${T('。')}${T('它起多大作用，要看别的要素在不在。')}</p>` : '';
}
/** 自选对比时，把两边的向听、进张、危险度写在图下面：它们没有单独拆成一项 */
function pairFacts(d, f) {
  const { out } = cmpOf(d) ? differ(d, f.b[0], f.a[0]) : {};
  return out ? `<p class="facts">${out.join(T('；'))}${T('。')}${T('向听和进张没有单独拆成一项，它们的作用都在“{row}”里。', { row: rowName(f) })}</p>` : '';
}
/** “下家立直”或“下家和对面的立直” */
const riichiOf = f => f.riichi.length === 1 ? esc(T(f.riichi[0].name)) : T('{who}的立直', { who: f.riichi.map(x => T(x.name.slice(0, 2))).join(T('和#并列')) });
/** 立直当作前提时的结论：有立直时这一手本身偏向哪边 → 其他要素往哪边推 → 合起来怎样 */
function premiseLead(d, f) {
  const [A, B] = sideNames(d, f), cls = v => Math.abs(v) < f.clear ? 0 : Math.sign(v), side = v => v > 0 ? A : B;
  const toward = v => !f.attack_defense ? sideSay(d, v > 0 ? f.a : f.b) : (v > 0) === (f.attack === 'a') ? T('进攻') : T('防守');
  const who = riichiOf(f), top = f.items.filter(x => x.clear), was = cls(f.base), now = cls(f.total);
  const named = i => ({ x: esc(T(top[i].name)), to: toward(top[i].value) });
  const own = !was ? T('面对{who}，这一手本身两边很接近。', { who }) : !top.length && was === now ? T('面对{who}，这一手本身就偏向<b>{side}</b>。', { who, side: side(was) }) : T('面对{who}，这一手本身偏向<b>{side}</b>。', { who, side: side(was) });
  if (!f.items.length) return own + T('没有别的能单独剥离的要素。');
  const rest = !top.length ? T('其他要素的影响都不明显。')
    : T('其他要素里影响最大的是<b>{x}</b>（支持{to}）', named(0)) + (top.length > 1 ? T('，其次是{x}（支持{to}）。', named(1)) : f.items.length > 1 ? T('，其余的都不明显。') : T('。'));
  const sum = !top.length && was === now ? '' : !now ? T('合起来两边很接近。') : was === now ? T('合起来仍然偏向<b>{side}</b>。', { side: side(now) }) : was ? T('合起来变成偏向<b>{side}</b>。', { side: side(now) }) : T('合起来偏向<b>{side}</b>。', { side: side(now) });
  return own + rest + sum;
}
/** 立直本身退成一句背景：没有它时会怎样。几家立直轻重悬殊时，点明主要是哪家 */
function premiseNote(f) {
  if (!f.riichi) return '';
  const [x, y] = [...f.riichi].sort((p, q) => Math.abs(q.single) - Math.abs(p.single)), who = riichiOf(f);
  const each = f.by && f.by.map((r, k) => r.without == null ? '' : `${esc(AIS()[k].short)} ${signed(r.without)}`).filter(Boolean).join(T('、'));
  return `<p class="note">${T('如果没有{who}，合计是 {v}。', { who, v: each || signed(f.without) })}${y && Math.abs(x.single) >= Math.max(f.clear, 2 * Math.abs(y.single)) ? T('影响主要来自{who}：只去掉它的立直，合计是 {v}。', { who: T(x.name.slice(0, 2)), v: signed(f.total - x.single) }) : ''}</p>`;
}
/** 这张牌的危险：改成立直家的现物再跑，合计会变成多少。只算主 AI。不进要素表，不然它也会几乎总排第一 */
function safeNote(d, f) {
  const x = f.safe;
  if (!set.safe || !x || x === 'pending') return '';
  const way = f.attack === 'a' ? 1 : -1, was = f.total * way, now = x.total * way, tile = esc(label(x.tile)), who = x.who.map(w => T(w)).join(T('和#并列'));
  const said = Math.abs(now - was) < f.clear ? T('几乎不变，危险不是这一手的重点。')
    : now < was ? T('它安全了反而更不想打，说明危险不是原因。')
    : was >= f.clear ? T('危险让 AI 没那么想打它，但没有改变结论。')
    : now >= f.clear ? was <= -f.clear ? T('那样就反过来偏向打它：不打它，关键是危险。') : T('那样就明显偏向打它：两边接近，是因为它危险。')
    : was <= -f.clear && now > -f.clear ? T('那样两边就差不多了：不打它，主要是因为危险。')      // 差距至少缩小了一半
    : T('还是不偏向打它：不只是危险的问题。');
  return `<p class="facts">${multi() ? `${dot(0)}${esc(AIS()[0].short)}${T('：')}` : ''}${T('{tile}如果是{who}的现物，合计会从 {a} 变成 {b}。', { tile, who, a: signed(f.total), b: `<b>${signed(x.total)}</b>` })}${said}</p>`;
}
/** 导入时没算过的（自选的两边、以前的记录）现在去要，到了再补上那一句 */
async function askSafe(d) {
  const raw = cmpOf(d) ? cmpOf(d).f : d.factors, id = S.analysis.id, c = cmpOf(d);
  if (!set.safe || raw?.safe !== 'pending' || raw.asking) return;
  raw.asking = true;
  try { raw.safe = (await api(`analyses/${id}/hands/${d.round}/${d.event}/safe${c ? `/${c.a}/${c.b}` : ''}`)).safe; } catch { raw.safe = null; }     // 原因在过程记录里；只是少一句说明
  if (raw.safe && S.analysis?.id === id && isOpen(d.round, d.event) && S.hand.d === d && $('detail')) renderDetail();
}
const NOTHING = () => T('这一手没有能单独剥离的要素（没有人立直、点数差别不大、手里没有宝牌……），只看得到两边合起来差多少。');

/** 攻防难局直接有表；别的手先给一行“比较 ○ 和 ○”，点了才算 */
function factorCard(d) {
  const c = cmpOf(d), f = factorsOf(d);
  if (!f && !c && (!set.compare || choices(d).length < 2)) return '';
  const pending = t => `<p class="pending"><i></i>${t}</p>`, ai = { ai: esc(AIS()[0].name) }, again = `<p><button class="ghost outlined" id="retry">${T('再算一次')}</button></p>`;
  const body = c?.error ? notice(c.error)
    : !f ? c ? pending(T('正在拆解这两个选择')) : `<p class="lead">${T('看看立直、点数、亲家、宝牌这些要素，在这两个选择之间各起了多大作用。')}</p><button class="ghost outlined" id="take-apart">${T('拆解这两个选择')}</button>`
    : f.pending ? pending(T('{ai} 的要素表正在计算，这一手已排到最前。', ai))
    : f.gone ? `<p class="note">${T('这一手的要素表当时没有算完，现在又找不到那个 AI（{ai}），所以没有结果。', ai)}</p>`
    : f.failed ? `<p class="note">${T('这一手的要素表没有算成，原因在“查看过程”里。别的手不受影响。')}</p>${again}`
    : (f.by ? factorMulti(d, f) : factorOne(d, f)) + (f.by?.some(x => x.state === 'failed') ? again : '') + soloNote(f) + coldNote(d, f) + pairFacts(d, f);
  const share = set.share !== false, seg = f?.by && f.items.length ? `<span class="seg" role="group"><button data-share="1" aria-pressed="${share}">${T('占比')}</button><button data-share="0" aria-pressed="${!share}">${T('数值')}</button></span>` : '';
  return `<div class="card" data-card="factor"><h3>${T('各项要素起了多大作用')}${seg}</h3>${pairRow(d)}${body}</div>`;
}

const baseTip = f => f.riichi ? T('立直留着，把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河、巡目、立直等没有单独拆开的部分。') : T('把下面的要素全部去掉之后剩下的倾向，包括手牌、牌河、巡目等没有单独拆开的部分。');
function factorOne(d, f) {
  const scale = 1.04 * Math.max(f.clear * 2, Math.abs(f.base), Math.abs(f.total), ...f.items.map(x => Math.abs(x.value)));
  const w = v => Math.abs(v) / scale * 50;
  const [A, B] = sideNames(d, f);
  const row = (name, v, tip, cls = '', noise = 0) => `<div class="bar-row ${cls}" tabindex="0" data-tip="${esc(tip)}"><span class="name">${esc(name)}</span>
    <span class="plot" style="--band-w:${w(f.clear)}%"><i class="bar ${v < 0 ? 'neg' : ''}" style="width:${w(v)}%"></i>${noise ? `<i class="err" style="left:${50 + (v - noise) / scale * 50}%;width:${w(noise * 2)}%"></i>` : ''}</span><span class="val">${signed(v)}</span></div>`;
  const tipOf = x => T('{what}，其余不变：合计从 {a} 变成 {b}。图上的 {v} 是把各种组合都试过后的平均影响。', { what: what(x.name), a: signed(f.total), b: signed(f.total - x.single), v: signed(x.value) }) + (x.clear ? '' : T('小于 0.5，影响不明显。'));
  const top = f.items.filter(x => x.clear).map(x => esc(T(x.name)));
  const lead = Math.abs(f.total) < f.clear ? T('两边很接近。') : T('合起来偏向<b>{side}</b>。', { side: f.total > 0 ? A : B });
  const why = top.length > 1 ? T('影响最大的是<b>{x}</b>，其次是{y}。', { x: top[0], y: top[1] }) : top.length && f.items.length > 1 ? T('影响最大的是<b>{x}</b>，其余的影响都不明显。', { x: top[0] }) : top.length ? T('影响最大的是<b>{x}</b>。', { x: top[0] }) : f.items.length ? T('拆出来的要素影响都不明显。') : NOTHING();
  return `<p class="lead">${f.riichi ? premiseLead(d, f) : lead + why}</p>${safeNote(d, f)}
    <div class="bars"><div class="axis"><span></span><span class="ends"><span><i></i>${T('支持{side}', { side: B })}</span><span>${T('支持{side}', { side: A })}<i class="pos"></i></span></span><span></span></div>
    ${row(rowName(f), f.base, baseTip(f))}
    ${f.items.map(x => row(T(x.name), x.value, tipOf(x), x.clear ? '' : 'faint')).join('')}
    ${row(T('合计'), f.total, noiseTip(f.noise), 'sum', f.noise)}</div>
    ${premiseNote(f)}<p class="note">${T('灰带以内（±0.5）影响不明显。各项会互相影响，所以不写成百分比。')}</p>
    ${set.combos ? `<details open><summary>${T('全部 {n} 种组合的重跑结果', { n: f.combos.length })}</summary><div class="combos"><table>${f.combos.map(c => `<tr><td>${c.removed.length ? T('去掉{names}', { names: c.removed.map(x => esc(T(x))).join(T('、')) }) : T('原局面')}</td><td>${signed(c.value)}</td></tr>`).join('')}</table></div></details>` : ''}`;
}

/** 几个 AI 并排的要素表。默认比较的两边由主 AI 定，使用者可以换；默认按占比画，因为各 AI 的数值尺度不同 */
function factorMulti(d, f) {
  const by = f.by, share = set.share !== false && f.items.length > 0, ok = by.map(x => x.state === 'ready');
  const [A, B] = sideNames(d, f);
  const rows = [['', rowName(f), baseTip(f)], ...f.items.map(x => [x.name, T(x.name), what(x.name)])];
  const raw = (x, key) => key ? x.items[key] : x.base;
  const sum = x => Math.abs(x.base) + Object.values(x.items).reduce((s, v) => s + Math.abs(v), 0) || 1;
  const show = (x, key) => share ? raw(x, key) / sum(x) : raw(x, key);
  const fmt = v => share ? (v < 0 ? '−' : '+') + Math.round(Math.abs(v) * 100) + '%' : signed(v);
  const scale = 1.04 * Math.max(share ? .2 : f.clear * 2, ...by.flatMap((x, k) => !ok[k] ? [] : [...rows.map(([key]) => Math.abs(show(x, key))), ...(share ? [] : [Math.abs(x.total) + x.noise])]));
  const w = v => Math.abs(v) / scale * 50;
  const lane = (k, v, faint, noise = 0) => `<span class="lane c${k % 3}"><i class="bar ${v < 0 ? 'neg' : ''} ${faint ? 'faint' : ''}" style="width:${w(v)}%"></i>${noise ? `<i class="err" style="left:${50 + (v - noise) / scale * 50}%;width:${w(noise * 2)}%"></i>` : ''}</span>`;
  const gone = k => by[k].state === 'pending' ? '…' : '—';
  const row = ([key, name, tip]) => {
    const lines = by.map((x, k) => `${x.name}${T('：')}${ok[k] ? fmt(show(x, key)) + (share ? `（${signed(raw(x, key))}）` : '') : gone(k)}`);
    return `<div class="bar-row many ${by.every((x, k) => !ok[k] || Math.abs(raw(x, key)) < f.clear) ? 'faint' : ''}" tabindex="0" data-tip="${esc(tip + '\n' + lines.join('\n'))}"><span class="name">${esc(name)}</span>
      <span class="plot many" style="--band-w:${share ? 0 : w(f.clear)}%">${by.map((x, k) => ok[k] ? lane(k, show(x, key), Math.abs(raw(x, key)) < f.clear) : '<span class="lane"></span>').join('')}</span>
      <span class="vals">${by.map((x, k) => `<span class="${ok[k] && Math.abs(raw(x, key)) < f.clear ? 'faint' : ''}">${ok[k] ? fmt(show(x, key)) : gone(k)}</span>`).join('')}</span></div>`;
  };
  const total = share ? '' : `<div class="bar-row many sum" tabindex="0" data-tip="${esc(noiseTip(f.noise))}"><span class="name">${T('合计')}</span>
      <span class="plot many" style="--band-w:${w(f.clear)}%">${by.map((x, k) => ok[k] ? lane(k, x.total, false, x.noise) : '<span class="lane"></span>').join('')}</span>
      <span class="vals">${by.map((x, k) => `<span>${ok[k] ? signed(x.total) : gone(k)}</span>`).join('')}</span></div>`;
  const line = (x, k) => {
    const name = `${dot(k)}<b>${esc(AIS()[k].short)}</b>`;
    if (x.state === 'pending') return `<span>${name}<span class="pending"><i></i>${T('还在计算')}</span></span>`;
    if (x.state === 'gone') return `<span>${name}${T('当时没有算完，现在又找不到这个 AI。')}</span>`;
    if (x.state === 'failed') return `<span>${name}${T('没有算成，原因在“查看过程”里')}${T('。')}</span>`;
    if (x.state === 'none') return `<span>${name}${T('剥离要素后，它已经不能做要比较的动作，没有这张表。')}</span>`;
    const top = Object.entries(x.items).filter(([, v]) => Math.abs(v) >= f.clear).sort((p, q) => Math.abs(q[1]) - Math.abs(p[1]));
    const lean = Math.abs(x.total) < f.clear ? T('两边很接近') : T('偏向<b>{side}</b>', { side: x.total > 0 ? A : B });
    const nth = i => esc(T(top[i][0]));
    const why = f.riichi ? top.length > 1 ? T('，其他要素里影响最大的是{x}，其次是{y}', { x: nth(0), y: nth(1) }) : top.length ? T('，其他要素里影响最大的是{x}', { x: nth(0) }) : f.items.length ? T('，其他要素的影响都不明显') : ''
      : top.length > 1 ? T('，影响最大的是{x}，其次是{y}', { x: nth(0), y: nth(1) }) : top.length && Object.keys(x.items).length > 1 ? T('，影响最大的是{x}，其余的影响都不明显', { x: nth(0) }) : top.length ? T('，影响最大的是{x}', { x: nth(0) }) : f.items.length ? T('，拆出来的要素影响都不明显') : '';
    const other = x.prefers === 'other' ? T('（它首选 {tile}，不在这两边里）', { tile: esc(sayIn(d, x.best)) }) : '';
    return `<span>${name}${lean}<span class="num quiet">${signed(x.total)}</span>${why}${other}${T('。')}</span>`;
  };
  return `<div class="agree">${by.map(line).join('')}</div>${f.items.length ? '' : `<p class="lead">${f.riichi ? T('没有别的能单独剥离的要素。') : NOTHING()}</p>`}${safeNote(d, f)}
    <div class="bars"><div class="axis"><span></span><span class="ends"><span>‹ ${T('支持{side}', { side: B })}</span><span>${T('支持{side}', { side: A })} ›</span></span><span></span></div>
    ${rows.map(row).join('')}${total}</div>
    ${premiseNote(f)}
    <p class="note">${share ? T('占比 = 这一项 ÷ 这个 AI 各项（含“{row}”）绝对值之和。各 AI 的数值尺度不同（Miai、Akochan 的倾向更极端），按占比才好并排比较。淡色表示小于 0.5，影响不明显；各项会互相影响，这些都是把各种组合试过后的平均。', { row: rowName(f) }) : T('数值是两边倾向的对数比，几个 AI 的单位相同：+1 表示两边的倾向相差约 2.7 倍。灰带以内（±0.5）影响不明显。')}</p>
    ${set.combos ? `<details open><summary>${T('全部 {n} 种组合的重跑结果（主 AI）', { n: f.combos.length })}</summary><div class="combos"><table>${f.combos.map(c => `<tr><td>${c.removed.length ? T('去掉{names}', { names: c.removed.map(x => esc(T(x))).join(T('、')) }) : T('原局面')}</td><td>${signed(c.value)}</td></tr>`).join('')}</table></div></details>` : ''}`;
}

// ---------- 检验理由（LLM） ----------
const VERDICT = { 支持: ['理由成立', 'yes'], 部分支持: ['部分成立', 'yes'], 不支持: ['理由不成立', 'no'], 看不出来: ['看不出来#标签', ''] };
const draft = {};                                                         // 每一手写到一半的话，切换时不丢

function answerHtml(x) {
  const note = t => t.error ? esc(t.error) : t.relation === '符合' ? T('符合你的理由') : t.relation === '相反' ? T('和你的理由相反') : !t.relation && t.clear ? T('变化明显') : T('影响不明显');
  const side = k => k === '不明显' ? T('影响不明显') : T('移向{side}', { side: k === 'A' ? x.a : x.b });
  const guess = g => g.方向 === '不明显' ? side(g.方向) : T('{way}，幅度{size}', { way: side(g.方向), size: T(g.大小 + '#幅度') });
  const tip = t => t.error ? T('改出来的牌谱不合法，没有重跑。') : T('重跑前 LLM 猜：{guess}。结果：{ok}。正数支持{a}，负数支持{b}。', { guess: guess(t.guess), ok: T(t.guess_ok), a: x.a, b: x.b });
  const [name, tone] = VERDICT[x.verdict] || [];
  return `<article class="answer">${x.question ? `<p class="q">${esc(x.question)}</p>` : ''}
    <p class="said">${name ? `<span class="tag ${tone}">${T(name)}</span> ` : ''}${esc(x.text.replace(/(?<![\w.])-(?=\d)/g, '−'))}</p>
    ${x.tests.length ? `<ul class="tests">${x.tests.map(t => `<li tabindex="0" data-tip="${esc(tip(t))}"><span>${esc(t.name)}</span><span class="num">${t.error ? '' : `${signed(t.base)} → ${signed(t.total)}`}</span><span class="${t.clear ? '' : 'weak'}">${note(t)}</span></li>`).join('')}</ul>` : ''}
    ${x.untestable ? `<p class="note">${T('没法靠重跑检验：{x}', { x: esc(x.untestable) })}</p>` : ''}
    ${x.by === '程序' ? `<p class="note">${x.warning ? `${esc(x.warning)} ` : T('LLM 的说法几次都没通过检查。')}${T('上面这段由程序直接按数值写成。')}</p>` : ''}
    <p class="note">${T('{n} 次调用', { n: x.calls })} · ${T(x.estimated ? '约 {n} token' : '{n} token', { n: x.tokens.toLocaleString() })} · ${T('{n} 秒', { n: x.seconds })}${x.blocked && x.by === 'LLM' ? ' · ' + T('拦下过 {n} 次不合格的说法', { n: x.blocked }) : ''} · <button class="link quiet" data-trace>${T('查看过程')}</button></p></article>`;
}

function askCard(d) {
  if (d.after_reach) return '';
  if (factorsOf(d)?.pending || (cmpOf(d) && !cmpOf(d).f && !cmpOf(d).error)) return `<div class="card" data-card="ask"><h3>${T('检验你的理由')}</h3><p class="note">${T('这一手的要素表还在计算，算完再提问。')}</p></div>`;
  const here = S.job && isOpen(S.job.round, S.job.event), hint = d.actual === d.best ? T('写下理由，或者问“如果……会怎样”') : T('你当时为什么{say}？写下理由，或者问“如果……会怎样”', { say: say(d.actual) });
  const body = !S.llm ? '' : !S.llm.ready
    ? `<p class="lead">${T('写一句当时为什么这么打，看看这个理由在这一手里值多少。要先填自己的 LLM 接口。')}</p><button class="ghost outlined" id="to-settings">${T('设置 LLM 接口')}</button>`
    : `<form id="ask"><textarea name="text" rows="2" maxlength="500" aria-label="${T('你的理由或问题')}" placeholder="${hint}">${esc(draft[`${d.round},${d.event}`] || '')}</textarea>
        <div class="edit-row"><button class="primary" ${S.job ? 'disabled' : ''}>${T('检验')}</button><button type="button" class="ghost" id="just-explain" ${S.job ? 'disabled' : ''}>${T('直接讲解这一手')}</button>
        <span class="quiet">${S.job && !here ? T('另一手的问题还在回答') : ''}</span></div></form>
      ${here ? `<div class="working" role="status"><i></i><span id="stage">${esc(S.job.stage)}</span><button class="link quiet" id="watch">${T('看它在想什么')}</button><button class="link quiet" id="stop">${T('停止')}</button></div>` : ''}<div id="ask-error"></div>`;
  const only = multi() && S.llm?.ready ? `<p class="note">${T('LLM 只用主 AI（{ai}）的数值检验和讲解。', { ai: esc(AIS()[0].name) })}</p>` : '';
  const mine = cmpOf(d)?.f && S.llm?.ready ? `<p class="note">${T('提问和讲解会按你自选的两边来：{a} 和 {b}。', { a: esc(sayIn(d, cmpOf(d).b)), b: esc(sayIn(d, cmpOf(d).a)) })}</p>` : '';
  return `<div class="card" data-card="ask"><h3>${T('检验你的理由')}</h3>${body}${mine}${only}${[...d.answers].reverse().map(answerHtml).join('')}</div>`;
}

function bindAsk(d) {
  if ($('to-settings')) $('to-settings').onclick = () => showSettings('llm');
  if ($('watch')) { $('watch').onclick = showTrace; $('stop').onclick = () => S.job && api(`jobs/${S.job.id}/cancel`, {}); }
  main.querySelectorAll('[data-trace]').forEach(b => b.onclick = showTrace);
  const form = $('ask');
  if (!form) return;
  const box = form.elements.text;
  box.oninput = () => { draft[`${d.round},${d.event}`] = box.value; };
  box.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } };
  form.onsubmit = e => { e.preventDefault(); if (!S.job) ask(d, 'ask', box.value); };
  $('just-explain').onclick = () => ask(d, 'explain', '');
}

async function ask(d, mode, text) {
  const id = S.analysis.id, fail = m => { if (isOpen(d.round, d.event) && $('ask-error')) $('ask-error').innerHTML = notice(m); };
  let j;
  try {
    j = S.job = await api(`analyses/${id}/ask`, { round: d.round, event: d.event, text, mode, given: !!set.premise, ...(cmpOf(d)?.f ? { a: cmpOf(d).a, b: cmpOf(d).b } : {}) });
    renderDetail();
    while (j.state === 'running') {
      await wait(500);
      j = await api('jobs/' + j.id);
      if (S.job) S.job = j;
      if ($('stage') && isOpen(j.round, j.event)) $('stage').textContent = j.stage;
    }
  } catch (e) { S.job = null; if (S.hand?.d && S.analysis?.id === id) renderDetail(); return fail(e.message); }
  S.job = null;
  if (S.analysis?.id !== id) return;
  if (j.state === 'done' && mode === 'ask') delete draft[`${d.round},${d.event}`];
  if (j.state === 'done' && isOpen(d.round, d.event) && S.hand.d) S.hand.d.answers = [...S.hand.d.answers, j.answer];
  if (S.hand?.d) renderDetail();
  if (j.state !== 'done') fail(j.error);
}

// ---------- 手动改条件重跑（高级，默认关闭） ----------
const pick = (name, xs, show = x => x, chosen) => `<select name="${name}">${xs.map(x => `<option value="${x}"${x === chosen ? ' selected' : ''}>${show(x)}</option>`).join('')}</select>`;
const swappable = () => three() ? TILES.filter(t => !/^([2-8]m|5mr)$/.test(t)) : TILES;                        // 三人麻将没有 2～8 万
const flatName = () => three() ? T('三家点数拉平') : T('四家点数拉平');
// 每种改动：[名称, 参数控件, 从控件取参数, 写成一句话]
const OPS = {
  unriichi: [() => T('去掉某家立直'), d => pick('who', d.table.seats.filter((s, i) => i && s.riichi).map(s => s.rel), x => T(x)), v => ({ who: v('who') }), e => T('去掉{who}立直', { who: T(e.who) })],
  flat_scores: [flatName, () => '', () => ({}), flatName],
  round_start: [() => T('挪到本场风第 1 局'), () => '', () => ({}), () => T('挪到本场风第 1 局')],
  scores: [() => T('改各家点数'), d => d.table.startScores.map((s, i) => `<label>${T(d.table.seats[i].rel)} <input type="number" step="100" name="s${i}" value="${s}"></label>`).join(''), v => ({ values: S.hand.d.table.seats.map((_, i) => +v('s' + i)) }), e => T('开局点数改成 {values}', { values: e.values.join(' / ') })],
  hand: [() => T('换手里一张牌'), d => `${pick('from', [...new Set([...d.table.hand, d.table.drawn].filter(Boolean))], label)} ${T('换成')} ${pick('to', swappable(), label)}`, v => ({ from: v('from'), to: v('to') }), e => T('手里的 {a} 换成 {b}', { a: label(e.from), b: label(e.to) })],
  river: [() => T('换牌河里一张牌'), d => `${pick('at', d.table.seats.flatMap((s, i) => i ? s.river.map((x, n) => `${s.rel}|${n}|${x.t}`) : []), x => { const [r, n, t] = x.split('|'); return T('{who}第 {n} 张 {tile}', { who: T(r), n: +n + 1, tile: label(t) }); })} ${T('换成')} ${pick('to', swappable(), label)}`, v => ({ who: v('at').split('|')[0], index: +v('at').split('|')[1], to: v('to') }), e => T('{who}牌河第 {n} 张换成 {tile}', { who: T(e.who), n: e.index + 1, tile: label(e.to) })],
  dora: [() => T('换宝牌指示牌'), () => `${T('指示牌改成')} ${pick('indicator', swappable(), label)}`, v => ({ indicator: v('indicator') }), e => T('宝牌指示牌换成 {tile}', { tile: label(e.indicator) })],
  kita: [() => T('改拔北的次数'), d => `${pick('who', d.table.seats.map(s => s.rel), x => T(x))} ${pick('count', [0, 1, 2, 3, 4])}`, v => ({ who: v('who'), count: +v('count') }), e => T('{who}拔北改成 {n} 次', { who: T(e.who), n: e.count })],
};

function manualCard(d) {
  const box = $('manual'), edits = [], acts = choices(d).map(c => c.act);
  if (d.after_reach || acts.length < 2) { box.innerHTML = `<h3>${T('改条件重跑')}</h3><p class="note">${T('这一手不支持。')}</p>`; return; }
  const ops = Object.keys(OPS).filter(k => k === 'unriichi' ? d.table.seats.some((s, i) => i && s.riichi) : k !== 'kita' || three());
  box.innerHTML = `<h3>${T('改条件重跑')}</h3><p class="lead">${T('改动一部分条件，看 AI 的倾向怎么变。')}</p><form class="edit-form">
    <div class="edit-row">${T('比较 {a} 和 {b}', { a: pick('a', acts, x => sayIn(d, x), cmpOf(d)?.b || d.actual), b: pick('b', acts, x => sayIn(d, x), cmpOf(d)?.a || (d.actual !== d.best ? d.best : acts.find(x => x !== d.actual))) })}</div>
    <div class="edit-row">${pick('op', ops, k => OPS[k][0]())}<span class="edit-row" id="args"></span><button type="button" class="ghost" id="add">${T('加入改动')}</button></div>
    <div id="edits"></div><div><button class="primary" id="go" disabled>${T('重跑')}</button></div></form><div id="result" aria-live="polite"></div>`;
  const form = box.querySelector('form'), val = n => form.elements[n].value, text = e => OPS[e.op][3](e);
  const showArgs = () => { $('args').innerHTML = OPS[val('op')][1](d); };
  const showEdits = () => {
    $('edits').innerHTML = edits.map((e, i) => `<div class="edit-row">· ${text(e)} <button type="button" class="link quiet" data-del="${i}">${T('删掉')}</button></div>`).join('');
    $('edits').querySelectorAll('[data-del]').forEach(b => b.onclick = () => { edits.splice(+b.dataset.del, 1); showEdits(); });
    $('go').disabled = !edits.length;
  };
  const report = html => $('result').insertAdjacentHTML('afterbegin', `<div class="result">${html}</div>`);
  form.elements.op.onchange = showArgs;
  showArgs();
  $('add').onclick = () => { edits.push({ op: val('op'), ...OPS[val('op')][2](val) }); showEdits(); };
  form.onsubmit = async ev => {
    ev.preventDefault();
    $('go').disabled = true;
    const a = val('a'), b = val('b'), name = edits.map(text).join(T('，'));
    const lean = v => Math.abs(v) < .5 ? T('两边接近') : T('偏向{side}', { side: sayIn(d, v > 0 ? a : b) });
    try {
      const r = await api(`analyses/${S.analysis.id}/whatif`, { round: d.round, event: d.event, a: [a], b: [b], cases: [{ name, edits }] }), c = r.cases[0];
      report(`${esc(name)}${T('：')}${c.error ? esc(c.error) : `${signed(r.base)} → <b>${signed(c.total)}</b>${T('，')}${lean(c.total)}${T('。')}${Math.abs(c.change) < .5 ? T('变化不明显。') : ''}`}`);
    } catch (e) { report(esc(e.message)); }
    if ($('go')) $('go').disabled = !edits.length;
  };
}

// ---------- 抽屉：过程记录 ----------
let opener;
function drawer(title, html, wide) {
  if ($('drawer').hidden) opener = document.activeElement;
  $('drawer').className = 'drawer' + (wide ? ' wide' : '');
  $('drawer').innerHTML = `<div class="head"><h2>${title}</h2><button class="ghost" id="close">${T('关闭')}</button></div>${html}`;
  $('drawer').setAttribute('aria-label', title);
  $('drawer').hidden = $('scrim').hidden = false;
  $('close').onclick = closeDrawer;
  $('close').focus();
}
function closeDrawer() { $('drawer').hidden = $('scrim').hidden = true; opener?.focus(); }
$('scrim').onclick = closeDrawer;
addEventListener('keydown', e => { if (e.key === 'Escape' && !$('drawer').hidden) closeDrawer(); });

/** 过程记录。正在回答时每秒刷新，展开的项目保持展开 */
async function showTrace() {
  const basic = new Set(['步骤', '时间', '说明', '耗时秒', '用量']), opened = new Set(), closed = new Set();
  const block = (i, k, v, live) => {
    if (typeof v === 'string' && v.length < 60 && !v.includes('\n') && !k.startsWith('LLM')) return `<p class="kv"><span>${esc(T(k))}</span>${esc(v)}</p>`;
    const id = `${i}|${k}`, show = opened.has(id) || (((live && k === 'LLM 的思考') || k === '假设和预测') && !closed.has(id));
    return `<details data-id="${esc(id)}"${show ? ' open' : ''}><summary>${esc(T(k))}</summary><pre>${esc(typeof v === 'string' ? v : JSON.stringify(v, null, 2))}</pre></details>`;
  };
  const step = (x, i) => {
    const live = x.时间 && x.耗时秒 === undefined, side = [x.时间, live ? T('进行中') : !!x.耗时秒 && T('{n} 秒', { n: x.耗时秒 }), x.用量].filter(Boolean).join(' · ');
    const why = Array.isArray(x.原因) ? x.原因.join(T('；')) : x.原因;
    return `<div class="step"><div class="t"><b>${esc(x.步骤)}</b><span>${esc(side)}</span></div>${x.说明 || why ? `<p>${esc(x.说明 || why)}</p>` : ''}
      ${Object.entries(x).filter(([k]) => !basic.has(k) && k !== '原因').map(([k, v]) => block(i, k, v, live)).join('')}</div>`;
  };
  let html = '';
  const draw = async () => {
    const { trace } = await api(`analyses/${S.analysis.id}/trace`), next = trace.map(step).join('');
    if (!$('steps') || next === html) return;
    html = $('steps').innerHTML = next;
    $('steps').querySelectorAll('details').forEach(e => e.ontoggle = () => { (e.open ? opened : closed).add(e.dataset.id); (e.open ? closed : opened).delete(e.dataset.id); html = ''; });
  };
  drawer(T('分析过程'), `<p class="quiet">${T('这份牌谱从导入到现在，程序和 LLM 做过的每一步，包括被拦下的说法。')}</p>
    <p style="margin:6px 0 12px"><a href="/api/analyses/${S.analysis.id}/trace/export?lang=${lang()}" download>${T('导出为文件')}</a></p><div id="steps"></div>`, true);
  try {
    await draw();
    if (S.job) $('steps').lastElementChild?.scrollIntoView();
    while (S.job && $('steps') && !$('drawer').hidden) { await wait(1000); await draw(); }
  } catch (e) { if ($('steps')) $('steps').insertAdjacentHTML('beforeend', notice(e.message)); }
}

// ---------- 设置：独立的一页，左边分类 ----------
// 打开时盖住主界面，回去时还在原来的那一步。每一类第一次点开时才画，之后留着，写到一半的内容切换分类不会丢
const TABS = {
  ai: [() => T('日麻 AI'), el => { el.innerHTML = `<div id="ai-sec"><div class="busy small" role="status"><i></i></div></div>`; renderAis($('ai-sec')); }],
  llm: [() => T('LLM 接口'), llmPane],
  board: [() => T('牌桌与手牌'), boardPane],
  marks: [() => T('失误、对比与时间轴'), el => {
    el.innerHTML = `<h3>${T('哪些算明显失误')}</h3>${num('best', T('AI 首选的倾向高于'), T('越高，留下的失误越有把握'))}${num('actual', T('你那张的倾向低于'), T('越低，留下的失误越严重'))}
      <h3>${T('打开牌谱时')}</h3>${check('top', T('列出先看哪几手'), T('停在不用你选择的一步时，右边列出和 AI 差得最多的三手，点一下跳过去'))}
      <h3>${T('要素表')}</h3>${check('premise', T('把别家立直当作前提'), T('有人立直时，先看这一手本身偏向哪边，再比较点数、宝牌、亲家等哪个影响大。关掉后立直也放在一起比，那样它几乎总排第一'))}${check('safe', T('这张牌的危险起了多大作用'), T('把危险的那张改成立直家的现物再算一次，看拦住它的是不是危险'))}
      <h3>${T('自选两个选择做对比')}</h3>${check('compare', T('每一手都能对比'), T('没有自动拆解的手，右边也多一张卡片，选好两边再拆解。关掉后只有自动拆解过的手能换着比'))}${check('cold', T('冷门选择的提醒'), T('选了 AI 几乎不考虑的牌（倾向不到 1%）时，说明数值没那么可靠'))}${check('solo', T('“单独去掉时明显”的说明'), T('有的要素平均影响不明显，单独去掉它时变化却很大。遇到时在图下面说明'))}
      <h3>${T('东风战')}</h3>${check('east', T('东风战的提醒'), T('除了 Miai，AI 都把对局当成半庄。分析东风战时说明哪里不准'))}
      <h3>${T('时间轴')}</h3>${check('timeline', T('显示时间轴'), T('每一次选择的位置，点一下跳过去'))}${check('hardMark', T('标出攻防难局'), T('用底色标出，连续的几手连成一片'))}${check('splitMark', T('标出 AI 之间意见不一'), T('短线画成空心。同时用两个以上 AI 时才有'))}`;
  }],
  layout: [() => T('界面布局'), layoutPane],
  keys: [() => T('快捷键与鼠标'), keysPane],
  history: [() => T('牌谱记录'), async el => {
    el.innerHTML = `${check('remember', T('记住分析过的牌谱'), T('以后可以从主页回看，不用重新分析。关掉后不再存新的，已经存下的还在'))}<div id="past-info"></div>`;
    try {
      const x = await api('history');
      $('past-info').innerHTML = `<p class="note">${T('现在存了 {n} 份，共 {m} MB，放在 {dir}。里面有牌谱原文（含昵称）、分析结果和 LLM 的回答，只存在这台电脑上。', { n: x.items.length, m: x.mb, dir: `<code>${esc(x.dir)}</code>` })}</p>
        ${x.items.length ? `<p class="edit-row"><button class="ghost outlined" id="past-clear">${T('删除全部记录')}</button></p>` : ''}`;
      if ($('past-clear')) sure($('past-clear'), async () => {
        const open = S.analysis?.id;
        try {
          await api('history/clear', {});
          if (open && x.items.some(i => i.id === open)) { S.view = () => welcome(); S.view(); }       // 正在看的这份也删掉了
          TABS.history[1](el);
        } catch (e) { el.insertAdjacentHTML('beforeend', notice(e.message)); }
      });
    } catch (e) { if ($('past-info')) $('past-info').innerHTML = notice(e.message); }
  }],
  more: [() => T('高级'), el => {
    el.innerHTML = `${check('raw', T('显示原始评分'), T('AI 输出的原始数值，只能在同一个 AI、同一手里互相比较'))}${check('combos', T('显示全部组合的重跑结果'), T('要素表背后的每一次重跑'))}${check('manual', T('改条件重跑'), T('不经过 LLM，自己改立直、点数、手牌或牌河'))}
      <p class="edit-row"><button class="ghost outlined" id="reset">${T('显示设置恢复默认')}</button></p><p class="note">${T('恢复的是“牌桌与手牌”“失误、对比与时间轴”“快捷键与鼠标”“高级”里的全部内容，以及按钮大小。AI、LLM 接口、牌谱记录和拖出来的各部分大小不变。')}</p>`;
    $('reset').onclick = () => { const { remember } = set; Object.assign(set, DEFAULTS, { remember }); saveSettings(); delete lay.btn; saveLayout(); paint(); openTabs('more'); };
  }],
  about: [() => T('关于'), async el => {
    const x = await api('about').catch(() => null);
    if (!x || !el.isConnected) return;
    const link = (href, text) => `<a href="${esc(href)}" target="_blank" rel="noreferrer">${text}</a>`;
    el.innerHTML = `<p>${T('为何切')} ${esc(x.version)}</p>
      ${x.repo ? `<p class="edit-row about-update"><button class="ghost outlined" id="update">${T('检查更新')}</button><span class="quiet" id="update-msg" role="status">${T('点了才会连接 GitHub 查一次，平时不会自动检查')}</span></p>` : ''}
      <p>${T('免费、开源，许可证是 AGPL-3.0-or-later，永不收费。数值反映所用 AI 的偏好，不是标准答案；只用于赛后复盘。')}</p>
      <p class="edit-row about-links">${x.repo ? link(x.repo, T('源码')) + link(x.repo + '/releases', T('发布页')) : ''}${link('/LICENSE.txt', T('许可证'))}${link('/THIRD_PARTY_NOTICES.txt', T('第三方声明'))}</p>
      <p class="note">${T('程序在 {a}，你的数据（设置、牌谱记录、权重、组件）在 {b}。', { a: `<code>${esc(x.folder)}</code>`, b: `<code>${esc(x.data)}</code>` })}</p>`;
    if ($('update')) $('update').onclick = async () => {
      const b = $('update'), m = $('update-msg'), say = (html, bad) => { m.innerHTML = html; m.classList.toggle('bad', !!bad); };
      b.disabled = true;
      say(T('正在检查'));
      try {
        const r = await api('update', {});
        say(r.newer ? `<b>${T('有新版本 {v}', { v: esc(r.latest) })}</b> · ${link(r.url, T('打开下载页'))}` : T('已经是最新版本'));
      } catch (e) { say(esc(e.message), true); }
      b.disabled = false;
    };
  }],
};
const check = (k, name, note) => `<label class="opt"><span>${name}<small>${note}</small></span><input type="checkbox" data-k="${k}" ${set[k] ? 'checked' : ''}></label>`;
const num = (k, name, note) => `<label class="opt"><span>${name}<small>${note}</small></span><span><input type="number" min="0" max="100" data-k="${k}" value="${set[k]}"> %</span></label>`;
/** data-k 的控件改了就记下；一页里可以有好几个 */
function bindChecks(el) {
  el.onchange = e => {
    const i = e.target, k = i.dataset?.k;
    if (!k) return;
    if (i.type === 'checkbox') set[k] = i.checked; else if (i.type === 'number') i.value = set[k] = clamp(+i.value || 0, 0, 100); else set[k] = i.value;
    saveSettings();
  };
}

let tab = 'ai', backTo;
function openTabs(which) {
  const el = $('settings');
  el.innerHTML = `<nav class="tabs-side" role="tablist" aria-label="${T('设置')}"><button class="ghost back" id="settings-back">‹ ${T('返回')}</button>${Object.entries(TABS).map(([k, [name]]) => `<button role="tab" id="tab-${k}" data-tab="${k}" aria-controls="pane-${k}">${name()}</button>`).join('')}</nav>
    <div class="panes">${Object.keys(TABS).map(k => `<section class="pane" role="tabpanel" id="pane-${k}" aria-labelledby="tab-${k}" hidden></section>`).join('')}</div>`;
  $('settings-back').onclick = closeSettings;
  el.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => pickTab(b.dataset.tab));
  pickTab(which);
}
function pickTab(k) {
  tab = k;
  $('settings').querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === k));
  $('settings').querySelectorAll('.pane').forEach(p => { p.hidden = p.id !== 'pane-' + k; });
  const el = $('pane-' + k);
  if (!el.firstChild) { bindChecks(el); el.innerHTML = `<h2>${TABS[k][0]()}</h2><div></div>`; TABS[k][1](el.lastElementChild); }
  $('settings').querySelector('.panes').scrollTop = 0;
}
function showSettings(which) {
  if (!$('drawer').hidden) closeDrawer();
  stopPlay();
  if ($('settings').hidden) backTo = document.activeElement;
  main.hidden = true;
  $('settings').hidden = false;
  $('open-settings').setAttribute('aria-pressed', 'true');
  delete document.documentElement.dataset.edge;
  openTabs(which || tab);
}
function closeSettings() {
  if ($('settings').hidden) return;
  $('settings').hidden = true;
  $('settings').innerHTML = '';
  main.hidden = false;
  $('open-settings').setAttribute('aria-pressed', 'false');
  if (S.analysis && $('board')) S.view(); else if ($('past')) api('history').then(x => pastList(x), () => {});
  if (backTo?.isConnected) backTo.focus();
}
$('open-settings').onclick = () => $('settings').hidden ? showSettings() : closeSettings();
addEventListener('keydown', e => { if (e.key === 'Escape' && $('drawer').hidden) closeSettings(); });

/** 按钮大小存在 lay.btn 里（自动大小的倍数），和拖边缘用的是同一个数 */
function layoutPane(el) {
  el.innerHTML = `<h3>${T('手牌下方的按钮')}</h3><label class="opt"><span>${T('按钮大小')}<small>${T('100% 是跟着窗口自动定的大小。一行放不下时自动换行，最大到占满左栏')}</small></span><span class="range"><input type="range" id="btn-size" min="50" max="250" step="5"><output id="btn-now"></output></span></label>
    <div class="controls btn-preview" inert aria-hidden="true">${controlsHtml()}</div>
    <h3>${T('各部分的大小')}</h3>${check('resize', T('拖动边缘调整各部分大小'), T('把鼠标移到牌桌、手牌、按钮、时间轴或右边卡片的边缘或角上，指针变形后按住拖动。双击边缘，那一处恢复自动。窗口太窄时不能拖'))}
    <p class="edit-row"><button class="ghost outlined" id="layout-reset">${T('全部恢复自动大小')}</button></p>`;
  const bar = el.querySelector('.btn-preview .ctl'), size = $('btn-size');
  const draw = () => {
    size.value = Math.round((lay.btn || 1) * 100);
    $('btn-now').textContent = `${size.value}%`;
    const fit = fitButtons(bar, Math.min(S.size?.left || 560, el.clientWidth - 2), S.size?.H || 720);
    fit.apply(lay.btn || 1);
  };
  size.oninput = () => { if (+size.value === 100) delete lay.btn; else lay.btn = size.value / 100; delete lay.ctrl; saveLayout(); $('layout-reset').disabled = false; draw(); };
  $('layout-reset').onclick = () => { lay = LAYOUT(); saveLayout(); $('layout-reset').disabled = true; draw(); };
  draw();
}

/** 快捷键：点一下现在的键，再按新的。一个键只管一件事，抢过来时原来的那件事变成“未设置” */
function keysPane(el) {
  const options = k => [['', T('不做任何事')], ...Object.entries(ACTIONS).map(([a, [name]]) => [a, name()])].map(([v, name]) => `<option value="${v}" ${set[k] === v ? 'selected' : ''}>${name}</option>`).join('');
  const cloth = (k, name) => `<label class="opt"><span>${name}</span><select data-k="${k}">${options(k)}</select></label>`;
  el.innerHTML = `<h3>${T('点牌桌的桌布')}</h3>${cloth('clothL', T('左键'))}${cloth('clothR', T('右键'))}
    <p class="note">${T('桌布是左上角牌桌里，各家手牌和副露以外的地方，点在牌河和中间的点数上也算。比如左键选“下一步”、右键选“上一步”，就能用鼠标走完整局。')}</p>
    <h3>${T('快捷键')}</h3><table class="keys"><tbody id="key-rows"></tbody></table>
    <p class="note">${T('点一下现在的键，再按新的键，可以带 Ctrl、Alt、Shift。按 Esc 取消。')}</p>
    <p class="edit-row"><button class="ghost outlined" id="keys-reset">${T('快捷键恢复默认')}</button><span class="quiet" id="key-msg" role="status"></span></p>`;
  const msg = t => { $('key-msg').textContent = t; };
  const put = (k, v) => { set.keys = { ...set.keys, [k]: v }; if (v === ACTIONS[k][1]) delete set.keys[k]; saveSettings(); };
  const draw = focus => {
    $('key-rows').innerHTML = Object.entries(ACTIONS).map(([k, [name]]) => `<tr><td>${name()}</td><td><button class="key-cap ${keyFor(k) ? '' : 'none'}" data-key="${k}" aria-label="${esc(name() + T('：') + (keyFor(k) ? keyText(keyFor(k)) : T('未设置')))}">${keyFor(k) ? esc(keyText(keyFor(k))) : T('未设置')}</button></td>
      <td>${keyFor(k) ? `<button class="link quiet" data-unset="${k}">${T('清除')}</button>` : ''}</td></tr>`).join('');
    $('keys-reset').disabled = !Object.keys(set.keys).length;
    $('key-rows').querySelectorAll('[data-unset]').forEach(b => b.onclick = () => { put(b.dataset.unset, ''); msg(''); draw(b.dataset.unset); });
    $('key-rows').querySelectorAll('[data-key]').forEach(b => b.onclick = () => record(b));
    if (focus) $('key-rows').querySelector(`[data-key="${focus}"]`).focus();
  };
  const record = b => {
    const k = b.dataset.key;
    b.textContent = T('按下新的键…');
    b.classList.add('wait');
    msg('');
    const stop = text => { removeEventListener('keydown', press, true); b.onblur = null; if (!$('key-rows')) return; draw(text === undefined ? undefined : k); if (text) msg(text); };
    const press = e => {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (e.key === 'Escape') return stop('');
      const code = e.metaKey ? '' : keyCode(e);
      if (!code) return;
      if (/^(Shift\+)?Tab$|^Enter$/.test(code)) return msg(T('这个键要留给界面本身用，换一个试试。'));
      const old = Object.keys(ACTIONS).find(a => a !== k && keyFor(a) === code);
      if (old) put(old, '');
      put(k, code);
      stop(old ? T('{key} 原来是“{name}”，那一项现在没有快捷键了。', { key: keyText(code), name: ACTIONS[old][0]() }) : '');
    };
    addEventListener('keydown', press, true);
    b.onblur = () => stop();
  };
  $('keys-reset').onclick = () => { set.keys = {}; saveSettings(); msg(''); draw(); };
  draw();
}

// 两种颜色看上去差多少（OKLab 距离 ×100，15 以下正常视力也容易看混），和背景的对比度
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
const lab = c => { const [r, g, b] = rgb(c), [l, m, s] = [.4122 * r + .5363 * g + .0515 * b, .2119 * r + .6807 * g + .1074 * b, .0883 * r + .2817 * g + .63 * b].map(Math.cbrt); return [.2105 * l + .7936 * m - .0041 * s, 1.978 * l - 2.4286 * m + .4506 * s, .0259 * l + .7828 * m - .8087 * s]; };
const apart = (x, y) => { const p = lab(x), q = lab(y); return 100 * Math.hypot(...p.map((v, i) => v - q[i])); };
const lum = c => { const [r, g, b] = rgb(c); return .2126 * r + .7152 * g + .0722 * b; };
const contrast = (x, y) => { const [p, q] = [lum(x), lum(y)].sort((a, b) => b - a); return (p + .05) / (q + .05); };
const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

/** 手牌上的标记：每一方一行，框和柱子分开选，AI 的颜色也在这里改 */
async function boardPane(el) {
  let names = AIS().map(a => a.name);
  if (!names.length) try { const x = await api('ais'); names = (x.groups.find(g => g.selected.length) || x.groups[0]).selected.map(id => x.entries.find(e => e.id === id)?.name).filter(Boolean); } catch { /* 只影响显示名字 */ }
  const box = (k, name) => `<input type="checkbox" data-k="${k}" ${set[k] ? 'checked' : ''} aria-label="${esc(name)}">`;
  const row = (head, who, a, b, n) => `<tr><td>${head}</td><td>${box(a, who + ' · ' + T('框出选的牌'))}</td><td>${b ? box(b, who + ' · ' + T('倾向柱子')) : ''}</td><td>${n === undefined ? '' : `<input type="color" data-color="${n}" aria-label="${esc(who + ' · ' + T('颜色'))}">`}</td></tr>`;
  const ai = k => { const who = k ? T('第 {n} 个 AI', { n: k + 1 }) : T('主 AI'); return row(`<i class="key c${k}"></i>${who}<small>${names[k] ? esc(names[k]) : T('没有选')}</small>`, who, 'box' + k, 'bar' + k, k); };
  el.innerHTML = `<h3>${T('手牌上的标记')}</h3><table class="marks"><thead><tr><th></th><th>${T('框出选的牌')}</th><th>${T('倾向柱子')}</th><th>${T('颜色')}</th></tr></thead><tbody>
      ${row(`<i class="key own"></i>${T('你打的牌')}`, T('你打的牌'), 'own')}${[0, 1, 2].map(ai).join('')}</tbody></table>
    <p class="color-note" id="color-note" role="status"></p>
    <p class="note">${T('颜色用在所有区分 AI 的地方：框、柱子、倾向条、几个 AI 并排的要素表和圆点。')} <button class="link" id="color-reset">${T('颜色恢复默认')}</button></p>
    <p class="note">${T('柱子画在那张牌的正上方，越高表示这个 AI 越倾向打它，满格是 100%。立直、鸣牌这类没有牌可框的选择画在手牌右边。')}</p>
    <h3>${T('别家的手牌')}</h3>${check('hands', T('显示别家的手牌'), T('关掉后只看得到自己的手牌，和当时一样；局结束时仍会亮开'))}${check('dbl', T('双击快速显示或隐藏'), T('在牌桌上双击任意一家的手牌，别家的一起切换'))}`;
  const colors = () => {
    const now = [0, 1, 2].map(n => cssVar('--ai' + n)), used = [0, 1, 2].slice(0, Math.max(1, names.length)), out = [], who = n => n ? T('第 {n} 个 AI', { n: n + 1 }) : T('主 AI');
    el.querySelectorAll('[data-color]').forEach(i => { i.value = now[+i.dataset.color]; });
    for (const x of used) {
      if (hex(set['color' + x]) && contrast(now[x], cssVar('--card')) < 1.6) out.push(T('{a}的颜色和背景太接近，几乎看不见。', { a: who(x) }));
      for (const y of used) if (x < y && apart(now[x], now[y]) < 15) out.push(T('{a} 和 {b} 的颜色很接近，并排时不好分辨。', { a: who(x), b: who(y) }));
    }
    $('color-note').textContent = out.join('');
    $('color-reset').disabled = ![0, 1, 2].some(n => set['color' + n]);
  };
  el.querySelectorAll('[data-color]').forEach(i => i.oninput = () => { set['color' + i.dataset.color] = i.value; saveSettings(); paint(); colors(); });
  $('color-reset').onclick = () => { for (const n of [0, 1, 2]) set['color' + n] = ''; saveSettings(); paint(); colors(); };
  colors();
}

async function llmPane(el) {
  let c;
  try { c = S.llm = await api('llm'); } catch (e) { el.innerHTML = notice(e.message); return; }
  const field = (name, label, more, note = '') => `<label class="field"><span>${label}</span><input name="${name}" ${more} spellcheck="false">${note && `<small>${note}</small>`}</label>`;
  el.innerHTML = `<p class="quiet">${T('检验理由和讲解要用，填你自己的。不填也能看失误和要素表。')}</p>
    <form id="llm" autocomplete="off">
      ${field('base_url', T('接口地址'), `value="${esc(c.base_url)}" placeholder="https://…/v1"`, T('兼容 OpenAI 格式的服务都可以'))}
      ${field('key', 'key', `type="password" autocomplete="new-password" placeholder="${c.has_key ? T('已保存，不改就留空') : ''}"`)}
      ${field('model', T('模型名'), `value="${esc(c.model)}"`)}
      <details><summary>${T('更多 LLM 选项')}</summary>
        ${field('tests', T('每次提问最多检验几项'), `type="number" min="${c.ranges.tests[0]}" max="${c.ranges.tests[1]}" value="${c.tests}"`)}
        ${field('tokens', T('每次提问的 token 上限'), `type="number" step="1000" min="${c.ranges.tokens[0]}" max="${c.ranges.tokens[1]}" value="${c.tokens}"`, T('到了上限就停，已经重跑的结果会保留'))}
        ${field('extra', T('额外参数'), `value="${esc(c.extra)}" placeholder='{"temperature": 0.3}'`, T('JSON，原样加进请求。不懂就留空'))}
        <label class="field"><span>${T('提示词')}</span><textarea name="prompt" rows="9">${esc(c.prompt || c.default_prompt)}</textarea><small>${T('可以改思路和语气。输出格式和检查规则由程序另外附加，完整原文见“查看过程”。')}${c.prompt ? T('改过的提示词在三种语言下都会用') : ''}<button type="button" class="link" id="prompt-reset">${T('恢复默认提示词')}</button></small></label>
        ${c.has_key ? `<p><button type="button" class="link" id="clear-key">${T('删除保存的 key')}</button></p>` : ''}
      </details>
      <div class="edit-row"><button class="primary">${T('保存')}</button><button type="button" class="ghost" id="llm-test">${T('测试连接')}</button><span class="quiet" id="llm-msg" role="status"></span></div>
      <p class="note">${T('会发给服务商的只有：这一手的局面和数值，以及你写的话，不含昵称。token 费用由服务商向你收取。')} <span id="key-note"></span></p>
    </form>`;
  const keyNote = () => { const x = S.llm; $('key-note').innerHTML = { sealed: T('key 加密后存在 {file}，只有这台电脑上你的 Windows 账号能解开。', { file: esc(x.file) }), plain: T('key 以明文存在 {file}，不要把这个文件发给别人。', { file: esc(x.file) }), lost: `<b>${T('以前存的 key 解不开（换了电脑或 Windows 账号就会这样），请重新填一次。')}</b>` }[x.key_state] || ''; };
  keyNote();
  const form = $('llm'), msg = (t, bad) => { $('llm-msg').textContent = t; $('llm-msg').classList.toggle('bad', !!bad); };
  const save = async () => { S.llm = await api('llm', Object.fromEntries(new FormData(form))); form.elements.key.value = ''; form.elements.key.placeholder = S.llm.has_key ? T('已保存，不改就留空') : ''; keyNote(); };
  form.onsubmit = async e => { e.preventDefault(); try { await save(); msg(S.llm.ready ? T('已保存') : T('已保存，但还没填完整')); } catch (x) { msg(x.message, true); } };
  $('llm-test').onclick = async () => { msg(T('正在测试')); try { await save(); const r = await api('llm/test', {}); msg(T('可以用：{model}，{s} 秒，{n} token', { model: r.model, s: r.seconds, n: r.tokens })); } catch (x) { msg(x.message, true); } };
  $('prompt-reset').onclick = () => { form.elements.prompt.value = c.default_prompt; };
  if ($('clear-key')) $('clear-key').onclick = async () => { try { await api('llm', { clear_key: true }); await llmPane(el); } catch (x) { msg(x.message, true); } };
}

// ---------- 设置：日麻 AI ----------
/** 首页那一行“分析用的 AI” */
function aiLine(x) {
  const [four, sanma] = x.groups.map(g => esc(g.selected.map(id => x.entries.find(e => e.id === id)).filter(Boolean).map(e => e.name + (e.note ? ` · ${e.note}` : '')).join(T('、'))));
  if (!$('ai-line') || !(four || sanma)) return;
  $('ai-line').innerHTML = `${T('分析用的 AI：{names}', { names: !sanma ? four : [four && T('四人麻将 {names}', { names: four }), T('三人麻将 {names}', { names: sanma })].filter(Boolean).join(T('；')) })} <button class="link" id="ai-change">${T('更换')}</button>`;
  $('ai-change').onclick = () => showSettings('ai');
}
const placeText = v => (v > 0 ? '+' : v < 0 ? '−' : '±') + Math.abs(v);
async function renderAis(el, data) {
  let x = data;
  if (!x) try { x = await api('ais'); } catch (e) { el.innerHTML = notice(e.message); return; }
  if (!el.isConnected) return;
  aiLine(x);
  const byId = Object.fromEntries(x.entries.map(e => [e.id, e]));
  const row = (e, sel) => {
    const k = sel.indexOf(e.id), usable = e.kind && !e.problem, full = k < 0 && sel.length >= x.max;
    const info = [e.detail, e.license, `${e.size_mb} MB`, !e.known && T('来源未知，没有校验')].filter(Boolean).map(esc).join(' · ');
    return `<div class="ai-row"><input type="checkbox" data-ai="${e.id}" ${k >= 0 ? 'checked' : ''} ${usable && !full ? '' : 'disabled'} ${full && usable ? `title="${esc(T('最多同时比较 {n} 个 AI', { n: x.max }))}"` : ''} aria-label="${esc(e.name)}">
      <div><b>${k >= 0 ? dot(k) : ''}${esc(e.name)}${e.note ? ` · ${esc(e.note)}` : ''}${k === 0 ? ` <span class="tag">${T('主 AI')}</span>` : ''}</b>
        <small>${info}${e.url ? ` · <a href="${esc(e.url)}" target="_blank" rel="noreferrer">${T('来源')}</a>` : ''}</small><small title="${esc(e.file)}">${esc(e.file.split(/[\\/]/).pop())}</small>${e.about ? `<small>${esc(e.about)}</small>` : ''}${e.problem ? `<small class="bad">${esc(e.problem)}</small>` : ''}${e.need ? needBox(e.need, x) : e.boost && k >= 0 ? boostBox(e.boost, x) : ''}</div>
      ${k > 0 ? `<button class="ghost" data-primary="${e.id}">${T('设为主 AI')}</button>` : '<span></span>'}</div>`;
  };
  // 四人和三人麻将的 AI 不通用，各选各的
  const group = g => {
    const sel = g.selected, mine = x.entries.filter(e => (e.players || 4) === g.players), sanma = g.players === 3;
    const chosen = sel.map(id => byId[id]).filter(Boolean), list = [...chosen, ...mine.filter(e => !sel.includes(e.id))], slow = chosen.length > 1 || chosen.some(e => (e.cost || x.cost[e.kind] || {}).decide > 1);
    return `<div data-group="${g.players}"><h3>${sanma ? T('三人麻将') : T('四人麻将')}</h3>
    <div class="ais">${list.map(e => row(e, sel)).join('') || `<p class="quiet">${sanma ? T('还没有找到能分析三人麻将的 AI。推荐 Hakugin，下载页在下面的“去哪里下载”里。') : T('还没有找到 AI。')}</p>`}</div>
    ${sel.length >= x.max && mine.length > x.max ? `<p class="note">${T('最多同时比较 {n} 个 AI，想换一个先取消勾选另一个。', { n: x.max })}</p>` : ''}
    ${slow ? `<p class="hint">${esc(costText(g.estimate, chosen.length, g.players))}${T('不影响使用，只是要多等一会儿。')}</p>` : ''}
    ${g.bots.length ? `<label class="opt"><span>${T('Miai 的顺位设定')}<small>${sanma ? T('终局顺位分不同，Miai 的打法也跟着变。') : T('终局顺位分不同，Miai 的打法也跟着变。B 最常见。')}</small></span><select data-bot>${g.bots.map(b => `<option value="${b.id}" ${b.id === g.bot ? 'selected' : ''}>${b.id}${b.places ? ' ' + b.places.map(placeText).join(' / ') : ''}</option>`).join('')}</select></label>` : ''}</div>`;
  };
  const now = S.analysis && x.groups.find(g => g.players === S.analysis.players), changed = now && now.selected.length && S.analysis.ais.map(a => a.id).join() !== now.selected.join();
  el.innerHTML = `<p class="quiet">${T('勾选要用的 AI，可以同时选几个比较。排第一的是主 AI：它决定哪些手算明显失误、哪些手要拆解，LLM 和改条件重跑也只用它。')}</p>
    ${x.groups.map(group).join('')}
    <div class="edit-row"><button class="ghost outlined" id="ai-folder">${T('打开模型文件夹')}</button><button class="ghost outlined" id="ai-scan">${T('重新扫描')}</button></div>
    <p class="note">${T('把权重文件放进 {dir}（可以建子文件夹），再点“重新扫描”。', { dir: `<code>${esc(x.folder)}</code>` })}</p>
    ${installed(x)}
    <details><summary>${T('去哪里下载')}</summary><ul class="sources">${x.sources.map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noreferrer">${esc(s.players === 3 ? T('{name}（三人麻将）', { name: s.name }) : s.name)}</a> · ${esc(s.license)}${s.note ? `<br><small>${esc(T(s.note))}</small>` : ''}</li>`).join('')}</ul>
      <p class="note">${T('权重不随本软件分发，请到原页面下载，并遵守各自的许可。')}${abroad()}</p></details>
    ${changed ? `<p class="edit-row"><button class="primary" id="ai-redo">${T('用新的设置重新分析这份牌谱')}</button></p>` : ''}`;
  const save = async body => { try { renderAis(el, await api('ais', body)); } catch (e) { el.insertAdjacentHTML('afterbegin', notice(e.message)); } };
  for (const g of x.groups) {
    const box = el.querySelector(`[data-group="${g.players}"]`), sel = g.selected, put = body => save({ ...body, players: g.players });
    box.querySelectorAll('[data-ai]').forEach(i => i.onchange = () => put({ selected: i.checked ? [...sel, i.dataset.ai] : sel.filter(v => v !== i.dataset.ai) }));
    box.querySelectorAll('[data-primary]').forEach(b => b.onclick = () => put({ selected: [b.dataset.primary, ...sel.filter(v => v !== b.dataset.primary)] }));
    const bot = box.querySelector('[data-bot]');
    if (bot) bot.onchange = () => put({ bot: bot.value });
  }
  $('ai-folder').onclick = () => api('ais/folder', {}).catch(e => el.insertAdjacentHTML('afterbegin', notice(e.message)));
  $('ai-scan').onclick = async () => { $('ai-scan').disabled = true; try { renderAis(el, await api('ais/scan', {})); } catch (e) { el.insertAdjacentHTML('afterbegin', notice(e.message)); } };
  if ($('ai-redo')) $('ai-redo').onclick = () => { const { id, players } = S.analysis; closeSettings(); runAnalysis(() => api(`analyses/${id}/redo`, { remember: set.remember }), players); };
  const comp = async (path, body) => { try { await api(path, body); } catch (e) { el.insertAdjacentHTML('afterbegin', notice(e.message)); return; } renderAis(el); };
  el.querySelectorAll('[data-install]').forEach(b => b.onclick = () => { b.disabled = true; comp('components/install', { name: b.dataset.install, variant: b.dataset.variant }); });
  el.querySelectorAll('[data-cancel-install]').forEach(b => b.onclick = () => { b.disabled = true; comp('components/cancel', {}); });
  el.querySelectorAll('[data-remove]').forEach(b => sure(b, () => comp('components/remove', { name: b.dataset.remove })));
  const job = x.components && x.components.job;
  if (job && !job.done) {                                     // 安装中：每秒刷新进度，装完重新扫描
    clearTimeout(S.cpoll);
    S.cpoll = setTimeout(async () => {
      if (!el.isConnected) return;
      try { const c = await api('components'); renderAis(el, c.job && c.job.done ? await api('ais/scan', {}) : { ...x, components: c }); } catch (e) { renderAis(el); }
    }, 1000);
  }
}

/** RiichiLM 这类要额外运行环境的 AI：使用者选它时才提示安装 */
function needBox(name, x) {
  const c = x.components || {}, job = c.job, g = c.gpu, v = c.variants || {};
  if (job && job.name === name && !job.done) {
    return `<div class="need"><div class="pending"><i></i>${esc(job.text)}</div>
      ${job.pct != null ? `<div class="meter"><i style="width:${Math.round(job.pct * 100)}%"></i></div>` : ''}
      <div class="edit-row"><button class="ghost outlined" data-cancel-install>${T('取消安装')}</button></div>${jobLog(job)}</div>`;
  }
  const size = k => T('下载约 {a} GB，装好后占 {b} GB', { a: v[k].download, b: v[k].disk });
  const gpuOk = g && g.variant;
  const btn = (k, primary, label, why) => `<div class="choice"><button class="${primary ? 'primary' : 'ghost outlined'}" data-install="${name}" data-variant="${k}">${label}</button><small>${esc(size(k))}${why ? ' · ' + esc(why) : ''}</small></div>`;
  return `<div class="need">
    ${job && job.name === name && job.error ? `<p class="bad">${T('上次安装没有成功：{e}', { e: esc(job.error) })}</p>${jobLog(job)}` : ''}
    <p>${T('它要单独的运行环境（Python 和 PyTorch），只装一次，放在 {dir}，不改动电脑上别的程序，随时可以删掉。', { dir: `<code>${esc(x.components_dir)}</code>` })}</p>
    ${gpuOk ? btn(g.variant, true, T('安装显卡版'), T('用你的 {gpu}，比 CPU 版快约 3～4 倍', { gpu: g.name })) : ''}
    ${btn('cpu', !gpuOk, T('安装 CPU 版'), gpuOk ? T('较慢，但占地方小') : g && g.problem ? g.problem : T('没有找到能用的 NVIDIA 显卡'))}
  </div>`;
}
/** 可选的加速：有 NVIDIA 显卡时，Miai 可以借 PyTorch 显卡版运行环境在显卡上算。只在选中 Miai 时提示 */
function boostBox(name, x) {
  const c = x.components || {}, job = c.job, g = c.gpu, v = (c.variants || {})[g && g.variant];
  if (job && job.name === name && !job.done) return needBox(name, x);
  if (!v) return '';
  return `<div class="need"><p>${T('可选：装上 PyTorch 显卡运行环境（和 RiichiLM 共用）后，Miai 改在你的 {gpu} 上算，结果相同，攻防难局的要素表快约 3～4 倍。', { gpu: esc(g.name) })}</p>
    ${job && job.name === name && job.error ? `<p class="bad">${T('上次安装没有成功：{e}', { e: esc(job.error) })}</p>${jobLog(job)}` : ''}
    <div class="choice"><button class="ghost outlined" data-install="${name}" data-variant="${g.variant}">${T('安装显卡版')}</button><small>${esc(T('下载约 {a} GB，装好后占 {b} GB', { a: v.download, b: v.disk }))}</small></div></div>`;
}
const jobLog = job => job.log && job.log.length ? `<details class="log"><summary>${T('安装记录')}</summary><pre>${esc(job.log.join('\n'))}</pre></details>` : '';

/** 已经装好的组件：不常用，收在折叠里 */
function installed(x) {
  const c = x.components;
  if (!c || !(c.riichilm.installed || c.akochan.installed)) return '';
  const rows = [];
  if (c.riichilm.installed) {
    const other = c.riichilm.variant === 'cpu' ? c.gpu && c.gpu.variant : 'cpu';
    rows.push(`<li><span>${T('PyTorch 运行环境')} · ${c.riichilm.variant === 'cpu' ? T('CPU 版') : T('显卡版')} · ${c.riichilm.size_gb} GB<br><small>${c.riichilm.variant === 'cpu' ? T('RiichiLM 用') : T('RiichiLM 用；Miai 也借它在显卡上算')}</small></span>
      <span class="edit-row">${other ? `<button class="ghost outlined" data-install="riichilm" data-variant="${other}">${other === 'cpu' ? T('换成 CPU 版') : T('换成显卡版')}</button>` : ''}<button class="ghost outlined" data-remove="riichilm">${T('删除')}</button></span></li>`);
  }
  if (c.akochan.installed) rows.push(`<li>Akochan<span class="edit-row"><button class="ghost outlined" data-remove="akochan">${T('删除')}</button></span></li>`);
  return `<details><summary>${T('已安装的组件')}</summary><ul class="sources comps">${rows.join('')}</ul>
    <p class="note">${T('组件放在 {dir}。删除后，用到它的 AI 会显示“要先安装”。', { dir: `<code>${esc(x.components_dir)}</code>` })}</p>${c.job && c.job.done ? jobLog(c.job) : ''}</details>`;
}

// ---------- 悬停说明 ----------
function bindTip(el) {
  const tip = $('tip');
  el.onmouseenter = el.onfocus = () => {
    tip.textContent = el.dataset.tip;
    tip.hidden = false;
    const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2)) + 'px';
    tip.style.top = (r.bottom + t.height + 12 > innerHeight ? r.top - t.height - 6 : r.bottom + 6) + 'px';
  };
  el.onmouseleave = el.onblur = () => { tip.hidden = true; };
}

/** 页头是写在 index.html 里的固定文字，切换语言时在这里换 */
function header() {
  document.title = T('为何切');
  nativeTitle();
  $('home').firstElementChild.alt = T('为何切');
  $('home').title = T('回到主页');
  $('to-home').querySelector('span').textContent = T('主页');
  $('to-home').title = T('回到主页');
  for (const k of ['title', 'ariaLabel']) { $('open-settings')[k] = T('设置'); $('lang')[k] = T('语言'); }
}
/** 独立窗口的标题栏。pywebview 先放一个空的 api，稍后才填进 set_title：两者之间调用会出错，所以每一步都要查 */
function nativeTitle() {
  try { window.pywebview?.api?.set_title?.(document.title)?.catch?.(() => {}); } catch { /* 只影响标题栏 */ }
}
addEventListener('pywebviewready', nativeTitle);
$('lang').innerHTML = Object.entries(LANGS).map(([k, v]) => `<option value="${k}" lang="${k}">${v}</option>`).join('');
$('lang').value = lang();
$('lang').onchange = () => { setLang($('lang').value); header(); S.view(); relabel(); if (!$('settings').hidden) openTabs(tab); };
/** 本机程序给的文字（检验的名称、AI 的设定、报错）也要换成新的语言：重新取一遍 */
async function relabel() {
  const id = S.analysis?.id, d = S.hand?.d;
  if (!id) return;
  S.details = d ? { [keyOf(d)]: Object.assign(d, { stale: true }) } : {};
  for (const c of Object.values(S.cmp)) delete c.error;
  try {
    const o = await api('analyses/' + id);
    if (S.analysis?.id !== id) return;
    S.analysis.ais = o.ais;
    if (o.factors_left) pollFactors();
    S.view();
  } catch { /* 留着原来的文字 */ }
}
header();

$('home').onclick = $('to-home').onclick = () => { closeSettings(); welcome(); };
(async () => {                                                            // 刷新页面后回到刚才那一手
  const id = sessionStorage.getItem('analysis'), at = sessionStorage.getItem('pos')?.split(',').map(Number);
  if (id) try { return review(await api('analyses/' + id), at); } catch { /* 程序重启过，回首页 */ }
  welcome();
})();
