# 参与改进 / Contributing / 開発に参加する

[中文](#中文) · [English](#english) · [日本語](#日本語)

## 中文

**反馈**：到 [Issues](https://github.com/liberscape/whydiscard/issues) 写，中文、英语、日语都可以。不要贴 LLM 的 key；牌谱文件里有各家的昵称，贴之前请想一下。

**改代码**：先按 README 的[“从源码运行”](README.md#从源码运行)装好环境。代码结构、数据格式和已知的坑在 [`docs/技术说明.md`](docs/技术说明.md)。

测试（在项目根目录运行）：

| 命令 | 测什么 | 需要权重和引擎 |
|---|---|---|
| `node userscript/test.js` | 雀魂脚本 | 不用 |
| `node prototype/tests/roundtrip_kan.js` | 杠的转换 | 不用 |
| `node prototype/tests/score.js` | 役种、番、符 | 不用 |
| `node prototype/tests/edits.js` | 改牌谱 | 不用 |
| `node prototype/tests/flow.js` | 拆开副露和巡目，约 20 秒 | 不用 |
| `node prototype/tests/sanma.js` | 三人麻将的牌谱 | 不用 |
| `python -m unittest app.tests.test_app app.tests.test_explain app.tests.test_i18n app.tests.test_local app.tests.test_sanma app.tests.test_tenhou` | 软件本身，约 10 分钟；LLM 用模拟服务，不花钱 | 要 |
| `cd prototype` 后 `python tests/golden.py`、`python tests/golden_sanma.py` | 四人、三人麻将的数值有没有变 | 要 |

每次推送到 `main` 或开 PR，GitHub 会自动跑不需要权重的那部分。它通过了不代表全部没问题，数值和分析流程只能在自己的电脑上测。改了 `prototype/` 的算法必须先过这两个 `golden`；有意改变数值的话，请写明原因。

几条约定：
- 会显示给使用者的文字，中文、英语、日语要同时写好（`app/web/i18n.json`，每条一行）。漏了测试会报出来。
- 会占地方、多一种记号、改变键盘鼠标反应、多存东西的改动，在设置里加开关。
- AI 给出的数值是它的**倾向**，不要写成期望值、得点或正确答案。说明原因时要有算出来的数字。
- 只做赛后复盘，不做对局中的提示；雀魂脚本只保存自己打开的牌谱，不主动发请求。
- 权重、key、别人的牌谱、雀魂的美术素材不要放进仓库。天凤禁止再分发牌谱，自己的天凤牌谱也不要放，测试用示例牌谱现合成。

贡献的代码按 [AGPL-3.0-or-later](LICENSE) 发布。

## English

**Feedback**: open an [issue](https://github.com/liberscape/whydiscard/issues) in Chinese, English or Japanese. Never paste your LLM key. Log files contain every player's name, so think before attaching one.

**Code**: set up the environment first, see ["Run from source"](README.en.md#run-from-source). The architecture, data formats and known pitfalls are in [`docs/技术说明.md`](docs/技术说明.md) (Chinese only).

Tests, run from the project root:

| Command | What it checks | Needs weights and the engine |
|---|---|---|
| `node userscript/test.js` | The Mahjong Soul script | No |
| `node prototype/tests/roundtrip_kan.js` | Kan conversion | No |
| `node prototype/tests/score.js` | Yaku, han and fu | No |
| `node prototype/tests/edits.js` | Editing a log | No |
| `node prototype/tests/flow.js` | Separating calls and turn count, about 20 seconds | No |
| `node prototype/tests/sanma.js` | Three-player logs | No |
| `python -m unittest app.tests.test_app app.tests.test_explain app.tests.test_i18n app.tests.test_local app.tests.test_sanma app.tests.test_tenhou` | The app itself, about 10 minutes. Uses a simulated LLM, costs nothing | Yes |
| `cd prototype`, then `python tests/golden.py` and `python tests/golden_sanma.py` | Whether any four-player or three-player number changed | Yes |

GitHub runs the part that needs no weights on every push to `main` and every pull request. Passing there does not cover everything: the numbers and the analysis itself can only be tested on your own computer. Changes to the algorithms in `prototype/` must pass both `golden` tests. If you change the numbers on purpose, explain why.

A few rules:
- Text shown to users must be written in Chinese, English and Japanese at the same time (`app/web/i18n.json`, one line per entry). The tests report missing ones.
- Add a setting for anything that takes up space, adds another kind of mark, changes how the mouse or keyboard reacts, or stores more data.
- The numbers are an AI's **preference**. Do not call them expected value, points or the correct answer. Every stated reason needs a computed number behind it.
- Post-game review only, no hints during play. The Mahjong Soul script only saves logs the player opens and sends no requests of its own.
- Do not add weights, keys, other people's logs or Mahjong Soul artwork to the repository. Tenhou forbids redistributing its logs, so do not add your own Tenhou logs either; the tests build theirs from the sample games.

Contributions are released under [AGPL-3.0-or-later](LICENSE).

## 日本語

**フィードバック**：[Issues](https://github.com/liberscape/whydiscard/issues) に中国語・英語・日本語のどれかで書いてください。LLM の key は貼らないでください。牌譜ファイルには全員の名前が含まれるので、添付する前に確認してください。

**コード**：まず README の[「ソースから実行」](README.ja.md#ソースから実行)に従って環境を用意してください。構成、データ形式、既知の落とし穴は [`docs/技术说明.md`](docs/技术说明.md)（中国語のみ）にあります。

テスト（プロジェクトのルートで実行）：

| コマンド | 内容 | 重みとエンジン |
|---|---|---|
| `node userscript/test.js` | 雀魂のスクリプト | 不要 |
| `node prototype/tests/roundtrip_kan.js` | 槓の変換 | 不要 |
| `node prototype/tests/score.js` | 役・翻・符 | 不要 |
| `node prototype/tests/edits.js` | 牌譜の変更 | 不要 |
| `node prototype/tests/flow.js` | 副露と巡目の分解、約 20 秒 | 不要 |
| `node prototype/tests/sanma.js` | 三人麻雀の牌譜 | 不要 |
| `python -m unittest app.tests.test_app app.tests.test_explain app.tests.test_i18n app.tests.test_local app.tests.test_sanma app.tests.test_tenhou` | ソフト本体、約10分。LLM は模擬サービスなので費用はかかりません | 必要 |
| `cd prototype` のあと `python tests/golden.py` と `python tests/golden_sanma.py` | 四人麻雀・三人麻雀の数値が変わっていないか | 必要 |

`main` への push とプルリクエストのたびに、重みが不要な部分を GitHub が自動で実行します。これに通っても全部が確かめられたわけではなく、数値と解析の流れは自分の PC でしかテストできません。`prototype/` のアルゴリズムを変えたら二つの `golden` テストを通してください。意図して数値を変える場合は理由を書いてください。

守ってほしいこと：
- 画面に出る文章は、中国語・英語・日本語を同時に用意します（`app/web/i18n.json`、1項目1行）。抜けがあればテストが知らせます。
- 場所を取る、印を増やす、マウスやキーボードの動きを変える、保存するものを増やす変更には、設定にスイッチを付けます。
- 数値はその AI の**傾向**です。期待値、得点、正解とは書かないでください。理由を述べるときは、計算した数値が必要です。
- 対局後の検討だけに使うもので、対局中の助言はしません。雀魂のスクリプトは自分で開いた牌譜を保存するだけで、自分からリクエストを送りません。
- 重み、key、他人の牌譜、雀魂の画像素材はリポジトリに入れないでください。天鳳は牌譜の再配布を禁じているため、自分の天鳳の牌譜も入れないでください。テストではサンプルの牌譜から作ります。

提供されたコードは [AGPL-3.0-or-later](LICENSE) で公開されます。
