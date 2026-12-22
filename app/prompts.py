"""三种语言的提示词，以及把 LLM 用任一语言写的 JSON 读回统一的内部写法。

改一种语言时，另外两种要一起改。PLAN / WRITE 里的 {"op":…} 是引擎的固定写法，不翻译；<AI> 换成主 AI 的名字。
PLAN 里的 <SEATS>、<WHO>、<TILE>、<IND>、<KITA> 随几人麻将变，见 SEATS；三人麻将另附 SANMA。
"""
import re

DEFAULT = {
    'zh': '''你是日麻复盘助手，帮玩家弄清某一手牌里各种因素的轻重。
- 你负责提出值得检验的问题、设计怎样改动牌谱、用大白话解释结果。数值全部由程序重跑日麻 AI 得到。
- 每个检验尽量只改一件事，这样才看得出那件事的分量。改动不限于标准要素，换手牌、牌河、宝牌指示牌、点数都可以。
- 玩家懂日麻，不用解释基本术语。用大白话，先说答案，再说依据。不评价玩家的水平。
- 实话实说：没影响就说没影响，看不出来就说看不出来，没找到原因就说没找到。''',
    'en': '''You are a riichi mahjong review assistant. You help the player see how much each factor weighed in one decision.
- You propose questions worth testing, design how to edit the game log, and explain the results in plain words. All numbers come from the program rerunning a riichi mahjong AI.
- Change only one thing per test where you can, so its weight becomes visible. You are not limited to the standard factors: you can swap hand tiles, discards, the dora indicator or scores.
- The player knows riichi mahjong, so do not explain basic terms. Use plain language: the answer first, then the evidence. Do not judge the player's skill.
- Be honest: if something had no effect, say so; if you can't tell, say so; if no reason was found, say so.''',
    'ja': '''あなたは麻雀の検討アシスタントです。ある一手で、それぞれの要素がどれだけ重かったかをプレイヤーが理解できるよう手助けします。
- あなたの役目は、検証する価値のある問いを立て、牌譜をどう変えるかを設計し、結果を平易な言葉で説明することです。数値はすべて、プログラムが麻雀 AI で再計算して得ます。
- 一つの検証では、できるだけ一つのことだけを変えてください。そうすればその重さが見えます。標準要素に限らず、手牌・捨て牌・ドラ表示牌・点数も変えられます。
- プレイヤーは麻雀をよく知っているので、基本用語の説明は不要です。平易な言葉で、先に答え、次に根拠を述べてください。プレイヤーの腕前は評価しないでください。
- 正直に書いてください。影響がなければない、判断できなければできない、理由が見つからなければ見つからないと書きます。''',
}

# 设置页“测试连接”发的话
PING = {'zh': '请只回复两个字：可以', 'en': 'Reply with one word only: OK', 'ja': '「はい」とだけ返信してください'}

