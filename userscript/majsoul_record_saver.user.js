// ==UserScript==
// @name         雀魂牌谱自动保存 (Unity 版)
// @name:en      Mahjong Soul game log saver (Unity client)
// @name:ja      雀魂 牌譜自動保存（Unity 版）
// @namespace    riichi-factor-review
// @version      0.5.1
// @description  打开四人或三人牌谱回放时，自动把牌局过程存成 .json。只读取牌谱回复，不发送任何请求，不记录登录信息。
// @description:en  Saves the game as .json when you open a four-player or three-player replay. Only reads the replay response; sends no requests and records no login details.
// @description:ja  四人打ち・三人打ちの牌譜を開くと、対局内容を .json で自動保存します。牌譜の応答を読むだけで、リクエストは送らず、ログイン情報も記録しません。
// @match        https://game.maj-soul.com/*
// @match        https://mahjongsoul.game.yo-star.com/*
// @match        https://game.mahjongsoul.com/*
// @run-at       document-start
// @grant        none
// @homepageURL  https://github.com/liberscape/whydiscard
// @updateURL    https://raw.githubusercontent.com/liberscape/whydiscard/main/userscript/majsoul_record_saver.user.js
// @downloadURL  https://raw.githubusercontent.com/liberscape/whydiscard/main/userscript/majsoul_record_saver.user.js
// ==/UserScript==
(function () {
  'use strict';
  const td = new TextDecoder();
  // 提示文字跟随浏览器语言；新增文字要三种一起写
  const VERSION = '0.5.1';
  const LANG = (navigator.language || 'zh').slice(0, 2), TEXT = {
    '牌谱保存脚本已启动，打开牌谱就会自动保存': ['Game log saver is running. Open a replay to save it', '牌譜保存スクリプトが動作中です。牌譜を開くと自動で保存します'],
    '数据截断': ['the data is cut off', 'データが途中で切れています'],
    '长度越界': ['the data has an invalid length', 'データの長さが正しくありません'],
    '未知字段类型': ['unknown field type', '不明なフィールド型です'],
    '不认识的牌谱格式 {x}': ['unknown log format {x}', '対応していない牌譜形式です {x}'],
    '回复里没有牌谱数据': ['the response contains no game log', '応答に牌譜データがありません'],
    '牌谱数据下载失败（HTTP {x}）': ['could not download the log data (HTTP {x})', '牌譜データをダウンロードできませんでした（HTTP {x}）'],
    '牌谱已保存：{x} 局': ['Game log saved, rounds: {x}', '牌譜を保存しました：{x}局'],
    '牌谱保存失败：{x}': ['Could not save the game log: {x}', '牌譜を保存できませんでした：{x}'],
  };
  const T = (s, x = '') => (LANG === 'zh' ? s : TEXT[s][LANG === 'ja' ? 1 : 0]).replace('{x}', x);
  const u8 = d => d instanceof ArrayBuffer ? new Uint8Array(d) : ArrayBuffer.isView(d) ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength) : null;

  // ---------- 最小 protobuf 解码 ----------
  function dec(b) {
    const o = []; let i = 0;
    const vi = () => { let r = 0n, s = 0n; for (;;) { const c = b[i++]; if (c === undefined) throw Error(T('数据截断')); r |= BigInt(c & 127) << s; if (c < 128) return r; s += 7n; } };
    while (i < b.length) {
      const k = Number(vi()), f = k >> 3, w = k & 7;
      if (w === 0) o.push([f, 0, vi()]);
      else if (w === 2) { const n = Number(vi()); if (i + n > b.length) throw Error(T('长度越界')); o.push([f, 2, b.slice(i, i + n)]); i += n; }
      else if (w === 5) { o.push([f, 5, b.slice(i, i + 4)]); i += 4; }
      else if (w === 1) { o.push([f, 1, b.slice(i, i + 8)]); i += 8; }
      else throw Error(T('未知字段类型'));
    }
    return o;
  }
  const sgn = v => Number(BigInt.asIntN(64, v));
  const packed = b => { const r = []; let i = 0; while (i < b.length) { let v = 0n, s = 0n; for (;;) { const c = b[i++]; if (c === undefined) throw Error(T('数据截断')); v |= BigInt(c & 127) << s; s += 7n; if (c < 128) break; } r.push(sgn(v)); } return r; };
  const S = (f, n) => f.filter(x => x[0] === n && x[1] === 2).map(x => td.decode(x[2]));
  const I = (f, n) => { const x = f.filter(x => x[0] === n); if (!x.length) return 0; return x[0][1] === 0 ? sgn(x[0][2]) : x.flatMap(y => packed(y[2])); };
  const L = (f, n) => { const x = I(f, n); return Array.isArray(x) ? x : x === 0 && !f.some(y => y[0] === n) ? [] : f.filter(y => y[0] === n).map(y => sgn(y[2])); };
  const sub = (f, n) => { const x = f.find(x => x[0] === n && x[1] === 2); return x ? x[2] : null; };

  // ---------- 牌局过程 -> 紧凑文本 ----------
  const spare = f => { try { return f(); } catch (_) { return undefined; } };     // 只用来显示的附加内容：读不出来就不写，不影响保存
  // 三人麻将：每局只有三家的点数和手牌，多一种记号 B（拔北，_ 表示刚摸到的那张）
  // extra：另外记下每一局翻开的里宝牌指示牌（ura）；三人麻将再记下雀魂算好的役、番、符（agari）
  function rounds(detail, extra) {
    const w = dec(detail); if (S(w, 1)[0] !== '.lq.GameDetailRecords') throw Error(T('不认识的牌谱格式 {x}', S(w, 1)[0]));
    const gd = dec(sub(w, 2)); const recs = [];
    for (const x of gd) {
      if (x[0] === 3 && x[1] === 2) { const r = sub(dec(x[2]), 3); if (r && r.length) recs.push(r); }
      else if (x[0] === 1 && x[1] === 2) recs.push(x[2]);           // 旧版牌谱
    }
    const out = []; let cur = null;
    const dora = (f, n) => { const d = S(f, n).filter(t => /^\d[mpsz]$/.test(t)); return d.length ? 'd' + d.join('') : ''; };
    for (const r of recs) {
      const q = dec(r), name = (S(q, 1)[0] || '').replace('.lq.Record', ''), body = sub(q, 2), f = body ? dec(body) : [];
      if (name === 'NewRound') { const d = S(f, 16).join('') || S(f, 4).join(''); const hands = [7, 8, 9, 10].map(n => S(f, n).join('')); if (!hands[3]) { hands.pop(); extra.players = 3; } cur = ['N' + [I(f, 1), I(f, 2), I(f, 3), I(f, 6), L(f, 5).slice(0, hands.length).join(','), d, ...hands].join('|')]; out.push(cur); }
      else if (!cur) continue;
      else if (name === 'DealTile') cur.push('T' + I(f, 1) + S(f, 2)[0] + dora(f, 6));
      else if (name === 'DiscardTile') cur.push('D' + I(f, 1) + S(f, 2)[0] + (I(f, 5) ? '_' : '') + (I(f, 3) || I(f, 9) ? '*' : '') + dora(f, 8));
      else if (name === 'ChiPengGang') cur.push('C' + I(f, 1) + ':' + I(f, 2) + ':' + S(f, 3).join('') + ':' + L(f, 4).join(''));
      else if (name === 'AnGangAddGang') cur.push('G' + I(f, 1) + ':' + I(f, 2) + ':' + S(f, 3).join('') + dora(f, 6));
      else if (name === 'BaBei') cur.push('B' + I(f, 1) + (I(f, 8) ? '_' : '') + dora(f, 6));
      else if (name === 'Hule') {
        const wins = f.filter(x => x[0] === 1).map(x => dec(x[2]));
        if (extra.players === 3) extra.agari[out.length - 1] = spare(() => wins.map(h => ({ seat: I(h, 4), han: I(h, 11), fu: I(h, 13), yakuman: I(h, 10), fans: h.filter(x => x[0] === 12 && x[1] === 2).map(x => { const y = dec(x[2]); return [I(y, 3), I(y, 2)]; }) })));
        extra.ura[out.length - 1] = spare(() => wins.map(h => S(h, 9).filter(t => /^\d[mpsz]$/.test(t)).join('')).sort((p, q) => q.length - p.length)[0]);
        cur.push('H' + L(f, 3).join(',') + '>' + L(f, 5).join(',') + '=' + wins.map(h => 's' + I(h, 4) + (I(h, 5) ? 'z' : 'r') + S(h, 3).join('')).join('&'));
      }
      else if (name === 'LiuJu') cur.push('L' + I(f, 1) + '@' + I(f, 3));
      else if (name === 'NoTile') cur.push('W' + f.filter(x => x[0] === 3).map(x => { const s = dec(x[2]); return L(s, 3).join(','); }).filter(x => x).join('&'));
      else cur.push('?' + name);
    }
    return out.map(r => r.join(' '));
  }
  async function convert(msg) {                                    // msg: 含 3 字节头的回复
    const res = dec(sub(dec(msg.slice(3)), 2)), head = dec(sub(res, 3));
    let detail = sub(res, 4);
    if (!detail || !detail.length) { const url = S(res, 5)[0]; if (!url) throw Error(T('回复里没有牌谱数据')); const r = await fetch(url); if (!r.ok) throw Error(T('牌谱数据下载失败（HTTP {x}）', r.status)); detail = new Uint8Array(await r.arrayBuffer()); }
    const names = ['', '', '', ''];
    for (const x of head) if (x[0] === 11 && x[1] === 2) { const a = dec(x[2]); names[I(a, 2)] = S(a, 3)[0] || ''; }
    const result = []; const rs = sub(head, 12); if (rs) for (const x of dec(rs)) if (x[0] === 1 && x[1] === 2) { const a = dec(x[2]); result.push({ seat: I(a, 1), point: I(a, 2) }); }
    const extra = { players: 4, ura: [], agari: [] }, list = rounds(detail, extra), { ura, agari, players } = extra, each = a => list.map((_, i) => a[i] || ''), mode = spare(() => I(dec(sub(dec(sub(head, 5)), 2)), 1));      // 对局类型：四人的 1 是东风战，2 是半庄
    // 三人麻将另用一个格式名：只支持四人的旧版软件会直接说不支持，不会读错
    return { format: players === 3 ? 'majsoul-compact-3p-1' : 'majsoul-compact-1', uuid: S(head, 1)[0] || '', names: names.slice(0, players), result, ...(mode ? { mode } : {}), ...(ura.some(Boolean) ? { ura: each(ura) } : {}), ...(agari.some(Boolean) ? { agari: each(agari) } : {}), rounds: list };
  }

  // ---------- 保存与提示 ----------
  function tip(t, bad) { const d = document.createElement('div'); d.textContent = t; d.style.cssText = 'position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:99999;padding:8px 14px;border-radius:6px;font:14px sans-serif;color:#fff;background:' + (bad ? '#b3261e' : '#1f6f43'); (document.body || document.documentElement).appendChild(d); setTimeout(() => d.remove(), 8000); }
  async function handle(bytes) {
    try {
      const j = await convert(bytes);                            // 每打开一次就存一次；同一份再打开也要有反应
      const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(j)], { type: 'application/json' })); a.download = 'majsoul_' + (j.uuid || Date.now()) + '.json';
      (document.body || document.documentElement).appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
      tip(T('牌谱已保存：{x} 局', j.rounds.length));
    } catch (e) { console.error('[牌谱保存]', e); tip(T('牌谱保存失败：{x}', e.message), true); }
  }

  // ---------- 只认 fetchGameRecord 的回复 ----------
  const ids = new WeakMap(), want = new Set(); let n = 0;
  const method = b => { if (b.length < 6 || b[3] !== 0x0a) return ''; const k = b[4]; return k < 120 && 5 + k <= b.length ? td.decode(b.slice(5, 5 + k)) : ''; };
  const recv = (id, b) => { if (!b || b[0] !== 3) return; const k = id + ':' + (b[1] | b[2] << 8); if (want.delete(k)) handle(b.slice()); };
  const send0 = WebSocket.prototype.send;
  WebSocket.prototype.send = function (d) {
    try {
      if (!ids.has(this)) { const id = ++n; ids.set(this, id); this.addEventListener('message', e => { try { if (typeof Blob !== 'undefined' && e.data instanceof Blob) e.data.arrayBuffer().then(a => recv(id, new Uint8Array(a))); else recv(id, u8(e.data)); } catch (_) {} }); }
      const b = u8(d); if (b && b[0] === 2 && method(b) === '.lq.Lobby.fetchGameRecord') want.add(ids.get(this) + ':' + (b[1] | b[2] << 8));
    } catch (_) {}
    return send0.apply(this, arguments);
  };

  // 启动时露个面：看不到这句，就说明脚本管理器没让脚本运行（见 README）
  console.info('[牌谱保存] 已启动 ' + VERSION);
  const hello = () => tip(T('牌谱保存脚本已启动，打开牌谱就会自动保存'));
  if (document.body) hello(); else document.addEventListener('DOMContentLoaded', hello);
})();
