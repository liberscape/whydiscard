'use strict';
// 和牌的役、番、符。牌谱里只有和了哪张、点数怎么变，役种由手牌和场况算出来，再拿点数变化核对；对不上就不给。
// 里宝牌：雀魂脚本 0.4.0 起会记下指示牌；以前的牌谱没有，从点数反推有几张，满贯以上可能只推得出一个范围
const { Util, rule } = require('@kobalab/majiang-core');
const RULE = rule(), // 和雀魂一致：连风雀头 4 符、没有切上满贯、有双倍役满和累计役满
  /** 这份牌谱算役用的规则。天凤没有双倍役满，另有不许食断的房间，其余相同 */
  ruleOf = j => (j.site == 'tenhou' ? rule({ 'ダブル役満あり': false, 'クイタンあり': j.kuitan !== false }) : RULE);
const NAME = {
  立直: '立直#役',
  ダブル立直: '双立直',
  一発: '一发',
  海底摸月: '海底摸月',
  河底撈魚: '河底捞鱼',
  嶺上開花: '岭上开花',
  槍槓: '抢杠',
  天和: '天和',
  地和: '地和',
  門前清自摸和: '门前清自摸和',
  '翻牌 白': '役牌 白',
  '翻牌 發': '役牌 发',
  '翻牌 中': '役牌 中',
  平和: '平和',
  断幺九: '断幺九',
  一盃口: '一杯口',
  三色同順: '三色同顺',
  一気通貫: '一气通贯',
  混全帯幺九: '混全带幺九',
  七対子: '七对子',
  対々和: '对对和',
  三暗刻: '三暗刻',
  三槓子: '三杠子',
  三色同刻: '三色同刻',
  混老頭: '混老头',
  小三元: '小三元',
  混一色: '混一色',
  純全帯幺九: '纯全带幺九',
  二盃口: '二杯口',
  清一色: '清一色',
  国士無双: '国士无双',
  国士無双十三面: '国士无双十三面',
  四暗刻: '四暗刻',
  四暗刻単騎: '四暗刻单骑',
  大三元: '大三元',
  小四喜: '小四喜',
  大四喜: '大四喜',
  字一色: '字一色',
  緑一色: '绿一色',
  清老頭: '清老头',
  四槓子: '四杠子',
  九蓮宝燈: '九莲宝灯',
  純正九蓮宝燈: '纯正九莲宝灯',
  ドラ: '宝牌#役',
  赤ドラ: '赤宝牌',
  裏ドラ: '里宝牌',
};
const named = n => NAME[n] || (n[0] == '場' ? '场风' : '自风#役');
const LIMIT = { 2000: '满贯', 3000: '跳满', 4000: '倍满', 6000: '三倍满', 8000: '役满' };
const up = x => Math.ceil(x / 100) * 100;

/** 基本点 */
const basic = (fu, han) => (han >= 13 ? 8000 : han >= 11 ? 6000 : han >= 8 ? 4000 : han >= 6 ? 3000 : Math.min(fu << (2 + han), 2000));
/** 和了的点数，不含本场和立直棒 */
const total = (base, dealer, tsumo) => (!tsumo ? up(base * (dealer ? 6 : 4)) : dealer ? up(base * 2) * 3 : up(base * 2) + up(base) * 2);

/** 立直、一发、岭上这些看经过的条件。l 是和牌的那家 */
function situation(ev, l, tsumo, left) {
  let calm = true, // 还没有人鸣牌或开杠
    lizhi = 0,
    yifa = false,
    discards = 0;
  for (const m of ev) {
    if (m.dapai && m.dapai.l == l) {
      yifa = /\*/.test(m.dapai.p);
      if (yifa) lizhi = calm && !discards ? 2 : 1;
      discards++;
    } else if (m.fulou || m.gangzimo) yifa = false; // 加杠被抢时还没有摸岭上牌，一发仍然有效
    if (m.fulou || m.gang) calm = false;
  }
  const last = ev.filter(m => !m.kaigang).pop(),
    lingshang = tsumo && !!last.gangzimo;
  return {
    lizhi,
    yifa,
    lingshang,
    qianggang: !tsumo && !!last.gang,
    haidi: left > 0 || lingshang ? 0 : tsumo ? 1 : 2,
    tianhu: calm && tsumo && !discards ? (l == 0 ? 1 : 2) : 0,
  };
}

/** 一家的和牌。board 是和牌时的牌桌，got 是这一家的点数变化，extra 是其中本场和立直棒的部分；对不上时返回 null */
function score(board, round, { l, tsumo, tile, from }, got, extra) {
  const s = situation(round.ev, l, tsumo, board.shan.paishu),
    known = s.lizhi && round.ura && round.ura.length ? round.ura.slice(0, board.shan.baopai.length) : null;
  const param = Util.hule_param({ rule: round.rule || RULE, zhuangfeng: board.zhuangfeng, menfeng: l, ...s, baopai: board.shan.baopai, fubaopai: known });
  const r = Util.hule(board.shoupai[l].clone(), tsumo ? null : tile + '_+=-'[(4 + from - l) % 4], param);
  if (!r || !r.defen) return null;
  const want = got - extra,
    yaku = r.hupai.map(h => ({ name: named(h.name), han: typeof h.fanshu == 'number' ? h.fanshu : 0, double: h.fanshu == '**' }));
  if (r.damanguan) return r.defen == want ? { yaku, limit: '役满', times: r.damanguan, points: r.defen } : null;
  const fits = [];
  for (let n = 0; n <= (s.lizhi && !known ? 12 : 0); n++) if (total(basic(r.fu, r.fanshu + n), l == 0, tsumo) == want) fits.push(n);
  if (!fits.length) return null;
  const lo = fits[0],
    hi = fits[fits.length - 1],
    han = r.fanshu + lo;
  if (hi) yaku.push({ name: '里宝牌', han: lo, upto: hi });
  return { yaku, han, upto: r.fanshu + hi, fu: r.fu, limit: han >= 13 ? '累计役满' : LIMIT[basic(r.fu, han)] || null, points: want };
}

/** 这一局每个和牌的人，和 round.res.win 同一顺序 */
function scores(board, round) {
  const last = round.ev.filter(m => m.dapai || m.gang).pop(),
    from = last && (last.dapai || last.gang).l,
    at = w => (w.seat - round.J + 4) % 4;
  const head = round.res.win.reduce((x, y) => ((at(y) - from + 4) % 4 < (at(x) - from + 4) % 4 ? y : x)); // 两家荣和时，本场和立直棒归离放铳者最近的下家
  return round.res.win.map(w => {
    const extra = w.tsumo || w == head ? board.changbang * 300 + board.lizhibang * 1000 : 0;
    return score(board, round, { l: at(w), tsumo: w.tsumo, tile: w.pai[1] + w.pai[0], from }, round.res.delta[w.seat], extra);
  });
}
module.exports = { scores, ruleOf, NAME, named, basic, up, LIMIT };
