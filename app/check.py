"""检查 LLM 写的结论。这些约束由程序执行，不提供关闭开关；拦下了什么会写进过程记录。

规则是文字层面的，能拦住编造的数字、张冠李戴的数字和把不明显的要素当理由；
拦不住“数字都对但推理牵强”的说法。所以界面始终把重跑数值和讲解放在一起。

事实（facts）始终用内部的中文写法；被检查的文字可以是中、英、日任一种，各有一套词表（LEX）。
"""
import re

from .i18n import T, join, lookup, render

CLEAR = .5
_SKIP = {'牌河', '手牌', '副露', '刚摸到'}   # 这些字段里的数字是牌，不是数值
_LLM = '没法检验的部分'                     # 这一项是 LLM 自己写的，不能拿来证明它后面的说法
_SUIT = {**dict.fromkeys(('m', 'man', '万', '萬', 'マン', 'character', 'characters'), '万'), **dict.fromkeys(('p', 'pin', '饼', '筒', 'ピン', 'dot', 'dots', 'circle', 'circles'), '饼'),
         **dict.fromkeys(('s', 'sou', '索', '条', 'ソー', 'ソウ', 'bamboo', 'bamboos'), '索')}
_KANJI = '一二三四五六七八九'
# 几张连写：1-4万、2・5索、147m
_CJK_TILE = re.compile(r'(?<![\d.])(?:赤|red )?((?:[1-9](?:\s*[-–~、和・/]\s*[1-9])*)|[%s](?=[萬筒索饼万])(?!万[点多]))\s*([万萬饼索筒条]|マン|ピン|ソー|ソウ|[mps](?![a-z]))(?!\d*点)' % _KANJI, re.I)
_EN_TILE = re.compile(r'(?<![\d.,])(?:red )?([1-9](?:(?:\s*(?:[-–/,&]|and|or)\s*|)[1-9])*)[\s-]*(characters?|circles?|bamboos?|dots?|man|pin|sou|[mps])(?![a-z])', re.I)
_NUM = re.compile(r'(?<![\d.])([+\-−－]?)\s*(\d[\d,，]*(?:\.\d+)?)')
_HONOR_MAP = {
    '东': '东#风', '東': '东#风', 'east': '东#风',
    '南': '南#风', 'south': '南#风',
    '西': '西#风', 'west': '西#风',
    '北': '北#风', 'north': '北#风',
    '白': '白#牌', '白板': '白#牌', 'white': '白#牌',
    '发': '发#牌', '發': '发#牌', '发财': '发#牌', 'green': '发#牌',
    '中': '中#牌', '红中': '中#牌', 'red': '中#牌',
}
_TILE_KEYS = {'手牌', '刚摸到', '牌河', '副露', '宝牌', '宝牌指示牌', '选择', 'A', 'B', '牌', '正在决定', '改动'}

