# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

**“手里的宝牌”算得更准了，另外修好了一批问题。** 以前分析过的牌谱要重新分析，才会用上新的算法。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**“手里的宝牌”改了算法，数字会和以前不一样**
- **不再牵连别家。** 以前去掉你手里的宝牌时，有时会让别家亮出来的副露里宝牌变多或变少。你手里有宝牌的难局，大约每 5 手有 1 手是这样，没有人立直时更常见。受影响的手里，数值有一半差 0.35 以上，一成差 1.3 以上。现在别家的宝牌数保证不变。
- 做不到这一点时（例如宝牌就在别家的副露里），这一项不再单独列出，图下面会写明。你手里有宝牌的难局，大约每 40 手有 1 手。
- 只有赤五、没有别的宝牌时，以前会多换一张不相干的宝牌指示牌，现在不会了。
- 已经打出去、被别家碰走的赤五，不再算作“手里的宝牌”。
- 换宝牌指示牌本身带来的误差也小了，最大的从 3 以上降到 0.4。计算时间不变。
- “合计”不变。因为各项要重新分摊，同一手里的其他要素也会跟着变一点。

**新增和改正的要素**
- **副露家是亲家**：没有人立直，而副露三组以上的那家正好是亲家时，会多出这一项。它的影响一般很小，至少现在能直接看到。它跟着设置里的“副露三组以上也算攻防难局”一起开关。提问时也能检验“因为副露的那家是亲家”这样的理由。
- **西入以后的“接近终局”**：现在是和南 1 局比。以前是和西 1 局比，而西 1 局本身就可能是最后一局，量不出什么。你手里有南、西，或者有人亮出南、西的刻子时，这一项不单独列。
- “自己是亲家”“立直家是亲家”换亲家时，不再把副露三组以上的那家换成新的亲家。
- 有一项拆不了时，只少那一项。以前整张要素表都会没有。同时用几个 AI 时，某个 AI 少的那一项显示成“—”。

**以前分析过的牌谱**
- 照原样保留。只有个别手例外：那时拆出来的要素，现在认为拆不干净的，打开时会自动重算那一手。当时用的 AI 已经不在了，就继续显示原来的结果。
- 想用新的算法，打开那份牌谱，在“设置 → 失误、对比与时间轴”里点“用新的设置重新分析这份牌谱”。那里会写明正在看的这份是不是用以前的版本分析的。

**修好的问题**
- 连着点时间轴上的两局，有时会停在先点的那一局。现在总是停在最后点的地方。
- Windows 里显示网页的组件 WebView2 装了却启动不了时，以前只有一个空白窗口。现在会自动改用浏览器打开，并说明原因。
- 天凤的 JSON 牌谱（tenhou.net/6 导出的）：不能食断的房间，以前按可以食断来算役。`.mjlog` 和链接没有这个问题。
- 起始点数改过的友人场，以前只说“点数合计不对”。现在会说明这种对局不支持。
- 你能吃的牌被别家碰走或杠走时，以前记成“你选了不鸣”。其实看不出你有没有喊，现在不列为一次选择。很少见，所以选择的总数可能少一两次。

**已知的问题**
- “某家副露”量的是“鸣过牌”的全部影响，没有再分成速度、打点和役种。去掉副露以后，亮出来的牌就看不见了，个别字牌的安全程度、进张的剩余张数会差一两张。
- 大明杠、加杠之后打出的那张牌，别家决定鸣不鸣时，AI 还没有算上刚翻开的新宝牌。
- 天凤对局结束时场上还剩下的立直棒会加给第一名，软件显示的点数没有加。
- 大三元、大四喜包牌的那一局，算不出役种和番数，会写明“和牌谱里的对不上”。点数变化是对的。
- 用 Miai 分析时，它的数值整体偏大，个别很小的影响也可能被标成明显。
- 其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

**验证到什么程度**
- 用 AI 自我对局里的 1638 个四人难局复查过：去掉“手里的宝牌”以后，别家的宝牌数没有一手改变。和“把所有能换的指示牌都算一遍取平均”相比，76 手里一半差 0.03 以内，九成差 0.07 以内。
- 在全新的 Windows 11 里测过全新安装和从 0.5.0 升级，也测过故意把 WebView2 弄坏以后会不会改用浏览器。还在没有装过 Python 的 Windows 11 里实际装了一次 PyTorch 运行环境（CPU 版）。