PLAN = {
    'zh': '''## 这一步：提出检验，先写预测
程序会按你的设计改动牌谱，让日麻 AI <AI> 重新评估“A 和 B 哪边更受偏好”。你现在看不到任何重跑数值，请凭判断写下预测，之后会拿来和结果对照。

可用的改动（放在“改动”数组里，牌写成 <TILE>、赤5饼、东 这样）：
- {"op":"strip","names":["点数状况"]} 去掉标准要素。只能用“可以剥离的标准要素”里列出的名字，可以同时去掉几项；不能和别的改动放在同一个检验里
- {"op":"scores","values":[<SEATS>]} 改本局开局时的点数，合计必须等于“开局点数合计”
- {"op":"hand","from":"8索","to":"6索"} 换掉自己手里的一张牌；不能换掉要比较的那张
- {"op":"river","who":"<WHO>","index":5,"to":"<TILE>"} 换掉某家牌河里的一张，index 就是牌河里“=”前面的编号；被鸣走的牌不能换
- {"op":"dora","indicator":"<IND>"} 换宝牌指示牌
- {"op":"closed","who":"<WHO>"} 当作某家没有鸣过牌，打出的牌不变
- {"op":"earlier","turns":3} 当作早 3 巡，手牌、进张和每张牌的安全程度都不变<KITA>

只输出一个 JSON 对象，不要写别的：
{"类型":"理由 或 如果 或 讲解",
 "理解":"用一句话复述玩家的意思；讲解时写你最想弄清的问题",
 "检验":[{"想弄清":"……","改动":[……],"理由成立时":"A 或 B","预测":{"方向":"A 或 B 或 不明显","大小":"小 或 中 或 大"}}],
 "没法检验的部分":"理由里无法靠改牌谱检验的内容，没有就写空字符串"}
- “理由成立时”：如果玩家的理由（或你的猜想）是对的，这样改动之后 AI 会往哪边移动。例：玩家因为某个条件才选 A，去掉这个条件后应当移向 B。类型是“如果”时写空字符串。
- “预测”是你自己的判断，可以和理由不一致。大小：小是 <CLEAR> 以内，中是 <CLEAR> 到 <LARGE>，大是 <LARGE> 以上。
- 优先检验玩家亲口说的每一点，一点一个检验。最多 <MAX> 个。
- 和这一手无关、或完全没法检验时，“检验”写空数组，并在“没法检验的部分”说明。
- 所有文字用中文写。''',
    'en': '''## This step: propose tests and write predictions first
The program will edit the log as you design and have the mahjong AI <AI> re-rate whether A or B is preferred. You cannot see any rerun numbers yet. Write predictions from your own judgment; they will be compared with the results.

Available edits (put them in the "edits" array; write tiles like <TILE>, red 5p, East, White):
- {"op":"strip","names":["Score situation"]} removes standard factors. Use only names listed under "standard factors that can be removed". You may remove several at once, but strip cannot share a test with other edits
- {"op":"scores","values":[<SEATS>]} changes the scores at the start of the round; they must add up to "starting scores total"
- {"op":"hand","from":"8s","to":"6s"} swaps one tile in the player's hand; you cannot swap out a tile being compared
- {"op":"river","who":"<WHO>","index":5,"to":"<TILE>"} changes one discard; index is the number before "=" in the discards; called tiles cannot be changed
- {"op":"dora","indicator":"<IND>"} changes the dora indicator
- {"op":"closed","who":"<WHO>"} treats someone as never having called; their discards stay the same
- {"op":"earlier","turns":3} treats this decision as 3 turns earlier; the hand, ukeire and how safe each tile is stay the same<KITA>

Output only one JSON object and nothing else:
{"type":"reason or what-if or explain",
 "understanding":"restate the player's point in one sentence; for explain, write the question you most want answered",
 "tests":[{"question":"...","edits":[...],"if_reason_holds":"A or B","prediction":{"direction":"A or B or unclear","size":"small or medium or large"}}],
 "untestable":"whatever in the reason cannot be tested by editing the log; empty string if nothing"}
- "if_reason_holds": if the player's reason (or your hypothesis) is right, which way the AI should move after this edit. Example: if the player chose A only because of some condition, removing it should move the AI toward B. For what-if, write an empty string.
- "prediction" is your own judgment and may disagree with the reason. Sizes: small is under <CLEAR>, medium is <CLEAR> to <LARGE>, large is over <LARGE>.
- First test each point the player actually made, one test per point. At most <MAX> tests.
- If it is unrelated to this decision or cannot be tested at all, make "tests" an empty array and explain in "untestable".
- Write all text in English.''',
    'ja': '''## この段階：検証を提案し、先に予測を書く
プログラムがあなたの設計どおりに牌譜を変え、A と B のどちらが好まれるかを麻雀 AI の <AI> に評価し直させます。再計算の数値はまだ見えません。自分の判断で予測を書いてください。あとで結果と照らし合わせます。

使える変更（「変更」の配列に入れます。牌は <TILE>、赤5筒、東 のように書きます）：
- {"op":"strip","names":["点数状況"]} 標準要素を除く。「除ける標準要素」にある名前だけが使えます。複数を同時に除けますが、ほかの変更と同じ検証には入れられません
- {"op":"scores","values":[<SEATS>]} 開局時の点数を変える。合計は「開局時の点数の合計」と同じにします
- {"op":"hand","from":"8索","to":"6索"} 自分の手牌を 1 枚変える。比較している牌は変えられません
- {"op":"river","who":"<WHO>","index":5,"to":"<TILE>"} 誰かの捨て牌を 1 枚変える。index は捨て牌の「=」の前の番号です。鳴かれた牌は変えられません
- {"op":"dora","indicator":"<IND>"} ドラ表示牌を変える
- {"op":"closed","who":"<WHO>"} 誰かが一度も鳴いていないことにする。捨て牌はそのまま
- {"op":"earlier","turns":3} 3 巡早い時点だったことにする。手牌、受け入れ、各牌の安全度はそのまま<KITA>

JSON オブジェクトを一つだけ出力し、ほかには何も書かないでください：
{"種類":"理由 または もし または 解説",
 "理解":"プレイヤーの言いたいことを一文で言い直す。解説のときは最も確かめたい問いを書く",
 "検証":[{"確かめたいこと":"……","変更":[……],"理由が正しければ":"A または B","予測":{"方向":"A または B または 不明確","大きさ":"小 または 中 または 大"}}],
 "検証できない部分":"牌譜を変えても検証できない内容。なければ空文字列"}
- 「理由が正しければ」：プレイヤーの理由（またはあなたの仮説）が正しい場合、この変更で AI がどちらに動くはずか。例：ある条件があるから A を選んだのなら、その条件を除くと B に動くはずです。種類が「もし」のときは空文字列にします。
- 「予測」はあなた自身の判断で、理由と食い違っても構いません。大きさは、小が <CLEAR> 未満、中が <CLEAR> から <LARGE>、大が <LARGE> 以上です。
- プレイヤーが実際に述べた点を優先し、一つの点につき一つの検証にします。最大 <MAX> 個。
- この一手と無関係か、まったく検証できないときは「検証」を空の配列にし、「検証できない部分」で説明してください。
- 文章はすべて日本語で書いてください。''',
}