LEX = {
    'zh': {
        'tile': _CJK_TILE, 'drop': r'第\s*1\s*局|赤\s*5',
        'honor': r'(?:打|切|留|拆|摸|碰|杠|听|单骑)[到掉出下着过]?\s*([东南西北白发發中])(?=[\s，。、；：！？,.;:!?（()）”」"\'』\]]|$|和|或|与|跟|会|就会|是|更|也|之?后|再|对子|刻子)|(白板|发财|红中)|(?<![一-鿿])([白发發中])(?:牌|对子|刻子?|暗刻|单骑|孤张)|([东南西北])风(?:对子|刻子?|暗刻|单骑|孤张)',
        'count': (r'([一二两三四五六])\s*(?:向听|枚)', dict(zip('一二两三四五六', (1, 2, 2, 3, 4, 5, 6)))),
        'ratio': r'[\d一二三四五六七八九十半两]\s*[成倍](?![立为了功本绩])|一半|[一二三四五六七八九]分之',
        'banned': r'期望值|期待值|正确答案|得点(?!数)|胜率|铳率|和了率|和牌率|百分之|占比',
        'neg': r'不明显|几乎|没什么|没有|不大|很小|微弱|忽略|不成立|无关|不是|并非|看不出|不算',
        'neg_after': r'影响(?:不大|很小|微弱|有限)|几乎没|没(?:有|什么).{0,4}影响|(?:不是|并非|不算|不能算|算不上).{0,6}(?:原因|关键|重点|明显|决定)|不成立|无关|看不出|不明显|不支持',
        'effect': '影响',
        'cause': r'因为|所以|原因|关键|主要|决定|导致|使得|推动|理由成立|影响最大|影响很大|影响明显|起了|起作用|支持进攻|支持防守|让你|让 ?AI|更应该',
        'kita_dora': r'拔北(?:带来|算|给)?的?宝牌|拔的北.{0,6}宝牌|北风宝牌',
        'alias': {'点数状况': ('点数',), '接近终局': ('终局',), '手里的宝牌': ('宝牌',), '自己是亲家': ('自己是亲', '你是亲'), '立直家是亲家': ('立直家是亲',), '副露家是亲家': ('副露家是亲', '鸣牌的那家是亲', '副露的那家是亲'),
                  '下家立直': ('下家的立直',), '对面立直': ('对面的立直', '对家的立直', '对家立直'), '上家立直': ('上家的立直',), '巡目': ('巡数',),
                  '下家副露': ('下家的副露', '下家鸣牌'), '对面副露': ('对面的副露', '对面鸣牌'), '上家副露': ('上家的副露', '上家鸣牌'),
                  '自己拔的北': ('你拔的北', '你拔北', '自己拔北'), '立直家拔的北': ('立直家拔北', '下家拔的北', '上家拔的北', '对手拔的北')},
        'sentence': r'[。；！？\n]', 'clause': r'[，,、：]', 'follow': r'这|它|是', 'gap': 8, 'none': r'没有找到|没找到|看不出',
    },
    'en': {
        'tile': _EN_TILE, 'drop': r'\b(?:east|south|west|north)\s*\d(?:\s*-\s*\d)?\b|\b[eswn]\d(?:-\d)?\b|\bhand 1\b|\b1st\b|\bred fives?\b|\bred 5s?\b',
        'honor': r'\b(?:discard|cut|keep|drop|play|pon|kan|wait(?:ing)? on)\s+(?:the\s+)?(east|south|west|north|white|green|red)(?=\s*(?:[.,;:!?)"”]|$)|\s+(?:and|or|is|was|now|here|first|instead|would|because|since|when|if|over|tiles?)\b)|\b(white|green|red)\s+dragons?\b|\b(east|south|west|north)\s+wind\s+(?:tiles?|pair|triplet|pon)\b',
        'count': (r'\b(one|two|three|four|five|six)[\s-]*(?:shanten|away|tiles?)\b|\b(iishanten|ryanshanten|sanshanten)\b',
                  {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'iishanten': 1, 'ryanshanten': 2, 'sanshanten': 3}),
        'ratio': r'\bhalf (?:of|the|as)\b|\b(?:a|one|two|three)[\s-](?:third|quarter|fifth)s?\b|\btwice\b|\b(?:double|triple)[sd]?\b(?! riichi)|\b(?:[\d.]+|two|three|four|five|several)[\s-]+times\b|\b[\d.]+x\b|\b\w+-?fold\b(?<!push/fold)(?<!push-fold)(?<!\bfold)',
        'banned': r'\bexpected (?:value|score|points)\b|\bEV\b|\b(?:right|correct) answer\b|\bwin(?:ning)? rate\b|\bdeal-?in (?:rate|chance|probability|risk of)\b|\bprobability\b|\bpercent(?:age)?\b|\bproportion\b',
        'neg': r"\bno\b|\bnot\b|n't\b|n’t\b|\bbarely\b|\bhardly\b|\blittle\b|\bnegligible\b|\bunclear\b|\bminor\b|\birrelevant\b|\bwithout\b|\brather than\b|\bnothing\b|\bnor\b|\bneither\b|\bcannot\b",
        'neg_after': r"\b(?:no|little)(?: (?:clear|real|visible|noticeable|significant))? (?:effect|impact|influence)\b|\btoo small\b|\bbarely\b|\bhardly\b|\bnegligible\b|\bunclear\b|\bminor\b|\birrelevant\b|\bnot (?:a |the )?(?:main |key |clear )?(?:reason|factor|cause|driver)\b|(?:does|did|do)(?:n't|n’t| not) (?:\w+ )?(?:matter|drive|explain|change|support|affect)",
        'effect': '(?:effect|impact|influence)',
        'cause': r'\bbecause\b|\bdue to\b|\breasons?\b|\bkey\b|\bmain(?:ly)?\b|\bdecid\w+|\bdecisive\b|\bdriv\w+|\bdrove\b|\bpush(?:es|ed)?\b|\bmakes? (?:you|the ai|it)\b|\bmeans? you\b|\bbiggest\b|\blargest\b|\bmatter(?:s|ed)?\b|\bcaus\w+|\bled to\b|\bleads? to\b|\bshould\b|\bthat\'s why\b|\bso you\b',
        'kita_dora': r'\bkita(?:\s+\w+){0,2}\s+dora\b|\bdora\s+(?:from|gained\s+\w+|by)\s+kita\b',
        'alias': {'点数状况': ('scores', 'your score', 'score situation', 'point situation', 'points', 'third place', 'placement'), '接近终局': ('near the end', 'end of the game', 'late in the game', 'endgame'), '手里的宝牌': ('dora',),
                  '自己是亲家': ('you are dealer', 'you are the dealer', 'your dealership', 'being dealer'), '立直家是亲家': ('riichi player is dealer', 'riichi player is the dealer', "dealer's riichi"), '副露家是亲家': ('calling player is dealer', 'calling player is the dealer', 'player with the calls is the dealer', "dealer's calls"),
                  '下家立直': ("shimocha's riichi", 'riichi from shimocha', 'riichi by shimocha', 'shimocha riichi'), '对面立直': ("toimen's riichi", 'riichi from toimen', 'riichi by toimen', 'toimen riichi'),
                  '上家立直': ("kamicha's riichi", 'riichi from kamicha', 'riichi by kamicha', 'kamicha riichi'),
                  '下家副露': ("shimocha's open hand", "shimocha's melds", 'calls from shimocha', 'calls by shimocha'), '对面副露': ("toimen's open hand", "toimen's melds", 'calls from toimen', 'calls by toimen'),
                  '上家副露': ("kamicha's open hand", "kamicha's melds", 'calls from kamicha', 'calls by kamicha'), '巡目': ('late in the hand', 'late in the round', 'how late it is', 'late turn', 'number of turns', 'turn number', 'is the turn'),
                  '自己拔的北': ('the kita you', 'norths you'), '立直家拔的北': ("opponent's kita", "shimocha's kita", "kamicha's kita")},
        'sentence': r'(?<!\d)\.|\.(?!\d)|[;!?\n]', 'clause': r',|:|—| but | while | whereas ', 'follow': r'(?:this|it|that|which|and this|and it)\b', 'gap': 24,
        'none': r"no clear (?:reason|cause)|(?:not|n't|n’t|no) (?:\w+ )?(?:find|found|tell|explain)|(?:reason|cause) (?:was )?(?:not )?found",
    },
    'ja': {
        'tile': _CJK_TILE, 'drop': r'(?:第\s*)?1\s*局目?|赤\s*5|ドラ\s*5',
        'honor': r'(?:(?<![一-龯])([東南西北白發発])|(?<![一-龯のるたいなだ])(中))(?:切り(?![替換上離])|を切(?!り?[替換])|打ち|単騎|対子|トイツ|暗刻|ポン|カン)',
        'count': (r'([一二三四五六])\s*(?:向聴|枚)|(イーシャンテン|リャンシャンテン|サンシャンテン)',
                  {**dict(zip('一二三四五六', range(1, 7))), 'イーシャンテン': 1, 'リャンシャンテン': 2, 'サンシャンテン': 3}),
        'ratio': r'[\d一二三四五六七八九十数]\s*(?:割|倍|分の)|半分|半数',
        'banned': r'期待値|正解|模範解答|得点|勝率|和了率|アガリ率|あがり率|放銃率|確率|パーセント|割合',
        'neg': r'ない|なかっ|なく|なさ|ません|ほとんど|ほぼ影響|小さ|わずか|不明確|無関係|無視|とは言え|いえず|ず、',
        'neg_after': r'影響.{0,8}(?:ない|ありませ|小さ|わずか|不明確|ほとんど)|(?:理由|原因|決め手).{0,5}(?:ない|ありませ|なりませ|言え|いえ)|はっきりし(?:ない|ませ)|無関係|不明確|ほとんど.{0,4}ない|支持.{0,3}(?:しない|しませ)',
        'effect': '影響',
        'cause': r'ため|ので|だから|原因|理由|決め手|主に|主な|最大|最も|大き|決め|決ま|決定|左右|後押し|効い|効く|べき|させ|せいで|おかげ',
        'kita_dora': r'北抜き(?:による|の)?ドラ|抜いた北(?:による|の)?ドラ|北のドラ',
        'alias': {'点数状况': ('点数',), '接近终局': ('終局', 'オーラス'), '手里的宝牌': ('ドラ',), '自己是亲家': ('自分が親', 'あなたが親'), '立直家是亲家': ('リーチ者が親', '親リーチ', '親のリーチ'), '副露家是亲家': ('副露者が親', '副露している家が親', '親の副露', '親の仕掛け'),
                  '下家立直': ('下家のリーチ', '下家リーチ', '下家立直', '下家の立直'), '对面立直': ('対面のリーチ', '対面リーチ', '対面立直', '対面の立直'), '上家立直': ('上家のリーチ', '上家リーチ', '上家立直', '上家の立直'),
                  '下家副露': ('下家の鳴き', '下家の仕掛け'), '对面副露': ('対面の鳴き', '対面の仕掛け'), '上家副露': ('上家の鳴き', '上家の仕掛け'), '巡目': ('巡目が深', '深い巡目', '巡目の影響', '終盤', '巡目が進', '巡目です', '巡目が理由', '巡目が原因'),
                  '自己拔的北': ('あなたの北抜き', '自分が抜いた北', 'あなたが抜いた北'), '立直家拔的北': ('リーチ者が抜いた北', '下家の北抜き', '上家の北抜き')},
        'sentence': r'[。；！？\n]', 'clause': r'[、，,：]', 'follow': r'これ|それ|この|その', 'gap': 10, 'none': r'見つか(?:ら|りません)|見当たら|分から|わから|判断でき',
    },
}


