// 先于 app.js 加载的普通脚本（页面的安全策略不允许内联脚本）。界面脚本出错时不留一片空白：把错误显示出来，方便用户报告。此时翻译还没加载，三种语言一起写
addEventListener('error', e => {
  const main = document.getElementById('main');
  if (main && !main.children.length) main.innerHTML = '<div class="notice" role="alert" style="max-width:560px;margin:9vh auto">界面加载出错 · The interface failed to load · 画面の読み込みに失敗しました<br><small></small></div>', main.querySelector('small').textContent = e.message || String(e.error);
});
