# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

这一版主要是修复问题，没有大的新功能。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**PyTorch 运行环境装得上了**
- 从 0.1.1 到 0.3.0，在设置里安装 PyTorch 运行环境，下载完以后总会失败，所以 RiichiLM 和 Miai 的显卡版一直用不了。这是软件的错，和你的电脑、网络无关。升级后再点一次安装就行，上次失败留下的几 GB 缓存也会一起清掉。

**要素表更准**
- 有些手的分数本身波动就大，多见于 Miai，或者你自选了很冷门的一张。以前会把这种波动也当成原因。现在遇到这样的手，影响要达到波动的 2 倍才算明显，所以“影响不明显”会比以前多。想用以前的标准，在设置的“失误、对比与时间轴”里关掉“高波动局面按 2 倍波动算不明显”。
- 有一个要素在这手牌里去不掉时，以前整张要素表都没有。现在只跳过那一个，其余的照常算，并写明跳过了哪个。
- 改正几种算错的情况：吃进来的宝牌没有算进去；你打出的红 5 被碰走、后来又被加杠的，“手里的宝牌”这一项算不出来；试算换别家坐庄时，没看你副露里的风牌，会凭空多出或少掉役牌。
- 试算换别家坐庄时，如果别家都立直了，以前会把另一位立直家换成亲家。现在不再这样换，这一项会跳过。
- 用 RiichiLM 试算换别家坐庄时，前面几局的亲家位置没有跟着换，结果会有偏差。
- 用 Miai 分析过的东风战，从牌谱记录里重新打开后再接着算（比如自选两边对比），会被当成半庄。
- 三人麻将：打过北、后来又拔北的手，“自己拔的北”这一项可能改错牌。
- 两家立直时，“这张牌的危险”有时算不出来。现在多了一种算法：换成两家立直之后别家打出的牌，能显示的情况更多。

**失误列表**
- 改正一局最后一手的两处错误：能和却没和的，会写成“你选了和，和 AI 一致”；宣告九种九牌的那一手没有列出来。

**以前分析过的牌谱不会全部自动更正。** 想看更正后的结果，请重新导入那份牌谱。

**其他修复**
- “改条件重跑”里换手牌时，有时明明能换却说换不了，岭上摸来的牌一直换不了。
- “改条件重跑”里把红 5 换走以后，会悄悄用普通 5 的评分顶替。现在会说明做不了比较。
- “改条件重跑”里换牌河的牌时，第 1 巡牌河还是空的也能选，一跑就出错；被鸣走的牌也列在里面。现在都不列了。
- 提问后去看别的手，再翻回来看不到回答。
- 分析途中回到主页，分析完又被拉回牌桌。
- 从小窗口最大化以后，牌桌超出屏幕。
- 切换语言后，有些报错没有跟着换，正在填的 LLM 设置会被清空。
- 改了 Miai 的顺位设定以后，没有重新分析的按钮可点。
- 提问时点“停止”，现在会马上断开和 LLM 服务商的连接。以前要等它再发来内容才断开，可能多花 token。
- 检查 LLM 讲解的规则更准了：说得对的话少被退回重写，拿影响不明显的要素当原因的，更容易被拦下。
- 换牌、暗牌、血战这类特殊规则的牌谱，会直接说明不支持。
- 有的 LLM 服务商会发来空的数据行，以前会被当成格式不对，提问失败。
- RiichiLM、Akochan 和 Miai 的显卡版中途出错时，有时会一直卡住，或看不到原因。现在会停下来并说明原因。
- 打开设置页时，软件每秒都会把整个 PyTorch 文件夹扫一遍，拖慢电脑。
- 只用一个 AI 时，要素表里表示波动的黑线会超出图外。
- 别家加杠或暗杠、轮到你决定要不要抢时，现在会标出是哪张牌。两家同时荣和时，被荣和的那张牌也会标对。

**很少碰到的小改动**
- 从命令行指定的端口被占用时，会直接说明，不再悄悄换一个。
- 连续快速改设置时，前一次的改动可能丢失；保存或测试 LLM 设置的途中关掉设置页会出错。
- 损坏的权重文件和压缩包，会更早被发现并拒绝。电脑上打开的其他网页，更难访问到本软件的本机界面。
- 改各家点数时，自己已经立直的，点数也不能少于 1000。

**牌谱保存脚本 0.5.1**
- 牌谱数据不完整时，网页可能会卡死，已经修好。脚本管理器会自动更新，也可以从主页重新安装。