def tiles(text, lang='zh'):
    """文字里提到的数牌，换成内部写法：{'7万', ...}。1-4万 算 1万 和 4万"""
    out = set()
    for ns, s in LEX[lang]['tile'].findall(text):
        for n in re.findall(f'[1-9{_KANJI}]', ns):
            out.add(str(_KANJI.index(n) + 1 if n in _KANJI else n) + _SUIT[s.lower()])
    return out


def honor_tiles(text, lang='zh', loose=False):
    """文字里明确提到的字牌。只认说得很明白的写法，宁可漏掉：误拦一句会让 LLM 白白重写（“切中张”“其中对面立直”里都没有“中”这张牌）。
    loose=True 用来读事实和玩家自己的话：出现过这个字就算见过"""
    out = set()
    if loose:
        for ch in re.findall(r'[东南西北白发發中]|(?<![A-Za-z])(?:East|South|West|North|White|Green|Red)(?![A-Za-z])', text, re.I):
            if k := _HONOR_MAP.get(ch.lower() if ch.isascii() else ch):
                out.add(k)
        return out
    for m in re.finditer(LEX[lang]['honor'], text, re.I):
        tok = next((g for g in m.groups() if g), '')
        if k := _HONOR_MAP.get(tok.lower() if tok.isascii() else tok):
            out.add(k)
    return out


