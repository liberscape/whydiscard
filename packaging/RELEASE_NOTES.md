# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

**现在可以复盘天凤的牌谱了，四人、三人都可以。** 雀魂牌谱算出来的结果和 0.3.2 一样，以前分析过的牌谱不用重新导入。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**导入天凤牌谱**（主页的“怎么从天凤导入牌谱”）
- 用链接：贴上牌谱的地址（`https://tenhou.net/0/?log=…`），点“导入”。不用装脚本。链接里写了看哪一家的话，选座位时会标出来。链接不对或下载失败时，原来的链接会留着，改一下就能再试。
- 用文件：把天凤 Windows 版保存的 `.mjlog`，或 tenhou.net/6 导出的 JSON，拖进原来放牌谱的框。
- 导入后，回放、要素表、提问和牌谱记录都和雀魂的一样。番符按天凤的规则算：没有双倍役满，有没有赤五、能不能食断看牌谱里写的房间规则。

**联网和版权**
- 软件多了一种联网的情况：你贴上天凤的链接并点“导入”时，从天凤下载这一份牌谱，发出去的只有牌谱编号。不点就不会连，用文件导入也不联网。
- 天凤牌谱的著作权归天凤，[禁止再分发](https://tenhou.net/man/)。请只用来复盘，不要把牌谱文件发给别人或传到网上。

**很少碰到的小改动**
- 放进来的文件认不出来时，会列出支持哪几种牌谱。
- 正在读取牌谱时去了别的页面，读完后不会再被拉回选座位的页面。
- 三家和了流局时，最后打出的立直宣言牌被荣和，那次立直不再算成立。

**已知的问题**
- 大明杠、加杠之后打出的那张牌，别家决定鸣不鸣时，AI 还没有算上刚翻开的新宝牌。雀魂牌谱一直也是这样。
- 对局结束时场上还剩下的立直棒，天凤会加给第一名，软件显示的点数没有加。
- 大三元、大四喜包牌的那一局，算不出役种和番数，会写明“和牌谱里的对不上”。点数变化是对的。
- Windows 里显示网页的组件 WebView2 装了却启动不了时，软件只有一个空白窗口，没有提示。这时可以在命令行里用 `WhyDiscard.exe --browser` 改用浏览器打开。
- 用 Miai 分析时，它的数值整体偏大，个别很小的影响也可能被标成明显。
- 其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

**验证到什么程度**
- 用 39 份真实的天凤凤凰桌牌谱（四人 21 份、三人 18 份，共 328 局、283 次和牌）核对过：各家看到的内容没有矛盾，每局的点数都接得上，番数、符数和役满都和天凤的记录一致。
- 在全新的 Windows 11 里测过全新安装和从 0.3.2 升级，两种都用链接和文件导入过天凤牌谱。
- 在没有装过 Python 和微软运行库的 Windows 11 里，用安装好的软件实际装了一次 PyTorch 运行环境（CPU 版），装完能正常计算，删除后没有留下东西。

**还没有验证的**
- 天凤 Windows 版实际存下的 `.mjlog` 文件，以及没有赤五、不能食断的房间，只用合成的牌谱测过。三家和了和连续开杠，真实牌谱里没有碰到。
- 显卡版的 PyTorch 运行环境，这次没有重新装过。
- 向 LLM 提问的部分只用模拟服务测过，没有用真实的 LLM 重新测。
- 没有在 Windows 10 上测过。雀魂的国际服和日服没有试过，也还没有在雀魂网页里实际保存过三人牌谱。

遇到打不开或算得不对的天凤牌谱，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们，写上牌谱编号就行，不用附文件。

从更早的版本升级的，请也看一下 [0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（修好一批界面问题）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素表更准，部分牌谱要重新导入）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。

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

**You can now review Tenhou logs, four-player and three-player.** Results for Mahjong Soul logs are the same as in 0.3.2, so you do not need to import your logs again. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**Opening a Tenhou log** (see "How to open a log from Tenhou" on the home page)
- By link: paste the address of the log (`https://tenhou.net/0/?log=…`) and click "Open". No script is needed. If the link says which player it views, that seat is marked when you choose yours. If the link is wrong or the download fails, the link stays in the box so you can correct it.
- By file: drop a `.mjlog` saved by the Tenhou Windows app, or JSON exported from tenhou.net/6, into the usual log box.
- After that, the replay, factor charts, questions and saved games work as they do for Mahjong Soul. Han and fu follow Tenhou's rules: there is no double yakuman, and red fives and open tanyao depend on the table's rules recorded in the log.

**Network use and copyright**
- There is one new case in which the app goes online: when you paste a Tenhou link and click "Open", it downloads that one log from Tenhou, sending only the log ID. It never connects unless you click, and opening a file needs no connection.
- Tenhou holds the copyright to its logs and [forbids redistributing them](https://tenhou.net/man/) (page in Japanese). Please use them for review only, and do not send the files to others or post them online.

**Small changes you will rarely notice**
- When a file is not recognized, the app now lists the log formats it supports.
- If you go to another page while a log is being read, you are no longer pulled back to the seat selection.
- When a hand is aborted because three players win on the same discard, a riichi declared with that discard no longer counts as made.

**Known issues**
- After an open kan or an added kan, when other players decide whether to call the next discard, the AI does not yet count the newly revealed dora. This has always been the case for Mahjong Soul logs too.
- Riichi sticks left on the table at the end of a game go to first place on Tenhou. The scores shown in the app do not include them.
- In a round where a player is liable for Big Three Dragons or Big Four Winds (pao), the yaku and han cannot be worked out, and the app says that they do not match the log. The change in points is correct.
- If WebView2, the Windows component that displays the window, is installed but cannot start, the app shows only an empty window without any message. In that case, run `WhyDiscard.exe --browser` from the command line to use your browser instead.
- Miai's values are larger overall, so when you use it, a few very small effects may be marked as clear.
- Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

**What has been checked**
- 39 real logs from Tenhou's Houou (Phoenix) tables (21 four-player, 18 three-player; 328 hands, 283 wins): what each player sees is consistent, the scores carry over from hand to hand, and the han, fu and yakuman all match Tenhou's own record.
- A new installation and an upgrade from 0.3.2, each on a clean Windows 11. Tenhou logs were opened by link and by file in both.
- On a clean Windows 11 without Python or the Microsoft Visual C++ runtime, the installed app downloaded and installed the PyTorch runtime (CPU version). It ran correctly afterwards, and nothing was left behind after removing it.

**Not verified yet**
- `.mjlog` files actually saved by the Tenhou Windows app, and tables without red fives or without open tanyao, were only tested with made-up logs. The real logs contained no triple ron and no consecutive kans.
- The GPU version of the PyTorch runtime was not installed again for this release.
- The LLM feature was tested only with a simulated service, not with a real LLM.
- The app has not been tested on Windows 10. The Mahjong Soul script has not been tried on the international or Japanese servers, and no three-player game has yet been saved from the actual Mahjong Soul page.

If a Tenhou log does not open or something looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues). The log ID is enough; do not attach the file.

If you are upgrading from an earlier version, please also read the notes for [0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2) (many interface fixes), [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1) (more accurate factor charts; some logs need to be imported again), [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key.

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

**天鳳の牌譜を検討できるようになりました。四人麻雀も三人麻雀も使えます。** 雀魂の牌譜の計算結果は 0.3.2 と同じなので、以前に解析した牌譜を読み込み直す必要はありません。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**天鳳の牌譜の読み込み**（ホームの「天鳳の牌譜を読み込むには」）
- リンクから：牌譜の URL（`https://tenhou.net/0/?log=…`）を貼り付けて「読み込む」を押します。スクリプトは要りません。URL に視点が書かれていれば、席を選ぶときに示します。URL の間違いやダウンロードの失敗があっても URL は残るので、直してもう一度試せます。
- ファイルから：天鳳の Windows 版で保存した `.mjlog`、または tenhou.net/6 で書き出した JSON を、いつもの牌譜の枠にドラッグします。
- 読み込んだあとの再生、要素グラフ、質問、牌譜の記録は雀魂と同じです。翻と符は天鳳のルールで計算します。ダブル役満はなく、赤ドラと喰いタンの有無は牌譜に書かれた卓のルールに従います。

**通信と著作権**
- ソフトが通信する場合が一つ増えました。天鳳の URL を貼り付けて「読み込む」を押したときに、その牌譜だけを天鳳からダウンロードします。送るのは牌譜の ID だけです。押さなければ通信せず、ファイルから読み込むときも通信しません。
- 天鳳の牌譜の著作権は天鳳にあり、[再配布は禁止されています](https://tenhou.net/man/)。検討のためだけに使い、牌譜ファイルを人に渡したりネットに載せたりしないでください。

**めったに気付かない小さな変更**
- 認識できないファイルを入れたとき、対応している牌譜の種類を表示します。
- 牌譜の読み込み中に別のページへ移っても、席を選ぶページに引き戻されなくなりました。
- 三家和で流局したとき、ロンされた牌で宣言したリーチを成立として扱わないようにしました。

**わかっている問題**
- 大明槓・加槓のあとに切られた牌を鳴くかどうかの判断では、めくられたばかりの新ドラを AI がまだ数えていません。雀魂の牌譜でも以前から同じです。
- 対局終了時に場に残ったリーチ棒は、天鳳では 1 位のものになりますが、本ソフトの点数には含まれていません。
- 大三元・大四喜の責任払い（包）があった局では、役と翻数を計算できず、牌譜と一致しないと表示します。点数の増減は正しく表示されます。
- 画面の表示に使う Windows の部品 WebView2 が、入っているのに起動できない場合、空白のウィンドウだけが表示され、何も知らせません。そのときは、コマンドラインで `WhyDiscard.exe --browser` を実行すると、ブラウザで開けます。
- Miai は数値が全体に大きいため、ごく小さな影響が「はっきりしている」と表示されることがあります。
- そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

**確認したこと**
- 天鳳の鳳凰卓の実際の牌譜 39 対局（四人麻雀 21、三人麻雀 18、計 328 局・283 回の和了）で確認しました。各家から見える内容に矛盾はなく、点数は局ごとにつながり、翻数・符数・役満も天鳳の記録とすべて一致しました。
- まっさらな Windows 11 で、新規インストールと 0.3.2 からの更新を確認しました。どちらでも、天鳳の牌譜をリンクとファイルの両方から読み込みました。
- Python も Microsoft Visual C++ ランタイムも入っていない Windows 11 で、インストールしたソフトから PyTorch 実行環境（CPU 版）を実際に入れ、正常に計算できること、削除後に何も残らないことを確認しました。

**まだ確認していないこと**
- 天鳳の Windows 版で実際に保存した `.mjlog` ファイルと、赤なし・喰いタンなしの卓は、作り物の牌譜でしか試していません。三家和と連続の槓は、実際の牌譜に出てきませんでした。
- GPU 版の PyTorch 実行環境は、今回は入れ直していません。
- LLM への質問機能は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したこともまだありません。

開けない天鳳の牌譜やおかしな結果があれば、[Issues](https://github.com/liberscape/whydiscard/issues) で知らせてください。牌譜の ID だけで十分です。ファイルは添付しないでください。

以前の版から更新する場合は、[0.3.2](https://github.com/liberscape/whydiscard/releases/tag/v0.3.2)（画面まわりの修正）、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素グラフがより正確に。一部の牌譜は読み込み直しが必要）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。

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