**还没有验证的**
- 上面的数字都来自 AI 自我对局，没有用真人的牌谱统计过。
- 使用者电脑上真正坏掉的 WebView2，我们没有遇到过。西入、不能食断的房间、改过起始点数的友人场，都只用合成的牌谱测过。
- 向 LLM 提问的部分只用模拟服务测过，没有用真实的 LLM 重新测。
- 显卡版的 PyTorch 运行环境，这次没有重新装过。
- 没有在 Windows 10 上测过。雀魂的国际服和日服没有试过，也还没有在雀魂网页里实际保存过三人牌谱。天凤 Windows 版实际存下的 `.mjlog` 文件也还没有试过。

拆得不合理的手，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们是哪一局第几巡、你觉得哪一项不对。

从更早的版本升级的，请也看一下 [0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0)（单独拆出“某家副露”和“巡目”）、[0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（支持天凤牌谱）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（修好一批界面问题）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素表更准，部分牌谱要重新导入）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。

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

**"Dora in hand" is measured more accurately, and a number of problems are fixed.** Games you analyzed before must be analyzed again to use the new method. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**"Dora in hand" uses a new method, so numbers will differ from before**
- **Other players are no longer affected.** Removing the dora from your hand could also add or remove dora in the open calls of other players. Among hard spots where you held dora, this happened in about 1 of 5, and more often when nobody was in riichi. Half of the affected values were off by more than 0.35, and a tenth by more than 1.3. Now the dora of the other players never change.
- When this is impossible (for example, the dora is also in another player's calls), the factor is no longer listed, and a note below the chart says so. Among hard spots where you hold dora, this happens in about 1 of 40.
- When your only dora were red fives, the app also changed an unrelated dora indicator. It no longer does.
- A red five that you discarded and another player called no longer counts as "dora in hand".
- The error that comes from replacing the indicator is smaller too: the largest one dropped from over 3 to 0.4. It takes no more time to compute.
- The total stays the same. Because it is divided again, the other factors of the same decision also change a little.

**New and corrected factors**
- **Calling player's dealer status**: appears when nobody is in riichi and the player with three or more calls is the dealer. Its effect is usually small, but now you can see that for yourself. It is switched on and off together with "Three or more calls also count as push/fold" in the settings. You can also ask about reasons such as "because the player with the calls is the dealer".
- **"Endgame timing" in the West round** is now compared with South 1. It used to be compared with West 1, which can itself be the last round, so it showed almost nothing. The factor is left out when you hold South or West tiles, or when someone has an open triplet of them.
- For "Dealer status" and "Riichi player's dealer status", the player with three or more calls is no longer picked as the new dealer.
- When one factor cannot be separated, only that factor is missing. Before, the whole chart was missing. When you use several AIs, a factor missing for one of them is shown as "—".

**Games you analyzed before**
- They are kept as they were, with one exception: a few decisions contain a factor that we now know cannot be separated cleanly. These are recomputed when you open the game. If the AI used at the time is gone, the old result stays.
- To use the new method, open the game and click "Re-analyze this log with the new settings" under Settings → Mistakes, comparison and timeline. The same place tells you whether the game you are viewing was analyzed by an earlier version.

**Fixed**
- Clicking two rounds on the timeline in quick succession sometimes ended at the first one. Now it always ends at the last place you clicked.
- If WebView2, the Windows component that displays the window, was installed but could not start, the app showed only an empty window. Now it opens in your browser and tells you why.
- Tenhou JSON logs (exported from tenhou.net/6): in rooms without open tanyao, yaku were worked out as if it were allowed. `.mjlog` files and links did not have this problem.
- For friendly games with custom starting points, the app only said that the total points were wrong. Now it says that such games are not supported.
- When another player took a tile with pon or kan that you could have used for chi, this was recorded as you choosing not to call. The log does not show whether you tried, so it no longer counts as one of your decisions. This is rare, but the number of decisions may drop by one or two.

**Known issues**
- "Someone's calls" measures the whole effect of having called. It is not divided further into speed, value and yaku. Once the calls are removed, the tiles in them are no longer visible, so the safety of a few honor tiles and the number of tiles left to draw can differ by one or two.
- After an open kan or an added kan, when other players decide whether to call the next discard, the AI does not yet count the newly revealed dora.
- Riichi sticks left on the table at the end of a game go to first place on Tenhou. The scores shown in the app do not include them.
- In a round where a player is liable for Big Three Dragons or Big Four Winds (pao), the yaku and han cannot be worked out, and the app says that they do not match the log. The change in points is correct.
- Miai's values are larger overall, so when you use it, a few very small effects may be marked as clear.
- Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

**What has been checked**
- On 1638 four-player hard spots from AI self-play, removing the dora from your hand never changed the dora of another player. Compared with averaging over every indicator that could be used, half of 76 decisions differed by less than 0.03 and 90% by less than 0.07.
- A new installation and an upgrade from 0.5.0, each on a clean Windows 11, and the switch to the browser after WebView2 was broken on purpose. On a clean Windows 11 without Python, the PyTorch runtime (CPU version) was also downloaded and installed.

**Not verified yet**
- All the figures above come from AI self-play, not from games between people.
- We have not come across a WebView2 that is really broken on someone's computer. The West round, rooms without open tanyao and friendly games with custom starting points were only tested with made-up logs.
- The LLM feature was tested only with a simulated service, not with a real LLM.
- The GPU version of the PyTorch runtime was not installed again for this release.
- The app has not been tested on Windows 10. The Mahjong Soul script has not been tried on the international or Japanese servers, and no three-player game has yet been saved from the actual Mahjong Soul page. `.mjlog` files actually saved by the Tenhou Windows app have not been tried either.

If a breakdown looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues) and tell us the round, the turn and which factor seems off.

If you are upgrading from an earlier version, please also read the notes for [0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0) (calls and turn count as separate factors), [0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0) (Tenhou logs), [0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2) (many interface fixes), [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1) (more accurate factor charts; some logs need to be imported again), [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key.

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

**「手牌のドラ」をより正確に測れるようになり、いくつかの問題も直しました。** 以前に解析した牌譜で新しい計算を使うには、もう一度解析してください。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**「手牌のドラ」の計算方法を変えたため、数値が以前と変わります**
- **他家に影響しなくなりました。** これまでは、自分の手牌からドラを除くと、他家がさらしている副露のドラまで増えたり減ったりすることがありました。手牌にドラがある難所のおよそ 5 回に 1 回で、リーチのない場面で特によく起きました。その場合、数値のずれは半分が 0.35 以上、1 割が 1.3 以上でした。今は他家のドラの枚数は必ず元のままです。
- それができない場面（ドラが他家の副露にもあるときなど）では、この要素を表示せず、図の下に明記します。手牌にドラがある難所のおよそ 40 回に 1 回です。
- ドラが赤五だけのときに、関係のないドラ表示牌まで替えていたのを直しました。
- 自分が切って他家に鳴かれた赤五は、「手牌のドラ」に数えなくなりました。
- ドラ表示牌を替えること自体による誤差も小さくなり、最大で 3 以上あったものが 0.4 になりました。計算時間は変わりません。
- 合計は変わりません。配分し直すため、同じ場面のほかの要素も少し変わります。

**新しい要素と、直した要素**
- **副露者の親番**：リーチがなく、三副露以上の人が親のときに加わります。影響はたいてい小さいのですが、それを自分の目で確かめられます。設定の「3 副露以上も押し引きの難所に含める」と一緒にオン・オフされます。質問では「副露している人が親だから」といった理由も検証できます。
- **西入後の「終局の近さ」**：南1局と比べるようになりました。以前は西1局と比べていましたが、西1局そのものが最後の局になりうるため、ほとんど差が出ませんでした。自分の手牌に南や西があるとき、誰かが南や西の刻子をさらしているときは、この要素を表示しません。
- 「自分の親番」「リーチ者の親番」で親を入れ替えるとき、三副露以上の人を新しい親にしなくなりました。
- 分けられない要素が一つあっても、欠けるのはその要素だけになりました。以前は要素グラフ全体が表示されませんでした。複数の AI を使っているとき、ある AI だけに欠けている要素は「—」と表示します。

**以前に解析した牌譜**
- そのまま残ります。例外は、当時は分けていたものの、今はきれいに分けられないとわかった要素を含む一部の場面で、牌譜を開いたときに計算し直します。当時の AI がもうない場合は、元の結果を表示します。
- 新しい計算を使うには、その牌譜を開き、「設定 → ミス・比較・タイムライン」の「新しい設定でこの牌譜を解析し直す」を押してください。表示中の牌譜が以前のバージョンで解析したものかどうかも、そこでわかります。

**直した問題**
- タイムラインで二つの局を続けてクリックすると、先にクリックした局で止まることがありました。今は必ず最後にクリックした場所になります。
- 画面の表示に使う Windows の部品 WebView2 が、入っているのに起動できない場合、空白のウィンドウだけが表示されていました。今は自動でブラウザに切り替え、理由も知らせます。
- 天鳳の JSON 牌譜（tenhou.net/6 で書き出したもの）で、喰いタンなしの卓でも、喰いタンありとして役を計算していました。`.mjlog` とリンクにはこの問題はありません。
- 開始時の持ち点を変えた友人戦では、点数の合計が合わないとだけ表示していました。今は対応していないことを伝えます。
- 自分がチーできる牌を他家がポンやカンしたとき、「鳴かないことを選んだ」と記録していました。実際に声をかけたかどうかは牌譜からわからないため、選択として数えなくなりました。まれなことですが、選択の回数が 1〜2 回減ることがあります。

**わかっている問題**
- 「○○の副露」は、鳴いたことの影響全体を測ったもので、速度・打点・役には分けていません。副露を除くと、さらした牌が見えなくなるため、一部の字牌の安全度や、受け入れの残り枚数が 1〜2 枚ずれることがあります。
- 大明槓・加槓のあとに切られた牌を鳴くかどうかの判断では、めくられたばかりの新ドラを AI がまだ数えていません。
- 対局終了時に場に残ったリーチ棒は、天鳳では 1 位のものになりますが、本ソフトの点数には含まれていません。
- 大三元・大四喜の責任払い（包）があった局では、役と翻数を計算できず、牌譜と一致しないと表示します。点数の増減は正しく表示されます。
- Miai は数値が全体に大きいため、ごく小さな影響が「はっきりしている」と表示されることがあります。
- そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

**確認したこと**
- AI の自己対局から選んだ四人麻雀の難所 1638 で、自分の手牌からドラを除いても、他家のドラの枚数が変わる場面は一つもありませんでした。使えるドラ表示牌をすべて計算して平均した場合と比べると、76 の場面のうち半分は差が 0.03 以内、9 割は 0.07 以内でした。
- まっさらな Windows 11 で、新規インストールと 0.5.0 からの更新、WebView2 をわざと壊したときにブラウザへ切り替わることを確認しました。Python の入っていない Windows 11 で、PyTorch 実行環境（CPU 版）も実際に入れました。

**まだ確認していないこと**
- 上の数値はすべて AI の自己対局のもので、人の対局の牌譜では集計していません。
- 利用者の PC で本当に壊れた WebView2 では試せていません。西入、喰いタンなしの卓、持ち点を変えた友人戦は、作り物の牌譜でしか試していません。
- LLM への質問機能は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- GPU 版の PyTorch 実行環境は、今回は入れ直していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したことも、天鳳の Windows 版で実際に保存した `.mjlog` ファイルを試したこともまだありません。

おかしな分け方を見つけたら、[Issues](https://github.com/liberscape/whydiscard/issues) で、何局の何巡目か、どの要素がおかしいと思うかを知らせてください。

以前の版から更新する場合は、[0.5.0](https://github.com/liberscape/whydiscard/releases/tag/v0.5.0)（副露と巡目を別の要素に）、[0.4.0](https://github.com/liberscape/whydiscard/releases/tag/v0.4.0)（天鳳の牌譜に対応）、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（画面まわりの修正）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素グラフがより正確に。一部の牌譜は読み込み直しが必要）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。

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
