# 为何切 / WhyDiscard / なぜ切る {version}

[中文](#zh) · [English](#en) · [日本語](#ja)

`{file}` · {size} MB
SHA-256: `{sha256}`

<a id="zh"></a>
## 中文

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### 0.3.0 更新了什么

这一版加入了**三人麻将**。**从旧版升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**三人麻将**
- 四人麻将能做的都能做：逐步回放、失误列表、要素表、自选两个选择、让 LLM 检验理由、几个 AI 并排。打开牌谱时自动认出人数。
- 拔北也是一次选择，AI 会评估该不该拔。要素表多了“自己拔的北”和“立直家拔的北”。
- 主页“没有牌谱？先看示例”后面有三人麻将的示例，放好权重就能试。

**要用三人麻将，需要两样东西**
- **三人麻将的 AI 权重。** 推荐 Hakugin（白銀）：在[它的下载页](https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases)下载 `hakugin-v8-boost1b-best.pth`（95 MB），拖进窗口。它由别人训练，许可是 CC-BY-NC-SA-4.0，不能商用。也可以用 Miai 的三人模型。
- **0.5.0 的牌谱保存脚本。** 旧脚本存不了三人牌谱。脚本管理器会自动更新；等不及的话，在 Tampermonkey 里手动检查更新，或从主页重新安装。

**四人麻将没有变**：结果和 0.2.0 一样。设置里的日麻 AI 现在分成四人和三人两组，各选各的。

**验证到什么程度**
- 用网上公开的 4 场雀魂三人牌谱（友人场，对手是电脑，共 14 局）核对过：内容读取完整，和牌的番数、符数和雀魂的记录全部一致。
- 用 Hakugin 自我对局的 411 个难局做过实验，拆要素的方法在三人麻将里同样成立，数字见 [实验结论](https://github.com/liberscape/whydiscard/blob/main/docs/实验结论.md)。
- LLM 讲解三人麻将，用真实服务试过几次，没有发现说错规则或编造数字。

**还没有验证的**
- 还没有在雀魂网页里实际保存过三人牌谱，也没有用段位场的三人牌谱测过。遇到打不开或算得不对的，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们。
- 没有在 Windows 10 上测过。国际服和日服也没有试过。

从 0.1.x 升级的，请也看一下 [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素表的比法变了）和 [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（关于 LLM key 的安全提醒）的说明。其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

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

<a id="en"></a>
## English

Other AIs tell you what to discard. This one tells you why. A **post-game** review app for riichi mahjong. Free and open source, and it always will be.

### What changed in 0.3.0

This version adds **three-player mahjong**. **To upgrade**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**Three-player games**
- Everything that works for four-player games works here too: replay, list of mistakes, factor charts, comparing any two choices, having the LLM test your reasons, and several AIs side by side. The app recognizes the number of players when you open a log.
- Declaring kita is a choice like any other, and the AI judges whether you should. The factor chart has two new factors: "Your kita" and "Riichi player's kita".
- A three-player sample is next to "No log yet? Try the sample" on the home page. It works as soon as you have added the weights.

**You need two things for three-player games**
- **Weights for a three-player AI.** Hakugin is recommended: download `hakugin-v8-boost1b-best.pth` (95 MB) from [its download page](https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases) and drop it into the window. It was trained by someone else and is licensed under CC-BY-NC-SA-4.0, so commercial use is not allowed. Miai's three-player model works too.
- **Version 0.5.0 of the log saver script.** Older versions cannot save three-player games. Your script manager updates it automatically. If you do not want to wait, check for updates in Tampermonkey or install it again from the home page.

**Four-player games have not changed**: the results are the same as in 0.2.0. In the settings, the mahjong AIs are now split into a four-player and a three-player group, and you choose for each separately.

**What has been checked**
- 4 three-player Mahjong Soul games published online (friendly rooms against computer players, 14 hands): everything was read completely, and the han and fu of every win matched Mahjong Soul's own record.
- 411 hard spots from Hakugin's self-play: the method of separating factors holds up in three-player games as well. The figures are in the [experiment report](https://github.com/liberscape/whydiscard/blob/main/docs/实验结论.md) (Chinese only).
- LLM explanations of three-player positions were tried a few times with a real service. No wrong rules or made-up numbers were found.

**Not verified yet**
- No three-player game has yet been saved from the actual Mahjong Soul page, and no three-player ranked match has been tested. If a log does not open or something looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues).
- The app has not been tested on Windows 10, and the script has not been tried on the international or Japanese servers.

If you are upgrading from 0.1.x, please also read the notes for [0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0), which changed how the factor chart compares things, and [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key. Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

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

<a id="ja"></a>
## 日本語

ほかの AI は「何切る」を教えます。これは「なぜ切る」を教えます。リーチ麻雀の**対局後**の検討ソフトです。無料のオープンソースで、今後も無料です。

### 0.3.0 の変更点

**三人麻雀**に対応しました。**以前の版からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**三人麻雀**
- 四人麻雀でできることはすべてできます。一手ずつの再生、ミスの一覧、要素グラフ、好きな二つの選択の比較、LLM による理由の検証、複数の AI の並列表示です。牌譜を開くと人数を自動で見分けます。
- 北抜きも一つの選択として扱い、抜くべきかどうかを AI が評価します。要素グラフには「自分の北抜き」と「リーチ者の北抜き」が加わりました。
- ホームの「牌譜がない場合はサンプルを見る」の横に、三人麻雀のサンプルがあります。重みを入れればすぐに試せます。

**三人麻雀を使うには、次の二つが必要です**
- **三人麻雀用の AI の重み。** おすすめは Hakugin（白銀）です。[ダウンロードページ](https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases)から `hakugin-v8-boost1b-best.pth`（95 MB）をダウンロードし、ウィンドウにドラッグしてください。ほかの方が学習したもので、ライセンスは CC-BY-NC-SA-4.0、商用利用はできません。Miai の三人麻雀モデルも使えます。
- **牌譜保存スクリプト 0.5.0。** 以前のスクリプトでは三人麻雀の牌譜を保存できません。スクリプト管理ツールが自動で更新します。すぐに使いたい場合は、Tampermonkey で更新を確認するか、ホームから入れ直してください。

**四人麻雀は変わりません**：結果は 0.2.0 と同じです。設定の麻雀 AI は四人麻雀用と三人麻雀用に分かれ、それぞれ別に選べます。

**確認したこと**
- ネット上に公開されている雀魂の三人麻雀の牌譜 4 対局（友人戦、相手はコンピューター、計 14 局）で確認しました。内容はすべて読み取れ、和了の翻数と符数も雀魂の記録とすべて一致しました。
- Hakugin の自己対局から選んだ 411 の難所で実験し、要素を分ける方法が三人麻雀でも成り立つことを確かめました。数値は[実験の結論](https://github.com/liberscape/whydiscard/blob/main/docs/实验结论.md)（中国語のみ）にあります。
- LLM による三人麻雀の説明は、実際のサービスで数回試しました。ルールの間違いや作り話の数値は見つかっていません。

**まだ確認していないこと**
- 雀魂のページから三人麻雀の牌譜を実際に保存したことはまだなく、段位戦の三人麻雀の牌譜でも試していません。開けない牌譜やおかしな結果があれば、[Issues](https://github.com/liberscape/whydiscard/issues) でお知らせください。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。

0.1.x から更新する場合は、[0.2.0](https://github.com/liberscape/whydiscard/releases/tag/v0.2.0)（要素グラフの比べ方の変更）と [0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)（LLM のキーに関するセキュリティの注意）の更新内容もご覧ください。そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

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