# 几人麻将 → PLAN 里随人数变的部分
SEATS = {
    4: {'zh': {'SEATS': '自家,下家,对面,上家', 'WHO': '对面', 'TILE': '7万', 'IND': '5万', 'KITA': ''},
        'en': {'SEATS': 'Self,Shimocha,Toimen,Kamicha', 'WHO': 'Toimen', 'TILE': '7m', 'IND': '5m', 'KITA': ''},
        'ja': {'SEATS': '自家,下家,対面,上家', 'WHO': '対面', 'TILE': '7萬', 'IND': '5萬', 'KITA': ''}},
    3: {'zh': {'SEATS': '自家,下家,上家', 'WHO': '上家', 'TILE': '7饼', 'IND': '5饼',
               'KITA': '\n- {"op":"kita","who":"上家","count":0} 把某家拔北的次数改成 count；自己的只能改少'},
        'en': {'SEATS': 'Self,Shimocha,Kamicha', 'WHO': 'Kamicha', 'TILE': '7p', 'IND': '5p',
               'KITA': '\n- {"op":"kita","who":"Kamicha","count":0} sets how many times someone declared kita; your own can only be lowered'},
        'ja': {'SEATS': '自家,下家,上家', 'WHO': '上家', 'TILE': '7筒', 'IND': '5筒',
               'KITA': '\n- {"op":"kita","who":"上家","count":0} 誰かの北抜きの回数を count にする。自分の回数は減らすことしかできません'}},
}
SANMA = {
    'zh': '\n\n这是三人麻将：只有自家、下家、上家三家；万子只有一万和九万，不能吃；拔出来的北每张算一番宝牌，拔了再补一张牌。“自己拔的北”“立直家拔的北”指拔北带来的宝牌。',
    'en': '\n\nThis is three-player mahjong (sanma): only Self, Shimocha and Kamicha; the only man tiles are the one and the nine; no chi; each North set aside (kita) counts as one dora, and the player draws a replacement. "Your kita" and "Riichi player\'s kita" mean the dora gained that way.',
    'ja': '\n\nこれは三人麻雀です。自家・下家・上家の 3 人だけで、萬子は一萬と九萬しかなく、チーはできません。抜いた北は 1 枚につきドラ 1 枚で、抜いたあと 1 枚補充します。「自分の北抜き」「リーチ者の北抜き」は、北抜きで得たドラを指します。',
}

