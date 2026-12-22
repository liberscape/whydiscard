# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

**“点数状况”算得更准，“立直时切哪张”也能提问了，另外修好了几处问题。** 以前分析过的牌谱要重新分析，才会用上新的算法。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**“点数状况”改了算法，数字会和以前略有不同**
- 去掉这一项的办法是把四家点数拉平。同分的人里谁排第几，规则上由座位决定，AI 也看得到，所以以前的数字里混进了“自己坐在哪个位置”。现在让自己在同分的人里轮流排第一到最后，再取平均。
- 大多数手几乎不变，越接近终局差别越大。只看“单独去掉点数”这一个数：南 4 局里，以前有一成的手差 0.56 以上，现在九成的手差在 0.08 以内。整张要素表的变化更小：南 3、南 4 局的 85 手里，有 3 手某一项的“明显”与否变了，没有一项方向相反。
- 提问检验和手动改条件时，把点数拉平也用同样的算法。三人麻将一样。
- “合计”不变。因为各项要重新分摊，同一手里的其他要素也会跟着变一点。

**新增**
- **“立直时切哪张”可以提问，也可以手动改条件重跑。** 以前这一步只能看，不能问。改动以后手牌不再听牌、或者点数不够立直时，会说明这样改不了。
- **用 Miai 分析东风战时，东 2 局起会单独拆出“接近终局”**，是和东 1 局比。以前东风战里没有这一项。别的 AI 不知道这是东风战，仍然拆不出来。

**更快**
- 用 Mortal 298k 时，要素表的计算时间少了约三分之一；用 Hakugin 时少了一成多。提问和改条件时，等 AI 重新评估的时间大约是原来的四分之一（等 LLM 回答的时间不变）。

**修好的问题**
- LLM 回答到一半断线时，以前整次提问只显示“程序内部出错”，已经算好的结果也丢了。现在会改用程序按数值写的说明，结果都留着。设置里的“测试连接”碰到断线，也会说清楚原因。
- 从天凤链接下载牌谱，传到一半断线时，以前会显示看不懂的报错，或者把不完整的牌谱当成完整的。现在会提示连不上。
- LLM 的讲解说错原因时，有几种写法以前拦不住，例如“对面的立直”“对家立直”。现在三种语言都补上了。
- LLM 装在局域网里的另一台电脑上时，用电脑名（例如 `http://nas:11434`）、`.lan` 或 Tailscale 的地址，以前会要求改用 https。现在可以直接用，也可以不填 key。
- 同时开着超过 5 份分析时，以前先收走最早打开的，哪怕你正在来回看它，再打开就要多等一会儿。现在先收走最久没看的。

**以前分析过的牌谱**
- 照原样保留，数字不会变。想用新的算法，打开那份牌谱，在“设置 → 失误、对比与时间轴”里点“用新的设置重新分析这份牌谱”。

**已知的问题**
- “某家副露”量的是“鸣过牌”的全部影响，没有再分成速度、打点和役种。去掉副露以后，亮出来的牌就看不见了，个别字牌的安全程度、进张的剩余张数会差一两张。
- 大明杠、加杠之后打出的那张牌，别家决定鸣不鸣时，AI 还没有算上刚翻开的新宝牌。
- 天凤对局结束时场上还剩下的立直棒会加给第一名，软件显示的点数没有加。
- 大三元、大四喜包牌的那一局，算不出役种和番数，会写明“和牌谱里的对不上”。点数变化是对的。
- 用 Miai 分析时，它的数值整体偏大，个别很小的影响也可能被标成明显。
- 其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

**验证到什么程度**
- “点数状况”的数字来自 AI 自我对局里的攻防难局：各局 70 手、南 4 局 70 手，和“每种名次都完整算一遍”逐手比过。
- 提速前后，1064 个局面的 AI 评分逐个比过，完全相同。
- 在全新的 Windows 11 里测过全新安装和从 0.6.0 升级。

