# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

**要素表现在能单独拆出“某家副露”和“巡目”了，四人、三人都有。** 以前这两项混在“局面本身”里，看不出来。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**新拆出来的两项**
- **某家副露**：那家如果没有鸣过牌、打出的牌不变，AI 会怎么选。副露两组以上才单独算一项，每家分开算。
- **巡目**：如果现在还早几巡，手牌、进张和每张牌的安全程度都不变，AI 会怎么选。第 9 巡以后才算，图下面会写明是第几巡和第几巡比。
- 有人立直的难局里，以前有 42% 找不到立直以外的明显要素，现在是 27%。

**攻防难局变多了**
- 没有人立直、但有一家副露三组以上时，现在也会自动拆解，并显示每张牌的危险度，还会算“这张牌如果是那家的现物”。

**数字会和以前不一样**
- 重新分析同一份牌谱时，合计不变，但原来的各项会重新分摊，一般只差 0.3 以内。
- 以前分析过的牌谱照原样保留，不会重算。想看新的两项，打开那份牌谱，在“设置 → 失误、对比与时间轴”里点“用新的设置重新分析这份牌谱”。
- 要素表的计算时间大约是以前的 1.8 倍（三人 1.5 倍）。用 Mortal 或 Hakugin 时感觉不大，用 Miai、Akochan 这类慢的 AI 时会明显变久。

**可以关掉**
- “设置 → 失误、对比与时间轴”里多了两个开关：“拆开副露和巡目”“副露三组以上也算攻防难局”。都关掉就和 0.4.0 一样。它们对以后分析的牌谱有效。

**提问和自己改条件**
- 现在可以检验“因为他副露了三组”“因为已经到了后半巡”这样的理由，LLM 能用两种新的改法：去掉某家的副露、当作早几巡。
- 在“设置 → 高级”里打开了“改条件重跑”的，也能选这两种。

**很少碰到的小改动**
- 右边一栏拖得很窄时，要素表上方的“支持……”不再挤成一列字，下面也不再多出横向滚动条。
- 设置里的“这张牌的危险起了多大作用”，说明改成“对方的现物”，因为对方可能是副露的那家。
- 英文、日文设置页里“要素表”的标题改成了和说明书一致的叫法。

**已知的问题**
- “某家副露”量的是“鸣过牌”的全部影响，没有再分成速度、打点和役种。去掉副露以后，亮出来的牌就看不见了，个别字牌的安全程度、进张的剩余张数会差一两张。
- 少数手找不到干净的拆法，这时没有“某家副露”或“巡目”这一项。
- 大明杠、加杠之后打出的那张牌，别家决定鸣不鸣时，AI 还没有算上刚翻开的新宝牌。
- 天凤对局结束时场上还剩下的立直棒会加给第一名，软件显示的点数没有加。
- 大三元、大四喜包牌的那一局，算不出役种和番数，会写明“和牌谱里的对不上”。点数变化是对的。
- Windows 里显示网页的组件 WebView2 装了却启动不了时，软件只有一个空白窗口，没有提示。这时可以在命令行里用 `WhyDiscard.exe --browser` 改用浏览器打开。
- 用 Miai 分析时，它的数值整体偏大，个别很小的影响也可能被标成明显。
- 其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

**验证到什么程度**
- 用 AI 自我对局里的 1238 个四人难局、419 个三人难局试过：只用单项结果相加，预测含有这两项的组合里 AI 是进攻还是防守，四人对 95.5%（5992 种组合），三人对 96.7%（3387 种）。当作它们没有影响，是 83.7% 和 88.1%。换一种拆法，影响明显的手里方向一致的在 94% 以上。
- 逐手核对过约 1.5 万手：除了上面写的一两张，手牌、进张和安全程度都没有被改坏。
- 在全新的 Windows 11 里测过全新安装和从 0.4.0 升级，并在没有装过 Python 的 Windows 11 里实际装了一次 PyTorch 运行环境（CPU 版）。

**还没有验证的**
- 上面的数字都来自 AI 自我对局，没有用真人的牌谱统计过。这批对局里副露偏多，真人牌谱里“没有人立直的难局”会更少。
- 向 LLM 提问的部分只用模拟服务测过，没有用真实的 LLM 重新测。
- 显卡版的 PyTorch 运行环境，这次没有重新装过。
- 没有在 Windows 10 上测过。雀魂的国际服和日服没有试过，也还没有在雀魂网页里实际保存过三人牌谱。天凤 Windows 版实际存下的 `.mjlog` 文件也还没有试过。

拆得不合理的手，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们是哪一局第几巡、你觉得哪一项不对。