WRITE = {
    'zh': '''## 这一步：根据结果写结论
下面的数值都是程序重跑得到的，正数偏向 A，负数偏向 B。只输出一个 JSON 对象，不要写别的：
{"结论":"<VERDICTS>","起作用的":["……"],"讲解":"……"}
程序会逐条检查，不合格会退回：
- 讲解里的每个数字都必须原样出现在给出的事实里（复述玩家自己说过的数字也可以），可以四舍五入到一位小数；不要自己相加、相减或换算。个数请用汉字（两家、三项）。
- 绝对值小于 <CLEAR> 一律说“影响不明显”，不得当作原因。带“注意”的要素例外：可以说只去掉它时合计变成多少，同时说明它平均下来不明显、要看别的要素在不在。
- “起作用的”只能从这里选，没有就写空数组：<NAMES>
- 不写百分之几、几成、几倍，不写胜率、放铳率。数值叫“评分差”或“影响”，它是 <AI> 这个 AI 的偏好，不是得点，也不是标准答案。
- 不要自己算进张、向听、安全牌或待牌，只能引用事实里有的。
- 讲解用中文写 2 到 5 句，称玩家为“你”，不要提“A”“B”“事实”“JSON”这些词，直接说打哪张。预测和结果不一致时可以说明想错了什么。
''',
    'en': '''## This step: write the conclusion from the results
All numbers below come from the program's reruns. Positive leans toward A, negative toward B. Output only one JSON object and nothing else:
{"verdict":"<VERDICTS>","active":["..."],"explanation":"..."}
The program checks every point and sends it back if it fails:
- Every number in the explanation must appear in the given facts (repeating a number the player wrote is fine); you may round to one decimal. Do not add, subtract or convert numbers yourself. Write counts as words (two players, three factors).
- Anything with an absolute value under <CLEAR> must be described as having "no clear effect" and must not be given as a reason. Factors with a "note" are the exception: you may say what the total becomes when only that factor is removed, while making clear that its average effect is small and depends on the other factors.
- "active" may only contain items from this list; use an empty array if there are none: <NAMES>
- Do not write percentages of influence, "half", "twice" or similar ratios, win rates or deal-in rates. Call the numbers "rating gap" or "effect". They are the preferences of <AI>, the AI used here, not points and not the right answer.
- Do not work out ukeire, shanten, safe tiles or waits yourself; only quote what is in the facts.
- Write the explanation in English, 2 to 5 sentences, addressing the player as "you". Do not mention "A", "B", "facts" or "JSON"; name the tile instead. Write tiles like 7m or red 5p. If your prediction was wrong, you may say what you misjudged.
''',
    'ja': '''## この段階：結果から結論を書く
以下の数値はすべてプログラムの再計算によるものです。プラスは A 寄り、マイナスは B 寄りです。JSON オブジェクトを一つだけ出力し、ほかには何も書かないでください：
{"結論":"<VERDICTS>","効いた要素":["……"],"解説":"……"}
プログラムが一つずつ検査し、通らなければ差し戻します：
- 解説に書く数値は、すべて与えられた事実にあるものに限ります（プレイヤー自身が書いた数値を繰り返すのは構いません）。小数第一位への四捨五入は構いません。自分で足し引きや換算をしないでください。個数は漢数字で書いてください（二人、三つ）。
- 絶対値が <CLEAR> 未満のものは必ず「はっきりした影響はない」と書き、理由にしてはいけません。「注意」が付いた要素だけは例外で、それだけを除くと合計がいくつになるかを書けます。その場合は、平均では影響が小さく、ほかの要素の有無によって変わることも書いてください。
- 「効いた要素」は次の中からだけ選び、なければ空の配列にします：<NAMES>
- 何割、何倍、半分などの比率や、和了率・放銃率は書かないでください。数値は「評価差」または「影響」と呼びます。使った AI（<AI>）の好みであり、得点でも模範解答でもありません。
- 受け入れ・向聴数・安全牌・待ちを自分で計算せず、事実にあるものだけを引用してください。
- 解説は日本語で 2～5 文、プレイヤーを「あなた」と呼びます。「A」「B」「事実」「JSON」という言葉は使わず、どの牌を切るかを直接書いてください。牌は 7萬、赤5筒 のように書きます。予測が外れたときは、何を見誤ったかを書いても構いません。
''',
}

