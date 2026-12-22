# 为何切 / WhyDiscard / なぜ切る {version}

`{file}` · {size} MB
SHA-256: `{sha256}`

<details>
<summary><b>中文</b>（点开）</summary>

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### {version} 更新了什么

这一版只修问题，没有新功能。算出来的结果和 0.3.1 一样，以前分析过的牌谱不用重新导入。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**导入牌谱和放入权重**
- 把超过 20 MB 的文件拖进牌谱框，以前会说“连不上本机程序，它可能已经关闭”。现在直接说文件太大，不像一份牌谱。
- 把 AI 的权重拖进了牌谱框，现在会告诉你这是权重，点一下就能放进模型文件夹。
- 别人另外训练的 RiichiLM 权重，现在可以连同配套的 `.json` 一起拖进窗口。0.3.1 的说明里提过这个问题。只拖 `.pt` 时，会提醒你还要配套的 `.json`。
- 自己把 RiichiLM 的权重放进模型文件夹时，`.json` 后放也认得出来，不用再点“重新扫描”。
- 牌谱内容残缺时，以前会显示一句英文的程序错误。现在会说明是第几局读不出来。
- 一次选择都没有的牌谱，不再显示“NaN% 和 AI 一样”。

**提问**
- 提问还在回答时打开另一份牌谱，那边的“检验”按钮会一直是灰的，有时还一直转圈，回答结束了也不恢复。已经修好。
- 没写完的理由，会出现在另一份牌谱里位置相同的那一手。现在各归各的。
- 提问后去看别的手，这次提问要是失败了，翻回来看不到原因。现在能看到。
- 别的手的回答出来时，不再打断你正在输入的字。
- LLM 思考得很长时，软件自己会白白占用很多 CPU：思考 4 万字，总共要占约 24 秒。现在约 0.2 秒。

**界面**
- 窗口偏矮偏窄时（例如 1024×700），手牌下方的按钮会换成两行，第二行被切掉一部分。已经修好。
- 同时比较几个 AI、并且自己选了两个选择来对比时，切换语言后，AI 名字里的说明还是原来的语言。已经修好。

**PyTorch 运行环境的安装和删除**
- 恰好在下载刚启动的那一瞬间点取消，以前要等它下载完才停。现在几秒内就停。
- 删除运行环境时，会把只给它用的下载工具（约 33 MB）一起删掉。没有装成或中途取消时，也不再留下这个工具和它专用的 Python（共约 100 MB）。

**安全**
- 联网时不再信任 eMudhra 的 8 张中间证书，它们的私钥已经泄露，有人可能用来冒充 LLM 服务商的网站，截走你的 key。名单和 Python 官方的相同。这是预防，我们没有收到过这样的报告。
- 自带的 Node 从 26.7.0 换成 26.15.1，包含这段时间官方的安全修复。它在这里只运行本软件自己的脚本。自带的 Python 仍是 3.13.17，因为官方不再提供更新的 3.13 的 Windows 程序。

**很少碰到的小改动**
- 放入权重时中途失败（比如磁盘满了），以前只说“文件没有读完整”。现在会说出真正的原因。放入超过 8 GB 的文件时，也会直接说文件太大。
- 后台计算要素表时，界面偶尔一次没连上本机程序，以前就不再更新了。现在过 5 秒再试。
- 认不出来的权重，软件升级以后会自动重新识别一次。
- 电脑上登记的文件类型被别的软件改过时，也能正常显示界面。

**已知的问题**
- Windows 里显示网页的组件 WebView2 装了却启动不了时，软件只有一个空白窗口，没有提示。这时可以在命令行里用 `WhyDiscard.exe --browser` 改用浏览器打开。
- 大三元、大四喜包牌的那一局，算不出役种和番数，会写明“和牌谱里的对不上”。点数变化是对的。
- 用 Miai 分析时，它的数值整体偏大，个别很小的影响也可能被标成明显。
- 其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

**验证到什么程度**
- 在全新的 Windows 11 里测过全新安装和从 0.3.1 升级。
- 在没有装过 Python 和微软运行库的 Windows 11 里，用安装好的软件实际装了一次 PyTorch 运行环境（CPU 版），装完能正常计算，删除后没有留下东西。

**还没有验证的**
- 显卡版的 PyTorch 运行环境，这次没有重新装过。
- 向 LLM 提问的部分只用模拟服务测过，没有用真实的 LLM 重新测。
- 没有在 Windows 10 上测过。国际服和日服也没有试过，也还没有在雀魂网页里实际保存过三人牌谱。

