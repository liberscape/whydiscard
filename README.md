<img src="app/web/icon.svg" width="96" height="96" alt="">

# 为何切

[中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

**别的 AI 告诉你何切，它告诉你为何切。**

为何切是日麻的赛后复盘软件，免费、开源，在 Windows 上运行，四人、三人麻将都能用。它不只告诉你 AI 想打哪张，还会改动牌谱里的条件，让 AI 重新评估，量出立直、点数、亲家、宝牌这些要素在这一手里各有多重。你也可以写下当时的理由，让它检验这个理由站不站得住。

**[下载安装包](https://github.com/liberscape/whydiscard/releases/latest)** · [看一个例子](#看一个例子) · [能做什么](#能做什么) · [怎么算出来的](#怎么算出来的) · [可靠到什么程度](#可靠到什么程度) · [已知的限制](#已知的限制) · [安装和使用](#安装和使用) · [隐私](#隐私和联网)

![复盘页面：左边是牌桌和手牌，右边是时间轴和要素表](docs/images/replay-zh.png)

本页所有截图都来自软件自带的示例牌谱。那是 AI 自我对局，不是真人的对局。

## 看一个例子

上图是南 3 局第 13 巡。你是亲家，只有 6600 点，排在末位；对面和下家都已经立直。你打了东，AI 稍微更想打 3索。

一般的讲解会说“要权衡牌效和防守”。为何切会把这个权衡拆成数字：

| 要素 | 影响 | 意思 |
|---|---|---|
| 含立直的局面 | **−3.26** | 面对两家立直、先不管下面几项时，AI 偏向防守 |
| 点数状况 | **+3.58** | 末位、只有 6600 点，把 AI 推向进攻 |
| 接近终局 | +0.13 | 不到 0.5，影响不明显 |
| **合计** | **+0.45** | 两边很接近 |

正数支持打 3索（进攻），负数支持打东（防守）。从结果里能看出三件事：

- 面对两家立直，这一手本身偏向防守，是点数把它拉回到两边差不多。合计不到 0.5，打东算不上失误。
- 如果四家点数相同，AI 会明确改打东：合计从 +0.45 变成 −3.84。
- 如果没有那两家立直，AI 会更坚定地打 3索：合计变成 +4.60。

这些数字不是文字模型编出来的，是改了牌谱以后重新算出来的。

## 能做什么

### 逐步回放整场对局

- 从东 1 局配牌一步一步看到终局。手牌、牌河、副露、宝牌、点数都在牌桌上，可以自动播放，也可以按巡、按局跳。
- 你打的牌用黑框标出，AI 的首选用彩色框标出。每张牌上方的柱子越高，AI 越想打它。
- 时间轴列出你的每一次选择，用颜色区分和 AI 一致、不一致、明显失误，底色标出攻防难局，每局后面写着结果。点一下就跳过去。
- 打开牌谱时，先列出和 AI 差得最多的三手，不用自己一手一手找。
- 每局结束时列出和牌的役、番、符和点数。
- 分析过的牌谱列在主页，随时可以回看，不用重新分析。

### 拆开任意两个选择

默认比较进攻和防守两边，你也可以自己换。凡是轮到你选择的时候，任意两张切牌，或者吃、碰、立直和不鸣之间，都能拆开来比。选了 AI 几乎不考虑的牌时，软件会提醒你数值没那么可靠。

### 检验你当时的理由

写一句当时为什么这么打，或者问“如果……会怎样”。LLM（大语言模型）负责把这句话变成可以检验的改动，程序去改牌谱重新计算，LLM 再根据结果讲解。

![检验理由：理由部分成立，下面列出两项检验前后的数值](docs/images/ask-zh.png)

这张图里，两项检验的数值是软件实际算出来的。LLM 的文字来自测试用的模拟服务，是事先写好的，不代表真实 LLM 的水平。

为了防止 LLM 编造：
- LLM 必须先写下预测，然后才能看到重新计算的结果。
- 讲解里的每个数字都要和算出来的结果对上（复述你写的话除外），小于 0.5 的影响不许说成原因。不合格就退回重写；几次都不合格，就改用程序直接按数值写的说明。
- 结论能写“成立”“部分成立”还是“不成立”，由重算结果决定，LLM 不能随意选。只要有一项检验对不上你的理由，就不能写“成立”。

这个功能要填你自己的 LLM 接口（兼容 OpenAI 格式的服务，也可以是自己电脑上的）。不填也能用其他全部功能。

### 三人麻将

![三人麻将的复盘页面：三家的牌桌、拔出来的北，和带“拔的北”两项的要素表](docs/images/sanma-zh.png)

四人麻将能做的，三人麻将都能做：逐步回放、失误列表、要素表、自选两个选择、检验理由、几个 AI 并排。打开牌谱时自动认出人数。

- 拔北也是一次选择，AI 会评估该不该拔。
- 多两个要素：“自己拔的北”和“立直家拔的北”。
- 三人麻将要用专门的 AI，推荐 Hakugin（白銀），也可以用 Miai 的三人模型。四人和三人各选各的 AI，互不影响。

### 同时比较几个 AI

![三个 AI 并排：手牌上的柱子和要素表都用三种颜色区分](docs/images/compare-zh.png)

可以换成别的开源日麻 AI，或者同时选两三个并排看。AI 之间意见不一的手会单独标出来。这很有用：连 AI 都意见不一的牌，没必要当成标准答案去背。

### 每一步都可以查看

<img src="docs/images/trace-zh.png" width="620" alt="分析过程：列出程序和 LLM 做过的每一步">

点“查看过程”，能看到程序从导入牌谱到现在做过的每一步，包括发给 LLM 的原文、它的思考（服务商提供时）、它返回的原文，以及被程序拦下的说法。整份记录可以导出。

### 其他

- 中文、英语、日语随时切换。
- AI 的颜色、按钮大小、各部分的布局、快捷键、失误的判定标准都能改，多数显示内容都有开关。
- “高级”设置里可以打开手动改条件：自己改点数、手牌、牌河或宝牌指示牌，看 AI 怎么变。

<img src="docs/images/settings-zh.png" width="720" alt="设置页面">

## 怎么算出来的

```mermaid
flowchart TD
  A[导入牌谱] --> B[AI 评估你的每一次选择]
  B --> C[找出攻防难局]
  C --> D[逐个去掉要素<br>试遍全部组合]
  D --> E[AI 重新评估]
  E --> F[算出每个要素的影响]
  G[你写的理由] --> H[LLM 提出检验<br>先写下预测]
  H --> E
  F --> I[LLM 讲解<br>程序核对数字]
```

1. **评估。** AI 给每个能做的选择打分。两个选择的分数之差就是“合计”。
2. **找难局。** 有人立直、而你没有立直时，你和 AI 选得不一样，或者进攻的牌和安全的牌不是同一张，程序就会自动拆解这一手。其中两边危险度明显不同的，标成攻防难局。
3. **去掉要素。** 比如把四家点数拉平、换掉宝牌、去掉某家的立直。改过的牌谱要先通过规则检查，不合法的不用。
4. **试遍组合。** 有 4 个要素就有 16 种组合，每一种都让 AI 重新评估。一个要素的影响，是它在各种组合里作用的平均（Shapley 值）。
5. **把别家的立直当作前提。** 有人立直才谈得上攻防，所以把立直和点数、宝牌放在一起比，它几乎总排第一，等于没说。默认只用立直还在的组合来比较其余要素，各项加上“含立直的局面”正好等于合计；没有立直时合计会是多少，另写在图下面。想放在一起比，可以在设置里改。
6. **看拦住它的是不是危险。** 把危险的那张牌改成立直家的现物，再算一次。合计大变，说明关键是这张牌危险；变化不大，就是别的原因。立直家牌河里没有合适的牌能换时，这一步做不了，软件不会写这一句。
7. **减少误差。** 把万、饼、索对调，牌的含义不变，AI 的分数却会略有波动。所以每种局面用 6 种换法各算一遍再取平均。剩下的波动大约 0.2，因此小于 0.5 的一律写“影响不明显”。波动更大的局面，门槛跟着提高到波动的 2 倍，可以在设置里关掉。有的要素平均下来不明显，在这一手里单独去掉它，合计却变化很大，图下面会另外说明。

能拆开的要素有：每一家的立直、点数状况、接近终局、自己是亲家、立直家是亲家、手里的宝牌；三人麻将另有自己拔的北、立直家拔的北。

第 7 步说的是四人麻将。三人麻将没有 2～8 万，换法只有 3～4 种。用 Hakugin 时波动只有 0.03 左右，门槛仍用 0.5。

更详细的做法见 [技术说明](docs/技术说明.md)（只有中文）。

## 可靠到什么程度

动手做软件之前，先做了实验。完整结论见 [实验结论](docs/实验结论.md)（只有中文），包括失败的部分。

**成立的：**
- 去掉立直后，AI 的首选有 43.4% 改变；只对调花色时是 4.1%。说明改动的效果远大于误差（3000 个有人立直的局面）。
- 只用单项结果相加，去预测没有单独算过的要素组合里 AI 是进攻还是防守，对 92.7%。用各要素的平均值去猜是 76%（2904 种组合）。
- 常见的经验放到具体的一手里经常不灵。例如“南 3 局以后的第 3 位应该多进攻”：平均来看没错，但在 284 个难局里，明显支持进攻的只有 38%，没有影响的占 49%，反而支持防守的占 13%。
- 三人麻将另外试过（Hakugin 自我对局的 411 个难局，没有真人牌谱）：同样的预测对 95.7%，用平均值去猜是 88.2%（5369 种组合）。和四人麻将的取样不同，两边的数字不能直接比。

**不成立的：**
- 用这种方法诊断简单失误的原因。试过 2823 个已知原因的失误，把“改了条件、首选就变”当作原因时，说对的只有 42%，还会把 38% 的手滑说成有原因。所以软件不这样下结论，只在攻防难局里报告各要素的大小。

**没有证明的：**
- 没有证明用它能让人进步。
- 实验只验证了它能准确描述 AI 的偏好，没有验证 AI 的判断本身对不对。

## 已知的限制

- **数值是所用 AI 的偏好，不是得点，也不是标准答案。** 换一个 AI，轻重可能不同。
- 巡目、手切摸切的信息、染手气息、副露的威胁，还没有办法单独拆开，都算在“局面本身”里。
- 实验用的难局大多来自 AI 自我对局。四人麻将只测了 Mortal 298k，三人麻将主要测了 Hakugin。
- **分析东风战时，越接近终局越不准。** 除了 Miai，四人麻将的 AI 和 Hakugin 都把对局当成半庄，以为后面还有南场，会低估点数和终局的影响。用四人的半庄牌谱试过：让 Mortal 298k 把南 4 局当成东 4 局，首选改变 16.8%（143 个局面）。遇到东风战，软件会提醒。
- 只支持雀魂的四人、三人麻将，按段位战的规则处理，牌谱要用配套的脚本保存。不支持天凤或其他平台。
- **三人麻将是 0.3.0 新加的，实际使用还很少。** 用网上公开的 4 场雀魂三人牌谱（友人场，对手是电脑，共 14 局）核对过：读出来的内容完整，和牌的番数、符数和雀魂的记录全部一致。但这些牌谱里没有流局，也还没有在雀魂网页里实际保存过三人牌谱。遇到打不开或算得不对的牌谱，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们。
- 役种和番符是按手牌算出来的，和点数变化对得上才显示。里宝牌的准确张数要用 0.4.0 以后的脚本保存的牌谱；以前的牌谱只能从点数反推，满贯以上可能只有一个范围。
- LLM 的数字会被核对，但措辞仍可能让人误解。请以要素表和检验结果为准。
- 下面这些还没有实际测过：Windows 10 的电脑、不支持 AVX2 的旧 CPU、125% 和 150% 的屏幕缩放。安装版只用模拟的 LLM 服务测过，真实服务只在源码版里试过。雀魂脚本只在国服试过，国际服和日服没有试过。
- 英文和日文还没有经过母语者校对。

## 安装和使用

需要 Windows 10（1809 以上）或 Windows 11 的 64 位版，CPU 要支持 AVX2（2013 年以后的大多数 Intel 和 AMD），约 600 MB 硬盘空间。不用另装 Python 或别的东西，也不需要管理员权限。

### 1. 安装

在 [Releases 页](https://github.com/liberscape/whydiscard/releases/latest) 下载 `WhyDiscard-<版本>-setup.exe`，双击安装。安装界面有中、英、日三种语言。

**Windows 会弹出蓝色的“Windows 已保护你的电脑”。** 这是因为安装包没有代码签名证书（证书每年要花钱，本项目不收费）。点“更多信息”→“仍要运行”。不放心的话，可以核对发布页上的 SHA-256（PowerShell 的 `Get-FileHash`），或者[自己从源码编译](#从源码运行)。

### 2. 放入 AI 的权重

<img src="docs/images/guide-zh.png" width="720" alt="第一次打开时的引导">

权重是 AI 训练好的参数文件，由别人训练并公开，所以本软件不附带，需要你自己下载一次（四人麻将 125 MB，三人麻将 95 MB，可以只放一种）。第一次打开时界面上有下载页的链接和说明，下载后把文件拖进窗口，软件会核对它和原页面的文件是否一致。下载页在海外网站 Hugging Face（四人）和 GitHub（三人）上，中国大陆等地区可能要用网络代理才能打开。

### 3. 看示例，或导入自己的牌谱

点主页“没有牌谱？先看示例”后面的“四人麻将”或“三人麻将”，可以马上开始。要分析自己在雀魂的对局，需要一个保存牌谱的浏览器脚本：

1. 在浏览器里装扩展 [Tampermonkey](https://www.tampermonkey.net/)，在扩展的“详细信息”里开启“允许运行用户脚本”（Edge 叫“允许用户脚本”）。不开启的话脚本不会运行，也没有任何提示。
2. 按主页“怎么从雀魂保存牌谱”里的链接安装脚本。
3. 刷新雀魂网页，打开一份牌谱（四人、三人都可以），会自动下载一个 `.json` 文件，拖进为何切即可。

没有反应时的排查方法见 [脚本说明](userscript/README.md)。

> **账号风险**：脚本只读取你自己打开的牌谱，不向服务器多发请求，不记录登录信息。但雀魂官方未必认可这种方式，可能有账号风险，请自行决定是否使用。

### 4. 填 LLM 接口（可选）

在设置的“LLM 接口”里填服务商的接口地址、key 和模型名。费用由你的服务商收取，本项目不经手。每次提问通常调用 2 次，内容不合格时会多几次；单次提问的 token 有上限，可以自己调。

### 卸载

在 Windows 的“设置 → 应用”里卸载。卸载时会问要不要删除你的数据，默认保留。

## 隐私和联网

- 分析全部在你的电脑上进行。没有账号，没有统计，也不会自动检查更新；想看有没有新版本，点设置的“关于”里的“检查更新”。
- 软件只在三种情况下联网：你向 LLM 提问时，连接你填的那个服务商；你点击安装额外组件时，从 GitHub、PyTorch 和 Python 的官方源下载；你点“检查更新”时，连接本项目的 GitHub 发布页看一次版本号。
- 窗口使用 Windows 自带的 Microsoft Edge WebView2，它自身的联网行为由微软决定。脚本管理器会从本项目的 GitHub 仓库检查脚本更新，可以在 Tampermonkey 里关掉。
- 发给 LLM 的只有这一手的局面、算出来的数值和你写的话，不含玩家昵称。
- 你的数据都在 `C:\Users\<用户名>\.nazekiru`：设置、分析过的牌谱（含各位玩家的昵称）、权重和组件。牌谱记录可以逐份或全部删除，也可以在设置里关掉。
- LLM 的 key 加密后存在这个文件夹的 `llm.json` 里，只有这台电脑上你的 Windows 账号能解开，换电脑要重新填。加密防的是文件被别人拿到，防不了在你电脑上运行的恶意程序。

## 可以用的日麻 AI

四人麻将默认用 Mortal 298k，三人麻将推荐 Hakugin。其他 AI 的权重请到原页面下载，放进设置里“打开模型文件夹”所指的位置，并遵守各自的许可：

| AI | 下载页 | 许可 |
|---|---|---|
| Mortal 298k | https://huggingface.co/VoidShine/mortal-298k | AGPL-3.0 |
| Mortal v3 b40c192 | https://huggingface.co/hhim8826/mortal3-b40c192 | AGPL-3.0 |
| Mortal S42 | https://huggingface.co/haor/Mortal-S42 | Apache-2.0 |
| Mortal style（风格微调） | https://huggingface.co/jjeyxb/mia-mortal-style | AGPL-3.0 |
| Mortal 582500 | https://huggingface.co/Yuchen1457/mortal-582500 | AGPL-3.0 |
| Miai（Miai Mahjong by nanomena，https://riichi.miai.moe/ ） | https://github.com/nanomena/mikiri/releases | 模型：Miai Model License 1.0；引擎 Mikiri：MIT |
| Janri v1（GrandDuke1106） | https://github.com/GrandDuke1106/Janri/releases | MIT |
| RiichiLM（Draft12138） | https://huggingface.co/Draft12138/RiichiLM-Base | 代码 Apache-2.0；权重 CC-BY-NC-4.0（非商用） |
| Akochan（critter） | https://github.com/critter-mj/akochan | akochan 利用規約（非营利） |

三人麻将用的：

| AI | 下载页 | 许可 |
|---|---|---|
| Hakugin（白銀，Nagarashima），下载 `hakugin-v8-boost1b-best.pth` | https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases | 引擎 AGPL-3.0-or-later（已随软件附带）；权重 CC-BY-NC-SA-4.0（非商用） |
| Miai 的三人模型，如 `riichi-3p-2612.safetensors` | https://github.com/nanomena/mikiri/releases | 同上面的 Miai |

其他 Mortal 权重（v1～v4）一般也认得。Miai 要同时放它的 Mikiri 引擎（Windows 是 win-x64.zip）和模型，四人、三人的模型是分开的两个文件。同时用几个 AI 会更慢、更占内存，软件里会提示大约慢多少。要素表在后台算，算的时候可以先看别的。

有的 AI 要额外的运行环境。安装包里不带，第一次选用时软件会提示，点一下就装到自己的数据文件夹里，不动电脑上别的程序，随时能删：
- RiichiLM 需要 PyTorch 运行环境：CPU 版下载约 0.2 GB；有 NVIDIA 显卡时推荐显卡版（下载约 2 GB，快 3～4 倍）。
- Miai 本身只用 CPU。装了显卡版 PyTorch 运行环境后会自动改在显卡上算，结果相同，要素表快 3～4 倍。
- Akochan 只用 CPU，比 Mortal 慢得多。它的原页面只有源码，目前要用 `packaging/build_akochan.sh` 自己编译。用 Akochan 算出的结果要公开的话，只能非商用，并注明来自 Akochan。

## 从源码运行

需要 Windows、Python 3.13、Node 18 以上、Rust 和 Visual Studio C++ 生成工具。依次运行下面的命令；倒数第二条打开软件（加 `--browser` 用浏览器打开界面），最后一条生成安装包。

```
git clone https://github.com/liberscape/whydiscard.git
cd whydiscard
git clone https://github.com/Equim-chan/Mortal.git vendor/Mortal
git -C vendor/Mortal checkout 0cff2b52982be5b1163aa9a62fb01f03ce91e0d2
git clone https://github.com/GrandDuke1106/Janri.git vendor/Janri
git -C vendor/Janri checkout 30bb9d7782bf63a47a954131b2ae59ab70883a4c
git clone https://github.com/nanomena/mikiri.git vendor/mikiri
git -C vendor/mikiri checkout b60a57b7db9b3b7c559ee2616c01f5b613d0826f
git clone https://github.com/Nagarashima/sanma-mahjong-ai-hakugin.git vendor/hakugin
git -C vendor/hakugin checkout 7fe7ee2
cargo build -p libriichi --lib --release --manifest-path vendor/Mortal/Cargo.toml
cargo build --release --manifest-path prototype/janri/Cargo.toml
cargo build --lib --release --manifest-path vendor/hakugin/libriichi/Cargo.toml
copy vendor\Mortal\target\release\riichi.dll vendor\libriichi.pyd
mkdir vendor\sanma
copy vendor\hakugin\libriichi\target\release\libriichi.dll vendor\sanma\libriichi.pyd
copy prototype\janri\target\release\nazekiru_janri.dll vendor\nazekiru_janri.dll
pip install -r prototype/requirements.txt
npm install --ignore-scripts --prefix prototype
python -m app
python packaging/build.py
```

| 文件夹 | 内容 |
|---|---|
| `app/` | 软件本身：本机服务、界面、LLM 部分、测试 |
| `prototype/` | 核心算法：读牌谱、改牌谱、调用 AI、算要素 |
| `userscript/` | 保存雀魂牌谱的浏览器脚本 |
| `packaging/` | 打包和安装程序 |
| `experiments/` | 可行性实验的脚本和原始输出 |
| `docs/` | 技术说明和实验结论（中文） |

想反馈问题或参与改进，请看 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 开发中使用了 AI

本项目的代码、测试、文档、图标和翻译，大部分是在人的指导下由 AI 编写的。核心计算有测试把关：AI 推理和 Mortal 官方代码对照过 2712 个局面，最大误差 0.0000134，Hakugin 对照过 335 个局面，最大误差 0.0000023；改牌谱和还原牌谱用 AI 自我对局反复核对过。但这不保证没有错误。发现问题，或者英文、日文读起来不对，请到 [Issues](https://github.com/liberscape/whydiscard/issues) 告诉我们。

## 许可

本项目以 AGPL-3.0-or-later 开源，见 [LICENSE](LICENSE)，永不收费。用到的第三方组件和它们的许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。牌面是本项目自己画的，没有使用雀魂的素材。

只用于赛后复盘，不提供对局中的实时提示。本项目和雀魂官方、Mortal 及其他 AI 的作者都没有关系。