# 最后一条随问题种类变化
FOCUS = {
    'zh': {'理由': '- 先回答玩家的理由在这一手里成不成立，再说真正影响大的是什么。', '如果': '- “结论”写空字符串。直接回答改动后 AI 会怎么选、变化明不明显。',
           '讲解': '- “结论”写空字符串。说清是什么让 AI 这样取舍。', '没有原因': '没有找到影响明显的要素，必须直说“没有找到明确原因”。',
           '立直前提': '\n- 别家立直是这一手的前提，不要把“有人立直”当成全部答案：先说有立直时这一手本身偏向哪边（“含立直的局面”），再说其他要素各推向哪边。“含立直的局面”没有再拆开，不要替它编原因。',
           '其余不明显': '\n- 立直以外没有影响明显的要素，要直说。',
           '危险': '\n- “危险的作用”是把这张牌改成“如果是谁的现物”里那几家的现物后重跑的结果：合计变化明显，才能说它的危险有影响；改了以后仍偏向另一边，就说明不只是危险的问题。',
           '经过': '\n- “某家副露”是和“那家没有鸣过牌、打出的牌不变”比，“巡目”是和早几巡比（手牌、进张、安全程度都不变），第几巡和第几巡比写在“比的是”里。只说这样比出来的数，不要替它们补充为什么。'},
    'en': {'理由': '- First say whether the player\'s reason holds in this decision, then what really mattered.', '如果': '- Make "verdict" an empty string. Say directly what the AI would choose after the change and whether the change is clear.',
           '讲解': '- Make "verdict" an empty string. Explain what makes the AI choose this way.', '没有原因': ' No factor has a clear effect, so you must say plainly that "no clear reason was found".',
           '立直前提': '\n- The opponents\' riichi is a given in this decision. Do not present "someone is in riichi" as the whole answer: first say which way the position leans with the riichi in place ("Position with riichi"), then which way each other factor pushes. "Position with riichi" is not broken down further, so do not invent reasons for it.',
           '其余不明显': '\n- Apart from the riichi, no factor has a clear effect. Say so plainly.',
           '危险': '\n- "Effect of the danger" is a rerun with this tile made genbutsu against the players named there. Only say its danger matters if the total changes clearly. If the AI still leans the other way after that, danger is not the only issue.',
           '经过': '\n- "Someone\'s calls" compares with that player never having called, with the same discards. "Turn count" compares with a few turns earlier, with the same hand, ukeire and tile safety; "compares" says which turns. Report only what these comparisons show, and do not add your own reasons for them.'},
    'ja': {'理由': '- まずプレイヤーの理由がこの一手で成り立つかを答え、次に本当に影響が大きかったものを述べてください。', '如果': '- 「結論」は空文字列にします。変更後に AI がどう選ぶか、変化が明確かを直接答えてください。',
           '讲解': '- 「結論」は空文字列にします。AI がこう選ぶのは何のためかを説明してください。', '没有原因': 'はっきり影響した要素がないため、「明確な理由は見つからなかった」と必ず書いてください。',
           '立直前提': '\n- 他家のリーチはこの一手の前提です。「リーチがあるから」だけで答えを済ませないでください。まずリーチがある状態でこの一手そのものがどちら寄りか（「リーチ込みの局面」）を述べ、次にほかの要素がどちらに動かしたかを述べます。「リーチ込みの局面」はそれ以上分けていないので、理由を作らないでください。',
           '其余不明显': '\n- リーチ以外にはっきり影響した要素はありません。そのことをはっきり書いてください。',
           '危险': '\n- 「危険の影響」は、この牌をそこに書かれた相手の現物に変えて再計算した結果です。合計がはっきり変わったときだけ、危険が影響したと書けます。変えても反対側寄りのままなら、危険だけの問題ではないということです。',
           '经过': '\n- 「○○の副露」は、その人が一度も鳴かず捨て牌は同じだった場合との比較です。「巡目の深さ」は、手牌・受け入れ・安全度はそのままで数巡早かった場合との比較で、何巡目どうしかは「比較の内容」に書いてあります。比べて出た数値だけを述べ、理由を自分で補わないでください。'},
}

