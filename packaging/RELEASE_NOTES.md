# 为何切 / WhyDiscard / なぜ切る {version}

[中文](#zh) · [English](#en) · [日本語](#ja)

`{file}` · {size} MB
SHA-256: `{sha256}`

<a id="zh"></a>
## 中文

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### 0.2.0 更新了什么

这一版改了有人立直时要素表的比法。**从 0.1.0 或 0.1.1 升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。

**升级后，有人立直的手，要素表会和以前不一样**
- 以前把别家的立直和点数、宝牌放在一起排名，立直几乎总排第一：我们测的 560 手里占 88%。这等于没说，还会低估别的要素。
- 现在默认把立直当作前提。第一行变成“含立直的局面”，表示面对立直时，这一手本身偏向哪边；下面只比较其余要素。没有立直时合计会是多少，另写在图下面。
- 立直以外没有影响明显的要素时，会直接说明。这并不少见，测试里约四成的攻防局面是这样。
- AI 的选择、合计和失误列表都没有变。以前分析过的牌谱也按新的比法显示，不用重新导入。
- 想用以前的比法，在设置的“失误、对比与时间轴”里关掉“把别家立直当作前提”。

**新增：这张牌的危险起了多大作用**
- 两边危险度明显不同时，把危险的那张牌改成立直家的现物，再算一次，写出合计会变成多少。变化大，说明关键是这张牌危险；变化不大，就是别的原因。
- 立直家牌河里没有合适的牌能换时，不会显示这一句。同时用几个 AI 时，只用主 AI 算。不想看可以在设置里关掉。
- 你的理由交给 LLM 检验时，讲解也用同样的比法，并能引用这个结果。

**还没有验证的**
- 上面的比例来自 AI 自我对局的牌谱（用 Mortal 298k 算），没有用真人牌谱测过。
- LLM 的讲解改过之后只用模拟服务测过，没有用真实的 LLM 测。
- 没有在 Windows 10 上测过。国际服和日服也没有试过。

还在用 0.1.0 的，请也看一下 [0.1.1 的更新说明](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)，里面有关于 LLM key 的安全提醒。其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

### 安装

**需要**：Windows 10（1809 以上）或 Windows 11，64 位；支持 AVX2 的 CPU（2013 年以后的大多数 Intel 和 AMD）；约 600 MB 硬盘空间。不用安装 Python 或别的东西，也不需要管理员权限。

1. 下载上面的安装包，双击运行。
2. 第一次打开时，按界面上的说明下载 AI 的权重（125 MB），拖进窗口。权重由别人训练，不能随本软件分发。
3. 点“没有牌谱？先看示例”试一下；要复盘自己的对局，按主页的“怎么从雀魂保存牌谱”做。

**Windows 弹出蓝色的“Windows 已保护你的电脑”？** 这是因为安装包没有买代码签名证书（每年要花钱，本项目不收费），Windows 对没见过的程序都会这样提示。点“更多信息”→“仍要运行”即可。不放心的话：
- 核对安装包的 SHA-256，应当和上面的一致。在 PowerShell 里运行：`Get-FileHash {file}`
- 全部源码都公开，可以自己编译（见 README 的“从源码运行”）。

**请注意**：用脚本读取牌谱，雀魂官方未必认可，可能有账号风险。只用于赛后复盘。数值反映所用 AI 的偏好，不是标准答案。

**开发中使用了 AI**：本软件的代码、文档和翻译大部分是在人的指导下由 AI 编写的，英文和日文还没有经过母语者校对。已知的限制写在 README 里。发现错误请到 Issues 告诉我们。

<a id="en"></a>
## English

Other AIs tell you what to discard. This one tells you why. A **post-game** review app for riichi mahjong. Free and open source, and it always will be.

### What changed in 0.2.0

This version changes how the factor table compares things when someone is in riichi. **To upgrade from 0.1.0 or 0.1.1**, close the app and run the new installer. Your settings, analyzed games and weights are kept.

**After upgrading, factor tables look different when someone is in riichi**
- Opponents' riichi used to be ranked together with scores and dora, and it almost always came first: in 88% of the 560 decisions we tested. That tells you nothing, and it also made the other factors look smaller than they are.
- By default, the riichi is now taken as given. The first row is "Position with riichi", which shows which way the position itself leans when facing the riichi. Only the other factors are compared below it. What the total would be without the riichi is written below the chart.
- If nothing apart from the riichi has a clear effect, the app says so. This is not rare: it was the case for about 40% of the push/fold decisions we tested.
- The AI's choices, the totals and the list of mistakes have not changed. Games you analyzed before are also shown the new way, with no need to import them again.
- To go back to the old comparison, turn off "Treat opponents' riichi as a given" under Settings → Mistakes, comparison and timeline.

**New: how much the tile's danger mattered**
- When one side is clearly more dangerous, the app makes the dangerous tile genbutsu against the riichi player, computes the position again and shows what the total would become. A large change means the danger of that tile is the key point. A small one means it is something else.
- If no tile in the riichi player's discards can be swapped, this sentence is left out. With several AIs, only the main AI is used for it. You can turn it off in the settings.
- When the LLM tests your reason, its explanation uses the same comparison and can refer to this result.

**Not verified yet**
- The percentages above come from games the AI played against itself, computed with Mortal 298k. They have not been measured on games between people.
- The changes to the LLM explanations were tested only with a simulated service, not with a real LLM.
- The app has not been tested on Windows 10, and the script has not been tried on the international or Japanese servers.

If you are still on 0.1.0, please also read the [notes for 0.1.1](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1), which include a security notice about your LLM key. Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

### Installation

**Requirements**: 64-bit Windows 10 (1809 or later) or Windows 11; a CPU with AVX2 (most Intel and AMD CPUs made after 2013); about 600 MB of disk space. You do not need Python, any other software or administrator rights.

1. Download the installer above and run it.
2. The first time you open the app, follow the steps on screen to download the AI weights (125 MB) and drop the file into the window. Other people trained the weights, so they are not distributed with this app.
3. Click "No log yet? Try the sample" to look around. To review your own games, see "How to save a log from Mahjong Soul" on the home page.

**Windows shows a blue "Windows protected your PC" screen?** The installer has no code signing certificate, which costs money every year, and this project takes none. Windows shows this screen for any program it has not seen often. Click "More info", then "Run anyway". If you want to be sure:
- Check that the SHA-256 of the installer matches the one above. In PowerShell: `Get-FileHash {file}`
- All source code is public, so you can build it yourself (see "Run from source" in the README).

**Please note**: Mahjong Soul may not approve of reading game records with a script, so there may be a risk to your account. For reviewing finished games only. The numbers show the preferences of the AI in use, not the correct answer.

**Made with the help of AI**: most of the code, documents and translations were written by AI under human direction, and the English and Japanese texts have not been checked by native speakers yet. Known limits are listed in the README. If you find a mistake, please open an issue.

<a id="ja"></a>
## 日本語

ほかの AI は「何切る」を教えます。これは「なぜ切る」を教えます。リーチ麻雀の**対局後**の検討ソフトです。無料のオープンソースで、今後も無料です。

### 0.2.0 の変更点

リーチがある局面での、要素表の比べ方を変えました。**0.1.0 または 0.1.1 からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。

**更新後は、リーチがある局面の要素表が以前と変わります**
- これまでは他家のリーチを点数やドラと並べて順位を付けていたため、ほとんどいつもリーチが 1 位でした（調べた 560 手のうち 88%）。これでは何も言っていないのと同じで、ほかの要素の影響も実際より小さく出ていました。
- 今後は、既定でリーチを前提として扱います。最初の行は「リーチ込みの局面」で、リーチに対してこの一手そのものがどちら寄りかを示します。その下では、ほかの要素だけを比べます。リーチがなければ合計がいくつになるかは、図の下に書きます。
- リーチ以外にはっきり影響した要素がないときは、そのとおりに書きます。珍しいことではなく、調べた押し引きの局面の約 4 割がそうでした。
- AI の選択、合計、ミスの一覧は変わりません。以前に解析した牌譜も新しい比べ方で表示されるので、読み込み直す必要はありません。
- 以前の比べ方に戻すには、設定の「ミス・比較・タイムライン」で「他家のリーチを前提とする」をオフにしてください。

**追加：その牌の危険がどれだけ影響したか**
- 二つの選択の危険度がはっきり違うとき、危険な方の牌をリーチ者の現物に変えてもう一度計算し、合計がいくつになるかを書きます。大きく変わるなら、決め手はその牌の危険さです。あまり変わらなければ、別の理由です。
- リーチ者の河に入れ替えられる牌がないときは、この一文は出ません。複数の AI を使っているときは、メイン AI だけで計算します。設定でオフにできます。
- あなたの理由を LLM が検証するときも、同じ比べ方で説明し、この結果を引用できます。

**まだ確認していないこと**
- 上の割合は、AI どうしの対局の牌譜を Mortal 298k で計算したものです。人の対局の牌譜では調べていません。
- LLM の説明は、今回の変更後は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。

まだ 0.1.0 をお使いの場合は、[0.1.1 の更新内容](https://github.com/liberscape/whydiscard/releases/tag/v0.1.1)もご覧ください。LLM のキーに関するセキュリティの注意があります。そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

### インストール

**必要なもの**：64 ビット版の Windows 10（1809 以降）または Windows 11、AVX2 対応の CPU（2013 年以降の Intel・AMD ならほとんど対応）、約 600 MB の空き容量。Python などのインストールも管理者権限も要りません。

1. 上のインストーラーをダウンロードして実行します。
2. 初めて開いたら、画面の手順に従って AI の重み（125 MB）をダウンロードし、ウィンドウにドラッグします。重みはほかの方が学習したもので、本ソフトには同梱していません。
3. まずは「牌譜がない場合はサンプルを見る」をお試しください。自分の対局を検討するには、ホームの「雀魂の牌譜を保存するには」をご覧ください。

**青い画面で「Windows によって PC が保護されました」と出たら？** 毎年費用のかかるコード署名証明書を取得していないためです（本ソフトは無料です）。Windows は、まだあまり使われていないプログラムにこの画面を出します。「詳細情報」→「実行」を押すと進めます。心配な場合は：
- インストーラーの SHA-256 が上の値と同じか確認してください。PowerShell で：`Get-FileHash {file}`
- ソースコードはすべて公開しているので、自分でビルドできます（README の「ソースから実行」）。

**ご注意**：スクリプトで牌譜を読み取ることを雀魂の運営が認めているとは限らず、アカウントに影響する可能性があります。対局後の検討専用です。数値は使用している AI の好みであり、正解ではありません。

**開発に AI を使用しています**：本ソフトのコード、文書、翻訳の大部分は、人の指示のもとで AI が書いたものです。英語と日本語は、まだ母語話者の確認を受けていません。わかっている制限は README に書いてあります。間違いを見つけたら、Issues でお知らせください。