从更早的版本升级的，请也看一下 [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素表更准，部分牌谱要重新导入）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻将）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。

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

This version only fixes problems and adds no new features. The results are the same as in 0.3.1, so you do not need to import your logs again. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**Importing logs and adding weights**
- Dropping a file over 20 MB into the log box used to say "Cannot reach the local program. It may have been closed." The app now says that the file is too large to be a game log.
- If you drop an AI weight file into the log box, the app now tells you so, and one click adds it to the model folder.
- RiichiLM weights trained by others can now be dropped into the window together with their matching `.json` file. The 0.3.1 notes mentioned this problem. If you drop only the `.pt` file, the app reminds you that the `.json` file is needed too.
- When you put RiichiLM weights into the model folder yourself, they are recognized even if the `.json` file is added later. You no longer need to click "Rescan".
- An incomplete game log used to show a raw program error. The app now says which round could not be read.
- A log without any decisions no longer shows "NaN% same as the AI".

**Asking questions**
- If you opened another log while a question was still being answered, the "Test" button there stayed gray, sometimes with a spinner, even after the answer had finished. Fixed.
- A reason you had not finished writing appeared at the same position in another log. Each log now keeps its own.
- If you looked at another decision and the question then failed, the reason for the failure was not shown when you came back. Now it is.
- When the answer for another decision arrives, it no longer interrupts what you are typing.
- When the LLM thought for a long time, the app itself wasted a lot of CPU time: about 24 seconds in total for 40,000 characters of thinking. It now takes about 0.2 seconds.

**Interface**
- In small windows (for example 1024×700), the buttons below your hand wrapped onto two rows and the second row was partly cut off. Fixed.
- When several AIs were compared on two choices you had picked yourself, the description in an AI's name stayed in the old language after you switched languages. Fixed.

**Installing and removing the PyTorch runtime**
- If you clicked cancel at the very moment a download was starting, it stopped only after the download had finished. It now stops within a few seconds.
- Removing the runtime now also removes the download tool that only it uses (about 33 MB). A failed or cancelled installation no longer leaves behind this tool and the runtime's own Python (about 100 MB together).

**Security**
- The app no longer trusts eight intermediate certificates from eMudhra. Their private keys have been leaked, and someone could use them to impersonate your LLM provider's website and steal your key. The list is the same as the official Python one. This is a precaution; we have received no reports of such a case.
- The bundled Node was updated from 26.7.0 to 26.15.1, which includes the official security fixes made since then. Here it only runs the app's own scripts. The bundled Python is still 3.13.17, because no newer Windows builds of Python 3.13 are published.

**Small changes you will rarely notice**
- When adding a weight file failed partway, for example because the disk was full, the app only said that the file was not read completely. It now gives the real reason. For files over 8 GB, it now says that the file is too large.
- If the window failed to reach the local program once while factor charts were being calculated in the background, it stopped updating. It now tries again after 5 seconds.
- Weight files that were not recognized are checked again automatically after the app is upgraded.
- The window is displayed correctly even if other software has changed the file types registered on your PC.

**Known issues**
- If WebView2, the Windows component that displays the window, is installed but cannot start, the app shows only an empty window without any message. In that case, run `WhyDiscard.exe --browser` from the command line to use your browser instead.
- In a round where a player is liable for Big Three Dragons or Big Four Winds (pao), the yaku and han cannot be worked out, and the app says that they do not match the log. The change in points is correct.
- Miai's values are larger overall, so when you use it, a few very small effects may be marked as clear.
- Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

**What has been checked**
- A new installation and an upgrade from 0.3.1, each on a clean Windows 11.
- On a clean Windows 11 without Python or the Microsoft Visual C++ runtime, the installed app downloaded and installed the PyTorch runtime (CPU version). It ran correctly afterwards, and nothing was left behind after removing it.

**Not verified yet**
- The GPU version of the PyTorch runtime was not installed again for this release.
- The LLM feature was tested only with a simulated service, not with a real LLM.
- The app has not been tested on Windows 10, and the script has not been tried on the international or Japanese servers. No three-player game has yet been saved from the actual Mahjong Soul page.

If you are upgrading from an earlier version, please also read the notes for [0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1) (more accurate factor charts; some logs need to be imported again), [0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0) (three-player mahjong), [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key.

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

不具合の修正だけで、新しい機能はありません。計算結果は 0.3.1 と同じなので、以前に解析した牌譜を読み込み直す必要はありません。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**牌譜の読み込みと重みの追加**
- 20 MB を超えるファイルを牌譜の枠にドラッグすると、「ローカルのプログラムに接続できません。終了している可能性があります」と表示されていました。今後は、ファイルが大きすぎて牌譜ではないようだと表示します。
- AI の重みを牌譜の枠にドラッグすると、重みであることを知らせ、クリック一つでモデルフォルダに入れられるようになりました。
- ほかの方が別に学習した RiichiLM の重みを、対になる `.json` と一緒にウィンドウへドラッグできるようになりました。0.3.1 の説明に書いた問題です。`.pt` だけをドラッグすると、`.json` も必要なことを知らせます。
- RiichiLM の重みを自分でモデルフォルダに置く場合、`.json` をあとから入れても認識します。「再スキャン」を押す必要はなくなりました。
- 内容が欠けた牌譜では、英語のプログラムエラーがそのまま表示されていました。今後は、第何局を読み込めないかを表示します。
- 選択する場面が一つもない牌譜で「NaN%」と表示されなくなりました。

**質問**
- 回答中に別の牌譜を開くと、そちらの「検証」ボタンが押せないままになり、読み込み中の表示が残ることもありました。回答が終わっても元に戻りませんでした。修正しました。
- 書きかけの理由が、別の牌譜の同じ位置の局面に表示されていました。牌譜ごとに分けて保存するようにしました。
- 質問したあとに別の局面を見ている間に質問が失敗すると、戻っても理由がわかりませんでした。表示するようにしました。
- 別の局面の回答が届いても、入力中の文字が中断されなくなりました。
- LLM の思考が長いとき、ソフト自体が CPU を無駄に使っていました（4 万字の思考で合計約 24 秒）。約 0.2 秒になりました。

**画面**
- ウィンドウが小さいとき（1024×700 など）、手牌の下のボタンが 2 行になり、2 行目の一部が切れていました。修正しました。
- 複数の AI を並べ、自分で選んだ二つの選択を比べているときに言語を切り替えると、AI の名前に付く説明が元の言語のまま残っていました。修正しました。

**PyTorch 実行環境のインストールと削除**
- ダウンロードが始まる瞬間にキャンセルを押すと、ダウンロードが終わるまで止まりませんでした。数秒で止まるようになりました。
- 実行環境を削除すると、専用のダウンロードツール（約 33 MB）も一緒に削除します。インストールに失敗したときやキャンセルしたときも、このツールと専用の Python（合わせて約 100 MB）が残らなくなりました。

**セキュリティ**
- eMudhra の中間証明書 8 枚を信頼しないようにしました。秘密鍵が流出しており、LLM の提供元のサイトになりすましてキーを盗むのに使われるおそれがあります。対象は Python 公式のものと同じです。予防のための変更で、被害の報告は受けていません。
- 同梱の Node を 26.7.0 から 26.15.1 に更新しました。この間の公式のセキュリティ修正が含まれます。本ソフトでは自前のスクリプトの実行にだけ使っています。同梱の Python は 3.13.17 のままです。これより新しい 3.13 の Windows 版は公式に提供されていないためです。

**めったに気付かない小さな変更**
- 重みの追加が途中で失敗したとき（ディスクがいっぱいの場合など）、「最後まで読み込めませんでした」としか表示されませんでした。本当の理由を表示するようにしました。8 GB を超えるファイルでは、大きすぎることを表示します。
- 要素グラフをバックグラウンドで計算している間に、画面がローカルのプログラムに一度でも接続できないと、更新が止まっていました。5 秒後にもう一度試すようにしました。
- 認識できなかった重みは、ソフトの更新後に自動でもう一度調べます。
- PC に登録されているファイルの種類がほかのソフトに変えられていても、画面を正しく表示します。

**わかっている問題**
- 画面の表示に使う Windows の部品 WebView2 が、入っているのに起動できない場合、空白のウィンドウだけが表示され、何も知らせません。そのときは、コマンドラインで `WhyDiscard.exe --browser` を実行すると、ブラウザで開けます。
- 大三元・大四喜の責任払い（包）があった局では、役と翻数を計算できず、牌譜と一致しないと表示します。点数の増減は正しく表示されます。
- Miai は数値が全体に大きいため、ごく小さな影響が「はっきりしている」と表示されることがあります。
- そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

**確認したこと**
- まっさらな Windows 11 で、新規インストールと 0.3.1 からの更新を確認しました。
- Python も Microsoft Visual C++ ランタイムも入っていない Windows 11 で、インストールしたソフトから PyTorch 実行環境（CPU 版）を実際に入れ、正常に計算できること、削除後に何も残らないことを確認しました。

**まだ確認していないこと**
- GPU 版の PyTorch 実行環境は、今回は入れ直していません。
- LLM への質問機能は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。雀魂のページから三人麻雀の牌譜を実際に保存したこともまだありません。

以前の版から更新する場合は、[0.3.1](https://github.com/liberscape/whydiscard/releases/tag/v0.3.1)（要素グラフがより正確に。一部の牌譜は読み込み直しが必要）、[0.3.0](https://github.com/liberscape/whydiscard/releases/tag/v0.3.0)（三人麻雀）、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）、[0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。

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