**还没有验证的**
- 上面的数字都来自 AI 自我对局，没有用真人的牌谱统计过。
- 东风战的“接近终局”只用改写成东风战的示例牌谱测过，没有用真实的东风战测过。
- 向 LLM 提问的部分（包括断线）只用模拟服务测过，没有用真实的 LLM 重新测。
- PyTorch 运行环境的安装，这次没有重新测；相关的代码没有改。
- 没有在 Windows 10 上测过。雀魂的国际服和日服没有试过，也还没有在雀魂网页里实际保存过三人牌谱。天凤 Windows 版实际存下的 `.mjlog` 文件也还没有试过。

拆得不合理的手，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们是哪一局第几巡、你觉得哪一项不对。

从更早的版本升级的，请也看一下 [0.6.0](https://github.com/liberscape/whydiscard/releases/tag/v0.6.0)（“手里的宝牌”算得更准）、[0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0)（单独拆出“某家副露”和“巡目”）、[0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（支持天凤牌谱）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（修好一批界面问题）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素表更准，部分牌谱要重新导入）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。

### 安装

**需要**：Windows 10（1809 以上）或 Windows 11，64 位；支持 AVX2 的 CPU（2013 年以后的大多数 Intel 和 AMD）；约 600 MB 硬盘空间。不用安装 Python 或别的东西，也不需要管理员权限。

1. 下载上面的安装包，双击运行。
2. 第一次打开时，按界面上的说明下载 AI 的权重（四人 125 MB，三人 95 MB，放一种就能开始），拖进窗口。权重由别人训练，不能随本软件分发。
3. 点“没有牌谱？先看示例”试一下；要复盘自己的对局，按主页的“怎么从雀魂保存牌谱”或“怎么从天凤导入牌谱”做。

**Windows 弹出蓝色的“Windows 已保护你的电脑”？** 这是因为安装包没有买代码签名证书（每年要花钱，本项目不收费），Windows 对没见过的程序都会这样提示。点“更多信息”→“仍要运行”即可。不放心的话：
- 核对安装包的 SHA-256，应当和上面的一致。在 PowerShell 里运行：`Get-FileHash {file}`
- 全部源码都公开，可以自己编译（见 README 的“从源码运行”）。

**请注意**：用脚本读取雀魂牌谱，雀魂官方未必认可，可能有账号风险。只用于赛后复盘。数值反映所用 AI 的偏好，不是标准答案。

**开发中使用了 AI**：本软件的代码、文档和翻译大部分是在人的指导下由 AI 编写的，英文和日文还没有经过母语者校对。已知的限制写在 README 里。发现错误请到 Issues 告诉我们。

</details>

<details>
<summary><b>English</b> (click to open)</summary>

Other AIs tell you what to discard. This one tells you why. A **post-game** review app for riichi mahjong. Free and open source, and it always will be.

### What changed in {version}

**"Score situation" is measured more accurately, you can now ask about the choice of riichi tile, and several problems are fixed.** Games you analyzed before must be analyzed again to use the new method. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**"Score situation" uses a new method, so numbers will differ slightly from before**
- This factor is removed by giving all four players the same score. The rules then rank tied players by seat, and the AI can see that, so your seat used to leak into the number. Now you take each place among the tied players in turn, from first to last, and the results are averaged.
- Most decisions barely change. The difference grows toward the end of the game. Looking only at "remove just the scores": in South 4, a tenth of the decisions used to be off by 0.56 or more, and now 90% are within 0.08. Whole charts change less: among 85 decisions in South 3 and South 4, 3 had a factor that gained or lost its "clear" mark, and no factor changed direction.
- Levelling the scores in a question or in a manual rerun uses the same method. Three-player games work the same way.
- The total stays the same. Because it is divided again, the other factors of the same decision also change a little.

**New**
- **You can ask about the choice of riichi tile, and rerun it with changed conditions.** Before, you could only look at this step. If a change leaves the hand not tenpai, or without enough points for riichi, the app tells you that the change is not possible.
- **When Miai analyzes an east-only game, "Endgame timing" is broken out from East 2 on**, compared with East 1. Before, east-only games never had this factor. The other AIs do not know that a game is east-only, so for them it still cannot be separated.

**Faster**
- With Mortal 298k, factor charts take about a third less time to compute; with Hakugin, somewhat over a tenth less. For questions and manual reruns, waiting for the AI to re-evaluate takes about a quarter of the time it did. Waiting for the LLM's reply takes as long as before.

**Fixed**
- If the connection dropped halfway through the LLM's reply, the whole question ended with "Internal error" and the finished results were lost. Now the app keeps the results and writes the explanation itself from the numbers. "Test connection" in the settings also explains a dropped connection properly.
- If the connection dropped while a Tenhou link was downloading, the app showed an unclear error or treated the incomplete log as complete. Now it says that it could not connect.
- When the LLM names the wrong cause, a few wordings used to slip through the check, such as "riichi by Toimen". They are now covered in all three languages.
- If your LLM runs on another computer in your home network, addresses with a computer name (such as `http://nas:11434`), `.lan` or Tailscale used to be rejected with a request to use https. Now they work, and the key can be left empty.
- With more than 5 analyses open, the app used to put away the one opened first, even if you kept going back to it, and reopening it took a moment. Now it puts away the one you have not looked at for the longest time.

**Games you analyzed before**
- They are kept as they were, and their numbers do not change. To use the new method, open the game and click "Re-analyze this log with the new settings" under Settings → Mistakes, comparison and timeline.

**Known issues**
- "Someone's calls" measures the whole effect of having called. It is not divided further into speed, value and yaku. Once the calls are removed, the tiles in them are no longer visible, so the safety of a few honor tiles and the number of tiles left to draw can differ by one or two.
- After an open kan or an added kan, when other players decide whether to call the next discard, the AI does not yet count the newly revealed dora.
- Riichi sticks left on the table at the end of a game go to first place on Tenhou. The scores shown in the app do not include them.
- In a round where a player is liable for Big Three Dragons or Big Four Winds (pao), the yaku and han cannot be worked out, and the app says that they do not match the log. The change in points is correct.
- Miai's values are larger overall, so when you use it, a few very small effects may be marked as clear.
- Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

**What has been checked**
- The "Score situation" figures come from push/fold spots in AI self-play: 70 decisions from all rounds and 70 from South 4, each compared with computing every place in full.
- The AI's ratings of 1064 positions before and after the speedup were compared one by one and are identical.
- A new installation and an upgrade from 0.6.0, each on a clean Windows 11.

**Not verified yet**
- All the figures above come from AI self-play, not from games between people.
- "Endgame timing" in east-only games was only tested with the example log rewritten as an east-only game, not with a real one.
- The LLM feature, including dropped connections, was tested only with a simulated service, not with a real LLM.
- Installing the PyTorch runtime was not tested again for this release; the code for it has not changed.
- The app has not been tested on Windows 10. The Mahjong Soul script has not been tried on the international or Japanese servers, and no three-player game has yet been saved from the actual Mahjong Soul page. `.mjlog` files actually saved by the Tenhou Windows app have not been tried either.

If a breakdown looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues) and tell us the round, the turn and which factor seems off.