从更早的版本升级的，请也看一下 [0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（支持天凤牌谱）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（修好一批界面问题）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素表更准，部分牌谱要重新导入）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。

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

**The factor chart can now separate each player's calls and the turn count, in four-player and three-player games.** Until now both were hidden inside "position itself". **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**The two new factors**
- **Someone's calls** (for example "Shimocha's calls"): what the AI would choose if that player had never called and their discards were the same. It becomes a separate factor from two calls on, for each player.
- **Turn count**: what the AI would choose a few turns earlier, with the same hand, the same ukeire and the same safety for every tile. It is used from turn 9 on, and a note below the chart says which two turns are compared.
- Among push/fold spots with a riichi on the table, 42% used to show no clear factor besides the riichi. Now it is 27%.

**More push/fold spots**
- When nobody is in riichi but one player has three or more calls, the decision is now broken down automatically too. The app shows how dangerous each tile is and checks "what if this tile were genbutsu against that player".

**Some numbers will differ from before**
- If you analyze the same log again, the total stays the same, but it is divided among more factors. The old factors usually change by less than 0.3.
- Games you analyzed before are kept as they were and are not recomputed. To see the new factors, open the game and click "Re-analyze this log with the new settings" under Settings → Mistakes, comparison and timeline.
- Factor charts take about 1.8 times as long to compute (1.5 times for three-player games). You will hardly notice with Mortal or Hakugin, but slow AIs such as Miai and Akochan take noticeably longer.

**You can turn them off**
- There are two new switches under Settings → Mistakes, comparison and timeline: "Separate out calls and turn count" and "Three or more calls also count as push/fold". With both off, the app works as it did in 0.4.0. They apply to logs you analyze from then on.

**Questions and your own changes**
- You can now test reasons such as "because he had three calls" or "because it was late in the hand". The LLM can use two new changes: removing a player's calls, and making it a few turns earlier.
- If you have turned on "Change conditions and rerun" under Settings → Advanced, you can use the same two changes there.

**Small changes you will rarely notice**
- When the right column is very narrow, the labels above the factor chart are no longer squeezed into a thin column, and there is no extra horizontal scroll bar.
- The description of "How much the tile's danger mattered" in the settings now says "the opponent", because it may be the player with the calls.
- The heading of the factor chart section in the English and Japanese settings now uses the same name as the README.

**Known issues**
- "Someone's calls" measures the whole effect of having called. It is not divided further into speed, value and yaku. Once the calls are removed, the tiles in them are no longer visible, so the safety of a few honor tiles and the number of tiles left to draw can differ by one or two.
- In a few decisions there is no clean way to separate these, and "someone's calls" or "turn count" does not appear.
- After an open kan or an added kan, when other players decide whether to call the next discard, the AI does not yet count the newly revealed dora.
- Riichi sticks left on the table at the end of a game go to first place on Tenhou. The scores shown in the app do not include them.
- In a round where a player is liable for Big Three Dragons or Big Four Winds (pao), the yaku and han cannot be worked out, and the app says that they do not match the log. The change in points is correct.
- If WebView2, the Windows component that displays the window, is installed but cannot start, the app shows only an empty window without any message. In that case, run `WhyDiscard.exe --browser` from the command line to use your browser instead.
- Miai's values are larger overall, so when you use it, a few very small effects may be marked as clear.
- Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

**What has been checked**
- On 1238 four-player and 419 three-player hard spots from AI self-play, adding up single-factor results predicted whether the AI pushes or folds in combinations that include the new factors: 95.5% correct for four players (5992 combinations) and 96.7% for three (3387). Assuming they have no effect gives 83.7% and 88.1%. With a different way of separating them, the direction agreed at least 94% of the time where the effect was clear.
- About 15,000 decisions were checked one by one. Apart from the one or two tiles mentioned above, the hand, the ukeire and the safety of the tiles were not altered.
- A new installation and an upgrade from 0.4.0, each on a clean Windows 11. On a clean Windows 11 without Python, the PyTorch runtime (CPU version) was also downloaded and installed.

**Not verified yet**
- All the figures above come from AI self-play, not from games between people. Players called often in those games, so logs of real games will contain fewer push/fold spots without a riichi.
- The LLM feature was tested only with a simulated service, not with a real LLM.
- The GPU version of the PyTorch runtime was not installed again for this release.
- The app has not been tested on Windows 10. The Mahjong Soul script has not been tried on the international or Japanese servers, and no three-player game has yet been saved from the actual Mahjong Soul page. `.mjlog` files actually saved by the Tenhou Windows app have not been tried either.

If a breakdown looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues) and tell us the round, the turn and which factor seems off.