def _walk(x, key=''):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v, key)
    elif not isinstance(x, bool) and x is not None:
        yield key, x


def _strip(text, round_name, lang):
    """去掉不该当数值看的部分：局名、牌名；把 1.9万点、19.1k 换成完整数字"""
    if round_name:
        text = re.sub(LEX[lang]['drop'], ' ', text.replace(lookup(round_name, lang), ' '), flags=re.I).replace(lookup(round_name.split('局')[0] + '局', lang), ' ')
    number = lambda v: str(round(v)) if abs(v - round(v)) < 1e-6 else str(v)
    if lang == 'en':
        text = re.sub(r'(\d+(?:\.\d+)?)k\b', lambda m: number(float(m[1]) * 1000), text, flags=re.I)
    else:
        text = re.sub(r'(\d+(?:\.\d+)?)\s*[万萬]\s*(\d{1,4})?\s*点', lambda m: number(float(m[1]) * 10000 + int(m[2] or 0)) + '点', text)
    return LEX[lang]['tile'].sub(' ', text)


def _numbers(text):
    """[(符号, 数值, 小数位数, 原文)]"""
    out = []
    for m in _NUM.finditer(text):
        digits = re.sub('[,，]', '', m[2])
        sign = {'': 0, '+': 1}.get(m[1], -1)
        if sign < 0 and re.search(r'[A-Za-z\d]$', text[:m.start()]):
            sign = 0                       # turn-10 里的是连字符，不是负号
        out.append((sign, float(digits), len(digits.partition('.')[2]), m[0].strip('，, ')))
    return out