**已知的问题**
- RiichiLM 官方的权重可以直接拖进窗口。别人另外训练的 RiichiLM 权重要靠配套的 `.json` 文件才认得出来，而窗口不收 `.json`，需要自己把两个文件一起放进模型文件夹。以前的版本也是这样，打算在下一版改好。

**验证到什么程度**
- 在全新的 Windows 11 里测过全新安装和从 0.3.0 升级。
- 在没有装过 Python 和微软运行库的 Windows 11 里，用安装好的软件实际装了一次 PyTorch 运行环境（CPU 版），装完能正常计算。

**还没有验证的**
- 显卡版的 PyTorch 运行环境，这次没有重新装过。
- 向 LLM 提问的部分，改过之后只用模拟服务测过，没有用真实的 LLM 重新测。
- 没有在 Windows 10 上测过。国际服和日服也没有试过，也还没有在雀魂网页里实际保存过三人牌谱。

从更早的版本升级的，请也看一下 [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

### 安装

**需要**：Windows 10（1809 以上）或 Windows 11，64 位；支持 AVX2 的 CPU（2013 年以后的大多数 Intel 和 AMD）；约 600 MB 硬盘空间。不用安装 Python 或别的东西，也不需要管理员权限。

1. 下载上面的安装包，双击运行。
2. 第一次打开时，按界面上的说明下载 AI 的权重（四人 125 MB，三人 95 MB，放一种就能开始），拖进窗口。权重由别人训练，不能随本软件分发。
3. 点“没有牌谱？先看示例”试一下；要复盘自己的对局，按主页的“怎么从雀魂保存牌谱”做。

**Windows 弹出蓝色的“Windows 已保护你的电脑”？** 这是因为安装包没有买代码签名证书（每年要花钱，本项目不收费），Windows 对没见过的程序都会这样提示。点“更多信息”→“仍要运行”即可。不放心的话：
- 核对安装包的 SHA-256，应当和上面的一致。在 PowerShell 里运行：`Get-FileHash {file}`
- 全部源码都公开，可以自己编译（见 README 的“从源码运行”）。

**请注意**：用脚本读取牌谱，雀魂官方未必认可，可能有账号风险。只用于赛后复盘。数值反映所用 AI 的偏好，不是标准答案。

**开发中使用了 AI**：本软件的代码、文档和翻译大部分是在人的指导下由 AI 编写的，英文和日文还没有经过母语者校对。已知的限制写在 README 里。发现错误请到 Issues 告诉我们。

</details>

<details>
<summary><b>English</b> (click to open)</summary>

Other AIs tell you what to discard. This one tells you why. A **post-game** review app for riichi mahjong. Free and open source, and it always will be.

### What changed in {version}

This version mainly fixes problems and adds no major features. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**The PyTorch runtime can be installed again**
- From 0.1.1 to 0.3.0, installing the PyTorch runtime from the settings always failed after the download, so RiichiLM and the GPU version of Miai could not be used. This was a bug in the app, not a problem with your PC or network. After upgrading, just click install again. The several GB of cache left by the failed attempt will be removed as well.

**More accurate factor charts**
- On some hands the scores vary a lot by themselves. This is common with Miai, or when you pick a very unusual tile to compare. That variation used to be shown as if it were a reason. On such hands, an effect now has to be at least twice the variation to count as clear, so you will see "no clear effect" more often. To go back to the old standard, turn off "Treat factors within 2× noise as unclear on noisy hands" under Settings → Mistakes, comparison and timeline.
- If one factor could not be removed from a hand, there used to be no factor chart at all. Now only that factor is skipped, the rest are calculated as usual, and the app tells you which one was skipped.
- Fixed several wrong results: dora in a chi were not counted; "Dora in hand" could not be calculated if a red 5 you discarded was called for pon and later made into a kan; and when testing another player as dealer, wind tiles in your open melds were ignored, so yakuhai could appear or disappear.
- When testing another player as dealer, if every other player was in riichi, another riichi player used to be made the dealer. This is no longer done, and the factor is skipped.
- With RiichiLM, testing another player as dealer did not move the dealer in the earlier hands of the game, which skewed the result.
- East-only games analyzed with Miai were treated as east-south when you reopened them from the history and calculated more, for example by comparing two choices of your own.
- Three-player games: if you had discarded a north tile and declared kita later, "Your kita" could change the wrong tile.
- With two players in riichi, the danger of a tile sometimes could not be calculated. The app now also tries tiles that other players discarded after both riichi, so the result appears more often.

**List of mistakes**
- Fixed two errors on the last decision of a hand: passing on a win was shown as if you had won, in agreement with the AI, and declaring nine terminals and honors was missing from the list.

**Games you analyzed before are not all corrected automatically.** To see the corrected results, import the log again.

**Other fixes**
- When rerunning with changes, swapping a tile in your hand was sometimes refused although it was possible, and tiles drawn from the dead wall could never be swapped.
- When rerunning with changes, if you swapped away a red 5, the rating of a normal 5 was silently used instead. The app now says that the comparison cannot be made.
- When rerunning with changes, you could choose to swap a discard on the first turn, when there are no discards yet, and the run failed. Discards that had been called were listed too. Neither is offered now.
- If you asked a question, looked at another decision and came back, the answer was not shown.
- If you went back to the home page during an analysis, you were pulled back to the table when it finished.
- After maximizing a small window, the table did not fit on the screen.
- After a change of language, some error messages stayed in the old language, and LLM settings you were still typing were cleared.
- After changing the Miai placement setting, there was no button to analyze the log again.
- Clicking "Stop" while asking a question now closes the connection to the LLM provider right away. It used to wait until the provider sent more data, which could cost extra tokens.
- The checks on LLM explanations are more accurate: correct sentences are sent back for rewriting less often, and using a factor with no clear effect as a reason is caught more often.
- Logs played under special rules, such as tile swapping, hidden tiles or play that continues after a win, are now clearly reported as not supported.
- Some LLM providers send empty data lines. These were treated as a format error, so the question failed.
- When RiichiLM, Akochan or the GPU version of Miai failed partway, the app could hang or show no reason. It now stops and explains why.
- While the settings were open, the app scanned the whole PyTorch folder every second and slowed down the PC.
- With a single AI, the black line that shows the variation could run outside the factor chart.
- When another player makes an added or closed kan and you can rob it, the tile is now marked. When two players win on the same discard, that tile is also marked correctly.

**Small changes you will rarely notice**
- If a port given on the command line is in use, the app says so instead of silently choosing another.
- When settings were changed in quick succession, an earlier change could be lost. Closing the settings while the LLM settings were being saved or tested caused an error.
- Damaged weight files and archives are found and rejected earlier. It is harder for other web pages open on your PC to reach the app's local interface.
- When changing the players' scores, your own score cannot be below 1000 if you are in riichi.

**Log saver script 0.5.1**
- Fixed: the page could freeze if the log data was incomplete. Your script manager updates the script automatically, or you can install it again from the home page.

**Known issue**
- The official RiichiLM weights can be dropped into the window as they are. RiichiLM weights trained by others are recognized only with their matching `.json` file, which the window does not accept, so you need to put both files into the model folder yourself. Earlier versions behave the same way. We plan to fix this in the next version.

**What has been checked**
- A new installation and an upgrade from 0.3.0, each on a clean Windows 11.
- On a clean Windows 11 without Python or the Microsoft Visual C++ runtime, the installed app downloaded and installed the PyTorch runtime (CPU version), and it ran correctly afterwards.

**Not verified yet**
- The GPU version of the PyTorch runtime was not installed again for this release.
- The changes to the LLM feature were tested only with a simulated service, not with a real LLM.
- The app has not been tested on Windows 10, and the script has not been tried on the international or Japanese servers. No three-player game has yet been saved from the actual Mahjong Soul page.

If you are upgrading from an earlier version, please also read the notes for [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key. Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

### Installation

**Requirements**: 64-bit Windows 10 (1809 or later) or Windows 11; a CPU with AVX2 (most Intel and AMD CPUs made after 2013); about 600 MB of disk space. You do not need Python, any other software or administrator rights.

1. Download the installer above and run it.
2. The first time you open the app, follow the steps on screen to download the AI weights (125 MB for four-player games, 95 MB for three-player games; one is enough to start) and drop the file into the window. Other people trained the weights, so they are not distributed with this app.
3. Click "No log yet? Try the sample" to look around. To review your own games, see "How to save a log from Mahjong Soul" on the home page.

**Windows shows a blue "Windows protected your PC" screen?** The installer has no code signing certificate, which costs money every year, and this project takes none. Windows shows this screen for any program it has not seen often. Click "More info", then "Run anyway". If you want to be sure:
- Check that the SHA-256 of the installer matches the one above. In PowerShell: `Get-FileHash {file}`
- All source code is public, so you can build it yourself (see "Run from source" in the README).

**Please note**: Mahjong Soul may not approve of reading game records with a script, so there may be a risk to your account. For reviewing finished games only. The numbers show the preferences of the AI in use, not the correct answer.

**Made with the help of AI**: most of the code, documents and translations were written by AI under human direction, and the English and Japanese texts have not been checked by native speakers yet. Known limits are listed in the README. If you find a mistake, please open an issue.

</details>

<details>
<summary><b>日本語</b>（クリックで開く）</summary>

ほかの AI は「何切る」を教えます。これは「なぜ切る」を教えます。リーチ麻雀の**対局後**の検討ソフトです。無料のオープンソースで、今後も無料です。

### {version} の変更点

主に不具合の修正で、大きな新機能はありません。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**PyTorch 実行環境をインストールできるようになりました**
- 0.1.1 から 0.3.0 までは、設定から PyTorch 実行環境をインストールすると、ダウンロード後に必ず失敗し、RiichiLM と Miai の GPU 版が使えませんでした。原因はソフトの不具合で、お使いの PC やネットワークの問題ではありません。更新後にもう一度インストールを押してください。失敗したときに残った数 GB のキャッシュも一緒に削除します。

**要素グラフがより正確に**
- 局面によっては、点そのものが大きく変動します。Miai を使うときや、めったに選ばない牌を自分で選んで比べるときによく起こります。以前はこの変動まで理由として扱うことがありました。このような局面では、影響が変動の 2 倍以上のときだけ「明確」とするため、「影響は不明確」が以前より増えます。以前の基準に戻すには、設定の「ミス・比較・タイムライン」で「変動が大きい局面では 2 倍以内を不明確とする」をオフにしてください。
- その手牌から外せない要素が一つあると、以前は要素グラフ全体が表示されませんでした。今後はその要素だけを飛ばし、残りは通常どおり計算して、どれを飛ばしたかを表示します。
- 計算の誤りをいくつか修正しました。チーした牌の中のドラが数えられていませんでした。自分が切った赤 5 がポンされ、その後加槓された場合に「手牌のドラ」を計算できませんでした。親をほかの人に変えて計算するとき、自分が鳴いた風牌を見ていなかったため、役牌が増えたり消えたりすることがありました。
- 親をほかの人に変えて計算するとき、他家が全員リーチしていると、別のリーチ者を親にしていました。今後はそのように変えず、この要素を飛ばします。
- RiichiLM で親をほかの人に変えて計算するとき、それまでの局の親の位置が変わらず、結果に偏りが出ていました。
- Miai で解析した東風戦を履歴から開き直して続きを計算すると（自分で選んだ二つの比較など）、半荘戦として扱われていました。
- 三人麻雀で、北を切ったあとに北抜きをした局面では、「自分の北抜き」の計算で別の牌を変えてしまうことがありました。
- 二人がリーチしていると、「その牌の危険」を計算できないことがありました。両者のリーチ後にほかの人が切った牌を使う方法も加え、表示できる場面が増えました。

**ミスの一覧**
- 局の最後の一手の誤りを二つ修正しました。見逃した和了が「和了を選び、AI と同じ」と表示されていました。九種九牌を宣言した一手が一覧に出ていませんでした。

**以前に解析した牌譜は、すべてが自動で直るわけではありません。** 修正後の結果を見るには、その牌譜をもう一度読み込んでください。

**そのほかの修正**
- 条件を変えて再計算するとき、変えられるはずの手牌を変えられないことがあり、嶺上牌はまったく変えられませんでした。
- 条件を変えて再計算するとき、赤 5 を別の牌に変えると、普通の 5 の評価を黙って代わりに使っていました。今後は比較できないことを表示します。
- 条件を変えて再計算するとき、まだ捨て牌のない 1 巡目でも河の牌を変える項目を選べ、実行するとエラーになりました。鳴かれた牌も一覧に出ていました。どちらも出ないようにしました。
- 質問したあとに別の局面を見てから戻ると、回答が表示されませんでした。
- 解析中にホームへ戻っても、解析が終わると卓の画面に引き戻されました。
- 小さいウィンドウを最大化すると、卓が画面からはみ出しました。
- 言語を切り替えても一部のエラーは元の言語のままで、入力中の LLM の設定も消えていました。
- Miai の順位設定を変えても、解析し直すボタンが出ませんでした。
- 質問中に「停止」を押すと、LLM の提供元との接続をすぐに切るようになりました。以前は次のデータが届くまで切れず、余分なトークンを使うことがありました。
- LLM の説明の検査がより正確になりました。正しい文が書き直しになることが減り、影響が不明確な要素を理由にした文は見つけやすくなりました。
- 牌の交換、伏せ牌、和了後も続く形式など、特殊ルールの牌譜は、対応していないことをはっきり表示します。
- LLM の提供元によっては空のデータ行が届き、形式の誤りとみなして質問が失敗していました。
- RiichiLM、Akochan、Miai の GPU 版が途中で失敗すると、止まったままになったり、理由が表示されなかったりすることがありました。今後は停止して理由を表示します。
- 設定を開いている間、PyTorch のフォルダー全体を毎秒調べていたため、PC が重くなっていました。
- AI が一つのとき、変動を示す黒い線が要素グラフの外にはみ出すことがありました。
- 他家の加槓や暗槓に対して槍槓するかどうかを選ぶ場面で、対象の牌に印が付くようになりました。二人が同時にロンしたときの当たり牌にも正しく印が付きます。

**めったに気付かない小さな変更**
- コマンドラインで指定したポートが使用中のとき、黙って別のポートに変えず、そのことを表示します。
- 設定を続けて素早く変えると、前の変更が失われることがありました。LLM の設定を保存またはテストしている途中で設定を閉じると、エラーになっていました。
- 壊れた重みのファイルや圧縮ファイルを、より早く見つけて拒否します。PC で開いているほかのウェブページから、本ソフトの画面に接続されにくくなりました。
- 各家の点数を変えるとき、自分がリーチしている場合も 1000 点未満にはできません。

**牌譜保存スクリプト 0.5.1**
- 牌譜のデータが途中で切れていると、ページが固まることがある不具合を修正しました。スクリプト管理ツールが自動で更新します。ホームから入れ直すこともできます。

**わかっている問題**
- RiichiLM の公式の重みは、そのままウィンドウにドラッグできます。ほかの方が別に学習した RiichiLM の重みは、対になる `.json` ファイルがないと認識できませんが、ウィンドウは `.json` を受け付けません。二つのファイルを自分でモデルフォルダーに入れてください。以前の版も同じです。次の版で直す予定です。

**確認したこと**
- まっさらな Windows 11 で、新規インストールと 0.3.0 からの更新を確認しました。
- Python も Microsoft Visual C++ ランタイムも入っていない Windows 11 で、インストールしたソフトから PyTorch 実行環境（CPU 版）を実際に入れ、正常に計算できることを確認しました。

**まだ確認していないこと**
- GPU 版の PyTorch 実行環境は、今回は入れ直していません。
- LLM への質問機能は、今回の変更後は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したこともまだありません。

以前の版から更新する場合は、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

### インストール

**必要なもの**：64 ビット版の Windows 10（1809 以降）または Windows 11、AVX2 対応の CPU（2013 年以降の Intel・AMD ならほとんど対応）、約 600 MB の空き容量。Python などのインストールも管理者権限も要りません。

1. 上のインストーラーをダウンロードして実行します。
2. 初めて開いたら、画面の手順に従って AI の重み（四人麻雀用 125 MB、三人麻雀用 95 MB。どちらか一方で始められます）をダウンロードし、ウィンドウにドラッグします。重みはほかの方が学習したもので、本ソフトには同梱していません。
3. まずは「牌譜がない場合はサンプルを見る」をお試しください。自分の対局を検討するには、ホームの「雀魂の牌譜を保存するには」をご覧ください。

**青い画面で「Windows によって PC が保護されました」と出たら？** 毎年費用のかかるコード署名証明書を取得していないためです（本ソフトは無料です）。Windows は、まだあまり使われていないプログラムにこの画面を出します。「詳細情報」→「実行」を押すと進めます。心配な場合は：
- インストーラーの SHA-256 が上の値と同じか確認してください。PowerShell で：`Get-FileHash {file}`
- ソースコードはすべて公開しているので、自分でビルドできます（README の「ソースから実行」）。

**ご注意**：スクリプトで牌譜を読み取ることを雀魂の運営が認めているとは限らず、アカウントに影響する可能性があります。対局後の検討専用です。数値は使用している AI の好みであり、正解ではありません。

**開発に AI を使用しています**：本ソフトのコード、文書、翻訳の大部分は、人の指示のもとで AI が書いたものです。英語と日本語は、まだ母語話者の確認を受けていません。わかっている制限は README に書いてあります。間違いを見つけたら、Issues でお知らせください。

</details>