If you are upgrading from an earlier version, please also read the notes for [0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0) (Tenhou logs), [0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2) (many interface fixes), [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1) (more accurate factor charts; some logs need to be imported again), [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key.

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

**要素グラフで「○○の副露」と「巡目の深さ」を分けて見られるようになりました。四人麻雀にも三人麻雀にも対応しています。** これまでは「局面そのもの」に混ざっていて見えませんでした。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**新しい二つの要素**
- **○○の副露**（「下家の副露」など）：その人が一度も鳴かず、捨て牌は同じだったら AI がどう選ぶかを見ます。二副露以上で、一人ずつ別の要素になります。
- **巡目の深さ**：手牌、受け入れ、各牌の安全度は同じで、数巡早かったら AI がどう選ぶかを見ます。9 巡目以降が対象で、何巡目と何巡目を比べたかを図の下に書きます。
- リーチがある難所のうち、リーチ以外にはっきりした要素が見つからないものは、以前の 42% から 27% に減りました。

**押し引きの難所が増えます**
- リーチがなくても、三副露以上の人がいるときは自動で分解します。各牌の危険度を表示し、「この牌がその人の現物だったら」も計算します。

**数値が以前と変わります**
- 同じ牌譜を解析し直すと、合計は変わりませんが、以前からある要素の数値は配分し直されます。差はたいてい 0.3 以内です。
- 以前に解析した牌譜はそのまま残り、計算し直しません。新しい要素を見るには、その牌譜を開き、「設定 → ミス・比較・タイムライン」の「新しい設定でこの牌譜を解析し直す」を押してください。
- 要素グラフの計算時間は以前の約 1.8 倍です（三人麻雀は約 1.5 倍）。Mortal や Hakugin ではあまり気になりませんが、Miai や Akochan のような遅い AI でははっきり長くなります。

**オフにできます**
- 「設定 → ミス・比較・タイムライン」に「副露と巡目を分ける」「3 副露以上も押し引きの難所に含める」の二つのスイッチを加えました。両方オフにすると 0.4.0 と同じ動作になります。変更後に解析する牌譜から有効です。

**質問と条件の変更**
- 「三副露されていたから」「もう終盤だったから」といった理由を検証できるようになりました。LLM は、副露をなくす、数巡早かったことにする、という二つの変更を使えます。
- 「設定 → 詳細」で「条件を変えて再計算」をオンにしている場合は、そこでも同じ二つを選べます。

**めったに気付かない小さな変更**
- 右側の欄をとても狭くしたとき、要素グラフの上の「…を支持」が細い一列に押し込まれることと、余分な横スクロールバーが出ることがなくなりました。
- 設定の「その牌の危険がどれだけ影響したか」の説明を「相手の現物」に変えました。相手が副露した人の場合もあるためです。
- 英語版と日本語版の設定で、要素グラフの見出しを README と同じ呼び方にしました。

**わかっている問題**
- 「○○の副露」は、鳴いたことの影響全体を測ったもので、速度・打点・役には分けていません。副露を除くと、さらした牌が見えなくなるため、一部の字牌の安全度や、受け入れの残り枚数が 1〜2 枚ずれることがあります。
- きれいに分ける方法が見つからない場面が少しあります。そのときは「○○の副露」や「巡目の深さ」は表示されません。
- 大明槓・加槓のあとに切られた牌を鳴くかどうかの判断では、めくられたばかりの新ドラを AI がまだ数えていません。
- 対局終了時に場に残ったリーチ棒は、天鳳では 1 位のものになりますが、本ソフトの点数には含まれていません。
- 大三元・大四喜の責任払い（包）があった局では、役と翻数を計算できず、牌譜と一致しないと表示します。点数の増減は正しく表示されます。
- 画面の表示に使う Windows の部品 WebView2 が、入っているのに起動できない場合、空白のウィンドウだけが表示され、何も知らせません。そのときは、コマンドラインで `WhyDiscard.exe --browser` を実行すると、ブラウザで開けます。
- Miai は数値が全体に大きいため、ごく小さな影響が「はっきりしている」と表示されることがあります。
- そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

**確認したこと**
- AI の自己対局から選んだ四人麻雀の難所 1238、三人麻雀の難所 419 で試しました。要素を一つずつ除いた結果を足すだけで、新しい要素を含む組み合わせで AI が押すか引くかを、四人麻雀で 95.5%（5992 通り）、三人麻雀で 96.7%（3387 通り）当てられました。影響がないとみなした場合は 83.7% と 88.1% です。影響がはっきりしている場面では、分け方を変えても 94% 以上で方向が一致しました。
- 約 1 万 5000 の場面を一つずつ確認しました。上に書いた 1〜2 枚のずれを除き、手牌、受け入れ、安全度は変わっていません。
- まっさらな Windows 11 で、新規インストールと 0.4.0 からの更新を確認しました。Python の入っていない Windows 11 で、PyTorch 実行環境（CPU 版）も実際に入れました。

**まだ確認していないこと**
- 上の数値はすべて AI の自己対局のもので、人の対局の牌譜では集計していません。この自己対局は鳴きが多いため、実際の牌譜では「リーチのない難所」はもっと少なくなります。
- LLM への質問機能は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- GPU 版の PyTorch 実行環境は、今回は入れ直していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したことも、天鳳の Windows 版で実際に保存した `.mjlog` ファイルを試したこともまだありません。

おかしな分け方を見つけたら、[Issues](https://github.com/liberscape/whydiscard/issues) で、何局の何巡目か、どの要素がおかしいと思うかを知らせてください。

以前の版から更新する場合は、[0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（天鳳の牌譜に対応）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（画面まわりの修正）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素グラフがより正確に。一部の牌譜は読み込み直しが必要）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。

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
