# Third-party notices / 第三方声明 / サードパーティー告知

WhyDiscard（为何切 / なぜ切る）is free software under **AGPL-3.0-or-later** (see `LICENSE`). It is never sold.
本软件以 AGPL-3.0-or-later 开源，永不收费。本ソフトは AGPL-3.0-or-later のオープンソースで、今後も無料です。

The installer also contains the third-party components below. Their full license texts are in the `licenses` folder of the installed program.
安装包里还有下列第三方组件，许可证原文在安装文件夹的 `licenses` 里。インストーラーには以下の第三者ソフトも含まれます。ライセンス全文はインストール先の `licenses` フォルダにあります。

## Included in the installer / 安装包里附带 / インストーラーに同梱

| Component | Version | License | Source |
|---|---|---|---|
| Mortal / libriichi (Equim-chan) — `vendor/libriichi.pyd`, unmodified | commit `0cff2b52982be5b1163aa9a62fb01f03ce91e0d2` | AGPL-3.0-or-later | https://github.com/Equim-chan/Mortal |
| Janri (GrandDuke1106) — inside `vendor/nazekiru_janri.dll` | commit `30bb9d7782bf63a47a954131b2ae59ab70883a4c` | MIT | https://github.com/GrandDuke1106/Janri |
| Mikiri (nanomena) — format and projection logic followed by `prototype/miai_gpu` and `prototype/py/miai.py`; the engine itself is not included | — | MIT | https://github.com/nanomena/mikiri |
| @kobalab/majiang-core (Satoshi Kobayashi) | see its `package.json` | MIT | https://github.com/kobalab/majiang-core |
| Node.js — `node/node.exe`, unmodified | 26.7.0 | MIT and others | https://nodejs.org/ |
| Python (embeddable package) | 3.13.17 | PSF License | https://www.python.org/ |
| JAX, jaxlib | 0.12.1 | Apache-2.0 and others | https://github.com/jax-ml/jax |
| NumPy (with OpenBLAS) | 2.5.5 | BSD-3-Clause and others | https://numpy.org/ |
| ml_dtypes | 0.7.0 | Apache-2.0, Eigen: MPL-2.0 | https://github.com/jax-ml/ml_dtypes |
| opt_einsum | 3.4.0 | MIT | https://github.com/dgasmith/opt_einsum |
| pywebview | 6.2.1 | BSD-3-Clause | https://pywebview.flowrl.com/ |
| Microsoft WebView2 SDK (part of pywebview) | 1.0.3856.49 | BSD-style (Microsoft) | https://www.nuget.org/packages/Microsoft.Web.WebView2/ |
| pythonnet, clr_loader | 3.2.1, 0.3.1 | MIT | https://github.com/pythonnet/pythonnet |
| cffi, pycparser | 2.1.1, 3.12 | MIT-0, BSD-3-Clause | https://cffi.readthedocs.io/ |
| bottle | 0.13.5 | MIT | https://bottlepy.org/ |
| proxy_tools | 0.1.0 | BSD | https://github.com/jtushman/proxy_tools |
| certifi (Mozilla's root certificates), unmodified | 2026.11.20 | MPL-2.0 | https://github.com/certifi/python-certifi |
| typing_extensions | 4.16.0 | PSF-2.0 | https://github.com/python/typing_extensions |
| Microsoft Visual C++ runtime | 14.x | Microsoft Visual Studio license terms (redistributable files) | https://learn.microsoft.com/visualstudio/releases/2022/redistribution |
| Rust crates compiled into the two libraries | listed in `licenses/rust-crates.txt` | MIT, Apache-2.0, BSD-2-Clause, BSL-1.0, Zlib, 0BSD, Unlicense | https://crates.io/ |

The installer is made with Inno Setup (https://jrsoftware.org/isinfo.php).

## Not included: you download these yourself / 不附带，由使用者自己下载 / 同梱せず、利用者が自分でダウンロード

AI weights are **not** distributed with this software. Get them from their own pages and follow their licenses.
权重不随本软件分发，请到原页面下载并遵守各自的许可。重みは同梱していません。配布元からダウンロードし、それぞれのライセンスに従ってください。

| AI | License | Page |
|---|---|---|
| Mortal 298k (VoidShine) | AGPL-3.0 | https://huggingface.co/VoidShine/mortal-298k |
| Mortal v3 b40c192 (hhim8826) | AGPL-3.0 | https://huggingface.co/hhim8826/mortal3-b40c192 |
| Mortal S42 (haor) | Apache-2.0 | https://huggingface.co/haor/Mortal-S42 |
| Mortal style (jjeyxb) | AGPL-3.0 | https://huggingface.co/jjeyxb/mia-mortal-style |
| Mortal 582500 (Yuchen1457) | AGPL-3.0 | https://huggingface.co/Yuchen1457/mortal-582500 |
| Miai Mahjong by nanomena (https://riichi.miai.moe/) | Miai Model License 1.0; Mikiri engine: MIT | https://github.com/nanomena/mikiri/releases |
| Janri v1 (GrandDuke1106) | MIT | https://github.com/GrandDuke1106/Janri/releases |
| RiichiLM (Draft12138) | code Apache-2.0, weights CC-BY-NC-4.0 (non-commercial) | https://huggingface.co/Draft12138/RiichiLM-Base |
| Akochan (critter) | akochan 利用規約 (non-profit) | https://github.com/critter-mj/akochan |

If you choose RiichiLM or the GPU option, the app downloads these from their official sources to your computer: uv (MIT / Apache-2.0), Python (PSF), PyTorch (BSD-3-Clause; the GPU build contains NVIDIA CUDA libraries under NVIDIA's license), transformers (Apache-2.0), NumPy (BSD-3-Clause), RiichiLM source (Apache-2.0).

## Trademarks

Mahjong Soul (雀魂) is a trademark of its owner. This project is not affiliated with or endorsed by it and contains none of its artwork.
