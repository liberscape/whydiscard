# 为何切 / WhyDiscard / なぜ切る {version}

[中文](#zh) · [English](#en) · [日本語](#ja)

`{file}` · {size} MB
SHA-256: `{sha256}`

<a id="zh"></a>
## 中文

别的 AI 告诉你何切，它告诉你为何切。日麻**赛后**复盘软件，免费开源，永不收费。

### 0.1.1 更新了什么

这一版主要是修复问题。**从 0.1.0 升级**：关掉软件，直接运行新的安装包。设置、分析过的牌谱和权重都会保留。0.1.0 没有检查更新的功能，所以不会提示你升级。

**安全**
- 0.1.0 把 LLM 的 key 以明文存在 `llm.json` 里。现在用你的 Windows 账号加密保存，升级后第一次打开时，旧的会自动转换。如果你把这个文件发给过别人，或备份到了别处，建议到服务商那里换一个新 key。

**修复：打不开、卡住、丢东西**
- 在刚装好的 Windows 上，安装额外组件、连接 OpenAI 等部分 LLM 服务商时会报连不上。原因是系统缺少根证书，不是你的网络有问题。现在软件自带一份。
- 没装过微软 VC 运行库的电脑上，安装 PyTorch 运行环境总是失败，RiichiLM 和 Miai 的显卡版都用不了。
- 默认端口被 Windows 保留时，0.1.0 会打不开（开着 Hyper-V、WSL 的电脑常遇到）。现在会自动换一个端口。
- 换了端口后，界面设置会像全丢了一样。现在设置存在数据文件夹里，以前的自动搬过来。
- 后台计算要素表时出错，界面会一直等下去。现在会说明原因，接着算别的手，也可以点“再算一次”。
- 没有放权重时，打不开以前分析过的牌谱。
- 更换 PyTorch 运行环境失败或中途取消时，原来装好的会丢失。
- 软件意外退出后，会留下含有牌谱内容的临时文件。现在下次启动时会清掉。

**修复：结果不对或容易误解**
- **用 Miai 分析东风战的结果不准。** Miai 能区分东风战和半庄，0.1.0 却一律按半庄传给它。已经改正。以前用 Miai 分析过的东风战，要重新导入牌谱才会得到正确的结果。
- 其他 AI 都把东风战当成半庄，越接近终局越不准。这一点软件改变不了，现在遇到东风战会提醒。
- 有一项检验和你的理由对不上时，LLM 仍可能写“理由成立”。现在最多只能写“部分成立”。
- 有的要素平均影响不明显，在这一手里单独去掉却变化很大，图和检验看起来互相矛盾。现在图下面会说明。
- “攻防难局”把两边差不多安全的手也标了进去。现在只标危险度明显不同的，所以标出来的会比以前少，要素表不受影响。
- LLM 复述你写的牌和数字时，会被误当成编造的数字退回重写。
- 主 AI 换成别的以后，给 LLM 的提示词和界面说明仍写着 Mortal。
- 切换语言后，检验名称和“测试连接”的结果不跟着换。

**新增**
- 每局结束时显示役种、番、符和点数。按手牌算出，和点数变化对得上才显示。
- 打开牌谱时，先列出和 AI 差得最多的三手（可以在设置里关掉）。
- 设置的“关于”里有“检查更新”。点了才会连接 GitHub 查一次，不会自动检查，也不会自动下载。
- 窗口较小时，不用滚动也能看到手牌。
- 雀魂脚本 0.4.0：另外记下对局类型和里宝牌；牌谱下载失败时说明原因。已经装了脚本的，脚本管理器会自动更新。

**还没有验证的**
- 雀魂脚本新记的对局类型和里宝牌，只用模拟数据测过，没有在真实页面上核对。读不出来时不会写入，不影响保存牌谱。
- 向 LLM 提问的部分，这一版改过之后只用模拟服务测过，没有用真实的 LLM 重新测。
- 没有在 Windows 10 上测过。国际服和日服也没有试过。

其他已知的限制写在 [README](https://github.com/liberscape/whydiscard#readme) 里。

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

### What changed in 0.1.1

This version mainly fixes problems. **To upgrade from 0.1.0**, close the app and run the new installer. Your settings, analyzed games and weights are kept. Version 0.1.0 has no update check, so it will not tell you about this release.

**Security**
- Version 0.1.0 stored your LLM key as plain text in `llm.json`. The key is now encrypted with your Windows account, and an old key is converted the first time you open the new version. If you ever sent that file to someone or backed it up elsewhere, we recommend replacing the key with your provider.

**Fixed: not starting, hanging, losing things**
- On a newly installed Windows, installing extra components or connecting to some LLM providers such as OpenAI failed with a connection error. The cause was missing root certificates in Windows, not your network. The app now includes its own set.
- Installing the PyTorch runtime always failed on PCs without the Microsoft Visual C++ runtime, so RiichiLM and the GPU version of Miai could not be used.
- Version 0.1.0 could not start if Windows had reserved its default port, which is common on PCs with Hyper-V or WSL. The app now switches to another port.
- After a port change, all display settings seemed to be lost. They are now kept in the data folder, and your old settings are moved there.
- If an error occurred while a factor table was being calculated, the app kept waiting forever. It now shows the reason, carries on with the other decisions and lets you click "Try again".
- Games you had already analyzed could not be opened without AI weights.
- If changing the PyTorch runtime failed or was cancelled, the working one was lost.
- After a crash, temporary files containing game log data stayed on your PC. They are now removed the next time the app starts.

**Fixed: wrong or misleading results**
- **Results from Miai for east-only games were inaccurate.** Miai can tell east-only games from east-south games, but version 0.1.0 always told it the game was east-south. This is fixed. If you analyzed east-only games with Miai before, import those logs again to get correct results.
- The other AIs treat every game as east-south, so they become less accurate towards the end of an east-only game. The app cannot change that, but it now shows a note for such games.
- The LLM could still write "Reason holds" when one of the tests contradicted your reason. Now the most it can say is "Partly holds".
- Some factors have little effect on average but a large effect when removed alone, so the chart and the test seemed to contradict each other. A note below the chart now explains this.
- "Push/fold spot" was also shown for decisions where both options were about equally safe. It now appears only when the danger clearly differs, so you will see fewer of them. Factor tables are not affected.
- When the LLM repeated tiles or numbers you had written, they were mistaken for made-up numbers and the answer was rejected.
- With a different main AI, the instructions for the LLM and some on-screen text still said Mortal.
- Test names and the "Test connection" result did not follow a change of language.

**New**
- Yaku, han, fu and points at the end of each round. They are worked out from the hand and shown only if they match the change in points.
- When you open a log, the app lists the three decisions that differ most from the AI. You can turn this off in the settings.
- "Check for updates" under Settings → About. It contacts GitHub once when you click it. The app never checks or downloads by itself.
- In a small window, your hand is visible without scrolling.
- Mahjong Soul script 0.4.0 also records the game type and ura dora, and gives the reason when a log cannot be downloaded. If you already have the script, your script manager updates it automatically.

**Not verified yet**
- The game type and ura dora recorded by the new script were tested only with simulated data, not on the real page. If they cannot be read, they are left out and the log is still saved.
- The changes to the LLM feature were tested only with a simulated service, not with a real LLM.
- The app has not been tested on Windows 10, and the script has not been tried on the international or Japanese servers.

Other known limits are listed in the [README](https://github.com/liberscape/whydiscard/blob/main/README.en.md).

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

### 0.1.1 の変更点

主に不具合の修正です。**0.1.0 からの更新**：ソフトを閉じて、新しいインストーラーをそのまま実行してください。設定、解析した牌譜、重みは残ります。0.1.0 には更新を確認する機能がないため、ソフト上での通知はありません。

**セキュリティ**
- 0.1.0 は LLM のキーを暗号化せずに `llm.json` に保存していました。今後は Windows アカウントで暗号化して保存します。以前のキーは、更新後に初めて開いたときに自動で変換します。このファイルを人に送ったり、別の場所にバックアップしたりしたことがある場合は、提供元で新しいキーに替えることをおすすめします。

**修正：開かない、止まる、消える**
- インストールしたばかりの Windows では、追加コンポーネントのインストールや OpenAI など一部の LLM 提供元への接続が「接続できない」エラーになりました。原因はネットワークではなく、Windows にルート証明書が不足していたことです。ソフトに証明書を同梱しました。
- Microsoft Visual C++ ランタイムのない PC では、PyTorch 実行環境のインストールが必ず失敗し、RiichiLM と Miai の GPU 版が使えませんでした。
- 既定のポートが Windows に予約されていると、0.1.0 は開けませんでした（Hyper-V や WSL を使っている PC でよく起こります）。自動で別のポートに切り替えるようにしました。
- ポートが変わると、画面の設定がすべて消えたように見えました。設定をデータフォルダーに保存するようにし、以前の設定も自動で移します。
- 要素表の計算中にエラーが起きると、画面が待機したままになりました。理由を表示してほかの局面の計算を続け、「もう一度計算する」も選べるようにしました。
- 重みがないと、以前に解析した牌譜を開けませんでした。
- PyTorch 実行環境の変更に失敗したり途中で中止したりすると、元の環境が失われました。
- 異常終了すると、牌譜の内容を含む一時ファイルが残りました。次に起動したときに削除します。

**修正：結果の誤り、誤解しやすい表示**
- **Miai による東風戦の解析結果が不正確でした。** Miai は東風戦と半荘戦を区別できますが、0.1.0 は常に半荘戦として渡していました。これを修正しました。以前に Miai で解析した東風戦は、牌譜をもう一度読み込むと正しい結果になります。
- ほかの AI は東風戦も半荘戦として扱うため、終局に近いほど不正確になります。これはソフト側では変えられないため、東風戦では注意書きを表示します。
- 検証の一つがあなたの理由と合わなくても、LLM が「理由は成立」と書くことがありました。今後は最大でも「一部成立」までです。
- 平均では影響が小さくても、その局面で単独で除くと大きく変わる要素があり、図と検証が矛盾して見えました。図の下に説明を表示します。
- 「押し引きの難所」が、どちらも同じくらい安全な局面にも付いていました。危険度がはっきり違う局面だけに付けるため、数は以前より減ります。要素表には影響しません。
- あなたが書いた牌や数字を LLM が繰り返すと、作った数字と誤って判定され、書き直しになっていました。
- メイン AI を変えても、LLM への指示文と画面の説明が Mortal のままでした。
- 言語を切り替えても、検証の名前と「接続テスト」の結果が切り替わりませんでした。

**追加**
- 各局の終わりに、役、翻、符、点数を表示します。手牌から計算し、点数の動きと一致した場合だけ表示します。
- 牌譜を開くと、AI との差が最も大きい三つの局面を最初に示します（設定でオフにできます）。
- 設定の「このソフトについて」に「更新を確認」を追加しました。押したときだけ GitHub に一度接続します。自動での確認やダウンロードはしません。
- 小さいウィンドウでも、スクロールせずに手牌が見えます。
- 雀魂スクリプト 0.4.0：対局の種類と裏ドラも記録し、牌譜をダウンロードできないときは理由を表示します。導入済みの場合は、スクリプト管理ツールが自動で更新します。

**まだ確認していないこと**
- 新しいスクリプトが記録する対局の種類と裏ドラは、模擬データでのみ確認しました。実際のページでは確認していません。読み取れない場合は書き込まず、牌譜の保存には影響しません。
- LLM への質問機能は、今回の変更後は模擬サービスでのみ確認しました。実際の LLM では確認していません。
- Windows 10 では確認していません。国際版と日本版の雀魂でも試していません。

そのほかのわかっている制限は [README](https://github.com/liberscape/whydiscard/blob/main/README.ja.md) に書いてあります。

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
