// 界面设置、拖出来的大小、界面语言都存在数据文件夹的 ui.json 里，由本机程序读写：换了端口、改用浏览器打开，设置都还在。
// 以前的版本存在浏览器数据里（按“网址 + 端口”分开存），第一次打开时搬过来。
const OLD = { settings: 'nazekiru', layout: 'nazekiru-layout', lang: 'nazekiru-lang' };

let saved = {};
try {
  const r = await fetch('/api/ui');
  if (r.ok) saved = await r.json();
} catch { /* 连不上时先用默认，后面的请求会说明原因 */ }

let queue = null, busy = false;
async function flush() {
  if (busy) return;
  busy = true;
  while (queue) {                                                          // 连着改好几次（拖滑块）时，正在存的那次存完，再存最新的
    const body = JSON.stringify(queue);
    queue = null;
    try { await fetch('/api/ui', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: body.length < 60000 }); } catch { /* 程序已经关了 */ }
  }
  busy = false;
}
export function put(part, value) {
  saved[part] = value;
  queue = { ...queue, [part]: value };
  flush();
}

for (const [part, key] of Object.entries(OLD)) {
  const text = localStorage.getItem(key);
  if (saved[part] != null || text == null) continue;
  try {
    const x = part === 'lang' ? text : JSON.parse(text);
    if (part === 'lang' || (x && typeof x === 'object' && !Array.isArray(x))) put(part, x);
  } catch { /* 存坏了就用默认 */ }
}
export const stored = part => saved[part] ?? null;