If you are upgrading from an earlier version, please also read the notes for [0.6.0](https://github.com/liberscape/whydiscard/releases/tag/v0.6.0) (more accurate "Dora in hand"), [0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0) (calls and turn count as separate factors), [0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0) (Tenhou logs), [0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2) (many interface fixes), [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1) (more accurate factor charts; some logs need to be imported again), [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key.

### Installation

**Requirements**: 64-bit Windows 10 (1809 or later) or Windows 11; a CPU with AVX2 (most Intel and AMD CPUs made after 2013); about 600 MB of disk space. You do not need Python, any other software or administrator rights.

1. Download the installer above and run it.
2. The first time you open the app, follow the steps on screen to download the AI weights (125 MB for four-player games, 95 MB for three-player games; one is enough to start) and drop the file into the window. Other people trained the weights, so they are not distributed with this app.
3. Click "No log yet? Try the sample" to look around. To review your own games, see "How to save a log from Mahjong Soul" or "How to open a log from Tenhou" on the home page.

**Windows shows a blue "Windows protected your PC" screen?** The installer has no code signing certificate, which costs money every year, and this project takes none. Windows shows this screen for any program it has not seen often. Click "More info", then "Run anyway". If you want to be sure:
- Check that the SHA-256 of the installer matches the one above. In PowerShell: `Get-FileHash {file}`
- All source code is public, so you can build it yourself (see "Run from source" in the README).

**Please note**: Mahjong Soul may not approve of reading its game records with a script, so there may be a risk to your account. For reviewing finished games only. The numbers show the preferences of the AI in use, not the correct answer.

**Made with the help of AI**: most of the code, documents and translations were written by AI under human direction, and the English and Japanese texts have not been checked by native speakers yet. Known limits are listed in the README. If you find a mistake, please open an issue.

</details>

<details>
<summary><b>日本語</b>（クリックで開く）</summary>

ほかの AI は「何切る」を教えます。これは「なぜ切る」を教えます。リーチ麻雀の**対局後**の検討ソフトです。無料のオープンソースで、今後も無料です。

### {version} の変更点

**「点数状況」をより正確に測れるようになり、「リーチ宣言牌の選択」にも質問できるようになりました。いくつかの問題も直しました。** 以前に解析した牌譜で新しい計算を使うには、もう一度解析してください。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**「点数状況」の計算方法を変えたため、数値が以前と少し変わります**
- この要素は、四人の点数を同じにすることで除きます。同点の人の順位はルール上は席順で決まり、AI にもそれが見えるため、これまでの数値には「自分がどの席にいるか」が混ざっていました。今は、同点の中で自分が 1 番目から最後までを順番に取るようにして、平均します。
- ほとんどの場面ではほぼ変わりません。終局に近いほど差が出ます。「点数だけを除く」数値で見ると、南4局では以前は 1 割の場面で 0.56 以上ずれていましたが、今は 9 割が 0.08 以内です。要素グラフ全体の変化はもっと小さく、南3局・南4局の 85 の場面のうち、いずれかの要素の「はっきりしている」かどうかが変わったのは 3 つで、向きが逆になった要素はありません。
- 質問の検証や、手動で条件を変えるときに点数を同じにする場合も、同じ計算を使います。三人麻雀も同じです。
- 合計は変わりません。配分し直すため、同じ場面のほかの要素も少し変わります。

**新しくできること**
- **「リーチ宣言牌の選択」にも質問でき、条件を変えた再計算もできます。** これまでは見るだけでした。変更すると手牌がテンパイしなくなる場合や、リーチに必要な点数が足りない場合は、変更できないことを知らせます。
- **Miai で東風戦を解析すると、東2局から「終局の近さ」を個別に分けて示します**（東1局との比較）。これまで東風戦にはこの要素がありませんでした。ほかの AI は東風戦だと知らないので、今も分けられません。

**速くなりました**
- 要素グラフの計算時間は、Mortal 298k で約 3 分の 1、Hakugin で 1 割あまり短くなりました。質問や条件変更で AI の再評価を待つ時間は、およそ 4 分の 1 になりました（LLM の返答を待つ時間は変わりません）。

**直した問題**
- LLM の返答の途中で接続が切れると、質問全体が「内部エラー」になり、計算済みの結果も失われていました。今は結果を残し、数値をもとにソフトが説明を書きます。設定の「接続テスト」でも、接続が切れたときに理由がわかるようになりました。
- 天鳳のリンクから牌譜を読み込む途中で接続が切れると、わかりにくいエラーが出たり、途中までの牌譜を完全なものとして扱ったりしていました。今は接続できなかったことを知らせます。
- LLM の解説が原因を取り違えたとき、「対面立直」など一部の書き方が検査をすり抜けていました。三つの言語とも対応しました。
- LLM を家の別の PC で動かしている場合、PC 名（`http://nas:11434` など）、`.lan`、Tailscale のアドレスを入れると、https を使うよう求められていました。今はそのまま使え、キーも空欄でかまいません。
- 解析を 5 つより多く開くと、最初に開いたものから片づけていたため、何度も見返している牌譜でも開き直しに少し時間がかかりました。今は、いちばん長く見ていないものから片づけます。

**以前に解析した牌譜**
- そのまま残り、数値も変わりません。新しい計算を使うには、その牌譜を開き、「設定 → ミス・比較・タイムライン」の「新しい設定でこの牌譜を解析し直す」を押してください。

**わかっている問題**
- 「○○の副露」は、鳴いたことの影響全体を測ったもので、速度・打点・役には分けていません。副露を除くと、さらした牌が見えなくなるため、一部の字牌の安全度や、受け入れの残り枚数が 1〜2 枚ずれることがあります。
- 大明槓・加槓のあとに切られた牌を鳴くかどうかの判断では、めくられたばかりの新ドラを AI がまだ数えていません。
- 対局終了時に場に残ったリーチ棒は、天鳳では 1 位のものになりますが、本ソフトの点数には含まれていません。
- 大三元・大四喜の責任払い（包）があった局では、役と翻数を計算できず、牌譜と一致しないと表示します。点数の増減は正しく表示されます。
- Miai は数値が全体に大きいため、ごく小さな影響が「はっきりしている」と表示されることがあります。
- そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

**確認したこと**
- 「点数状況」の数値は、AI の自己対局から選んだ押し引きの難所（全体から 70、南4局から 70）で、すべての順位を完全に計算した場合と一つずつ比べたものです。
- 高速化の前後で、1064 の局面の AI の評価を一つずつ比べ、完全に同じでした。
- まっさらな Windows 11 で、新規インストールと 0.6.0 からの更新を確認しました。

**まだ確認していないこと**
- 上の数値はすべて AI の自己対局のもので、人の対局の牌譜では集計していません。
- 東風戦の「終局の近さ」は、サンプルの牌譜を東風戦に書き換えたものでしか試していません。実際の東風戦では確認していません。
- LLM への質問機能（接続が切れた場合も含む）は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- PyTorch 実行環境のインストールは、今回は確認し直していません。関係するコードは変えていません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したことも、天鳳の Windows 版で実際に保存した `.mjlog` ファイルを試したこともまだありません。

おかしな分け方を見つけたら、[Issues](https://github.com/liberscape/whydiscard/issues) で、何局の何巡目か、どの要素がおかしいと思うかを知らせてください。

以前の版から更新する場合は、[0.6.0](https://github.com/liberscape/whydiscard/releases/tag/v0.6.0)（「手牌のドラ」がより正確に）、[0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0)（副露と巡目を別の要素に）、[0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（天鳳の牌譜に対応）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（画面まわりの修正）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素グラフがより正確に。一部の牌譜は読み込み直しが必要）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。

### インストール

**必要なもの**：64 ビット版の Windows 10（1809 以降）または Windows 11、AVX2 対応の CPU（2013 年以降の Intel・AMD ならほとんど対応）、約 600 MB の空き容量。Python などのインストールも管理者権限も要りません。

1. 上のインストーラーをダウンロードして実行します。
2. 初めて開いたら、画面の手順に従って AI の重み（四人麻雀用 125 MB、三人麻雀用 95 MB。どちらか一方で始められます）をダウンロードし、ウィンドウにドラッグします。重みはほかの方が学習したもので、本ソフトには同梱していません。
3. まずは「牌譜がない場合はサンプルを見る」をお試しください。自分の対局を検討するには、ホームの「雀魂の牌譜を保存するには」か「天鳳の牌譜を読み込むには」をご覧ください。

**青い画面で「Windows によって PC が保護されました」と出たら？** 毎年費用のかかるコード署名証明書を取得していないためです（本ソフトは無料です）。Windows は、まだあまり使われていないプログラムにこの画面を出します。「詳細情報」→「実行」を押すと進めます。心配な場合は：
- インストーラーの SHA-256 が上の値と同じか確認してください。PowerShell で：`Get-FileHash {file}`
- ソースコードはすべて公開しているので、自分でビルドできます（README の「ソースから実行」）。

**ご注意**：スクリプトで雀魂の牌譜を読み取ることを雀魂の運営が認めているとは限らず、アカウントに影響する可能性があります。対局後の検討専用です。数値は使用している AI の好みであり、正解ではありません。

**開発に AI を使用しています**：本ソフトのコード、文書、翻訳の大部分は、人の指示のもとで AI が書いたものです。英語と日本語は、まだ母語話者の確認を受けていません。わかっている制限は README に書いてあります。間違いを見つけたら、Issues でお知らせください。

</details>