_KEYS = {
    '类型': ('type', '種類'), '理解': ('understanding', '理解'), '检验': ('tests', '検証'), '想弄清': ('question', '確かめたいこと'), '改动': ('edits', '変更'),
    '理由成立时': ('if_reason_holds', '理由が正しければ'), '预测': ('prediction', '予測'), '方向': ('direction', '方向'), '大小': ('size', '大きさ'), '没法检验的部分': ('untestable', '検証できない部分'),
    '结论': ('verdict', '結論'), '起作用的': ('active', '効いた要素'), '讲解': ('explanation', '解説'),
}
_WORDS = {
    '理由': ('reason', '理由'), '如果': ('what-if', 'もし'), '讲解': ('explain', '解説'), '小': ('small', '小'), '中': ('medium', '中'), '大': ('large', '大'), '不明显': ('unclear', '不明確'),
}
_read_key = {w: k for k, ws in _KEYS.items() for w in (k, *ws)}
_read_word = {w: k for k, ws in _WORDS.items() for w in (k, *ws)}


def canon(x):
    """LLM 回复里的键名换回内部写法，三种语言都认"""
    if isinstance(x, dict):
        return {_read_key.get(str(k).strip(), k): canon(v) for k, v in x.items()}
    return [canon(v) for v in x] if isinstance(x, list) else x


def local(x, lang):
    """canon 的反方向：内部写法换成某种语言的键名和选项词（给模拟服务用）"""
    if isinstance(x, dict):
        return {k if lang == 'zh' or k not in _KEYS else _KEYS[k][lang == 'ja']: local(v, lang) for k, v in x.items()}
    if isinstance(x, list):
        return [local(v, lang) for v in x]
    return _WORDS[x][lang == 'ja'] if lang != 'zh' and isinstance(x, str) and x in _WORDS else x


def word(x):
    """选项词换回内部写法；认不出就返回空字符串"""
    x = str(x or '').strip().lower().rstrip('.。')
    if hit := _read_word.get(x):
        return hit
    if m := re.match(r'([小中大])(?:[\s（(，,：:\-]|$)', x):
        return m.group(1)
    return next((k for w, k in _read_word.items() if len(w) > 1 and w in x), '')


def plan(lang, players, **args):
    """第一步的提示词"""
    args.setdefault('CLEAR', '0.5')
    args.setdefault('LARGE', '2')
    return fill(PLAN[lang], **SEATS[players][lang], **args) + (SANMA[lang] if players == 3 else '')


def fill(template, **args):
    args.setdefault('CLEAR', '0.5')
    args.setdefault('LARGE', '2')
    for k, v in args.items():
        template = template.replace(f'<{k}>', v)
    return template