def _match(sign, value, places, known):
    """小数允许四舍五入到更少位数；整数必须完全一致；写了正负号就要一致"""
    for k in known:
        same = abs(value - abs(k)) < 1e-9 if places == 0 else abs(value - abs(k)) <= .5 * 10 ** -places + 1e-9
        if same and (sign == 0 or k == 0 or (k > 0) == (sign > 0)):
            return True
    return False


def check_text(text, facts, lang='zh', said=''):
    """返回问题列表，空列表表示通过。said：玩家自己写的话，里面的牌和数字可以复述"""
    lex, round_name = LEX[lang], facts.get('局面', {}).get('局', '')
    clear_thr = float(facts.get('要素表', {}).get('明显门槛') or CLEAR)
    known, seen, seen_honor = {CLEAR, clear_thr}, set(), honor_tiles(said, loose=True)
    for code in LEX:                                       # 玩家写牌的习惯不一定跟着界面语言（47s、4-7索）
        seen |= tiles(said, code)
        known |= {n for _, n, _, _ in _numbers(_strip(said, round_name, code))}
    for key, v in _walk({k: v for k, v in facts.items() if k != _LLM}):
        if isinstance(v, str):
            v = str(v)
            seen |= tiles(v) | tiles(v, lang)
            if key in _TILE_KEYS:
                seen_honor |= honor_tiles(v, lang, loose=True)
            if key not in _SKIP:
                known |= {s * n if s else n for s, n, _, _ in _numbers(_strip(v, round_name, 'zh'))}
        elif key not in _SKIP:
            known.add(v)
    bad = []
    extra = sorted(tiles(text, lang) - seen) + sorted(honor_tiles(text, lang) - seen_honor)
    if extra:
        bad.append(T('提到了这一手里没有出现的牌：{x}', x=join(T(x) for x in extra)))
    plain = _strip(text, round_name, lang)
    ratios = [m[0].strip() for m in re.finditer(lex['ratio'], plain, re.I)]
    for sign, v, places, raw in _numbers(plain):
        if not _match(sign, v, places, known):
            bad.append(T('数字 {x} 在给出的事实里找不到', x=raw))
    pattern, words = lex['count']
    for m in re.finditer(pattern, plain, re.I):
        n = next(words[g.lower() if lang == 'en' else g] for g in m.groups() if g)
        if not _match(0, n, 0, known):
            bad.append(T('“{x}”在给出的事实里找不到', x=m[0]))
    bad += [T('用了“{x}”之类没有算过的比例', x=x) for x in ratios]
    bad += [T('不能写“{x}”：这些数值和选择没有这个含义，或者没有算过', x=m[0]) for m in re.finditer(lex['banned'], text, re.I)]
    bad += _check_factors(plain, facts, lang, clear_thr)
    return list({str(x): x for x in bad}.values())


def _check_factors(text, facts, lang, clear_thr=CLEAR):
    lex, values, weak = LEX[lang], {}, []
    text = re.sub(r'\d+\s*巡目', ' ', text)               # “12巡目”说的是现在第几巡，不是“巡目”这个要素。数字在前面已经查过了
    for x in facts.get('要素表', {}).get('各项', []):
        values.setdefault(str(x['要素']), []).extend([x['影响'], x['只去掉它后的合计']])
        if not x['是否明显'] and '注意' not in x:          # 有“注意”的：平均不明显，但只去掉它时变化明显，可以说它起了作用
            weak.append(str(x['要素']))
    for x in facts.get('要素表', {}).get('前提', []):       # 立直当作前提时，它们没有“影响”，只有去掉以后的合计
        values.setdefault(str(x['要素']), []).append(x['只去掉它后的合计'])
        if not x['是否明显']:
            weak.append(str(x['要素']))
    for x in facts.get('检验结果', []):
        for n in map(str, x.get('剥离', [])):
            values.setdefault(n, []).extend(x[k] for k in ('改动前合计', '改动后合计', '变化') if k in x)
        if len(x.get('剥离', [])) == 1 and '要素表' not in facts and not x['是否明显']:
            weak.append(str(x['剥离'][0]))
    bad, said = [], {n: lookup(n, lang) for n in values}
    all_terms = {n: sorted({said[n], *lex['alias'].get(n, ())}, key=len, reverse=True) for n in values}
    no_kita = lambda s: re.sub(lex['kita_dora'], ' ', s, flags=re.I)
    any_of = lambda words: '(?:' + '|'.join(map(re.escape, words)) + ')'
    for name, vs in values.items():                    # 紧跟在要素名后面的小数，必须是这个要素的数
        src = no_kita(text) if name == '手里的宝牌' else text
        plain, few = r'[^\d，。；、！？,;!?\n]{0,%d}?', any_of([said[name]])
        pat = few + plain % lex['gap']
        if short := lex['alias'].get(name):            # “点数”“宝牌”这样的简称不一定指这个要素：“改了点数之后变成 0.85”说的是合计。直接跟着数字，或者说了“影响”才算
            pat = f"(?:{pat}|{any_of(sorted(short, key=len, reverse=True))}(?:{plain % 4}{lex['effect']}{plain % 6})?)"
        for m in re.finditer(pat + r'\s*[（(]?\s*([+\-−－]?)\s*(\d+\.\d+)', src, re.I):
            if any(o != name and any(w.lower() in m[0].lower() for w in ws) for o, ws in all_terms.items()):
                continue                                   # 中间隔着别的要素，数字说的是那一项
            sign = {'': 0, '+': 1}.get(m[1], -1)
            if not _match(sign, float(m[2]), len(m[2].partition('.')[2]), vs):
                bad.append(T('“{x}”和这一项算出来的数值对不上', x=m[0]))
    low, has = (lambda s: s.lower().replace('’', "'")), lambda key, s: re.search(lex[key], s, re.I)
    for sentence in re.split(lex['sentence'], text):
        clauses = re.split(lex['clause'], sentence)
        for i, c in enumerate(clauses):
            after = next((x.strip() for x in clauses[i + 1:] if x.strip()), '')      # “, but”会切出空的一段
            told = c + (' ' + after if re.match(lex['follow'], after, re.I) else '')     # “点数落后，这是主要原因”也算
            negated = bool(has('neg', c)) or bool(after and has('neg_after', after))     # 下半句只有明确否定影响时才算否定，避免“所以没有防守余地”绕过
            for name in weak:
                target = no_kita(c) if name == '手里的宝牌' else c                       # 三麻“拔北带来的宝牌”不能误伤弱要素“手里的宝牌”
                words = (said[name], *lex['alias'].get(name, ()))
                if any(low(a) in low(target) for a in words) and has('cause', told) and not negated:
                    bad.append(T('“{name}”影响不明显（小于 {n}），不能当作原因：{x}', name=T(name), n=clear_thr, x=c.strip()))
    return bad


def says_no_reason(text, lang='zh'):
    return bool(re.search(LEX[lang]['none'], text, re.I))


def allowed_verdicts(results):
    """由重跑结果决定能下哪些结论。results 里每项的“对理由”由程序算出"""
    kinds = [r['对理由'] for r in results if r.get('对理由')]
    if not kinds:
        return ['看不出来']
    if all(k == '符合' for k in kinds):
        return ['支持', '部分支持']
    return ['部分支持'] if '符合' in kinds else ['不支持', '看不出来']      # 有一条不明显或相反，就不能说理由全都成立


def clear_names(facts):
    """可以被称为“起作用”的要素：影响达到 0.5 的，包括只去掉它时达到的"""
    out = [x['要素'] for part in ('各项', '前提') for x in facts.get('要素表', {}).get(part, []) if x['是否明显'] or '注意' in x]
    for x in facts.get('检验结果', []):
        if x['是否明显']:
            out.append(x['改动'])
            if len(x.get('剥离', [])) == 1:
                out.append(x['剥离'][0])
    danger = facts.get('危险的作用')
    if danger and danger['是否明显']:
        out.append(T('{tile}的危险', tile=danger['牌']))
    return list({str(x): x for x in out}.values())
