#!/usr/bin/env bash
# 在 Windows 上用 MSYS2（MinGW64）编译 Akochan 的 AI（ai.dll）和为何切的宿主程序，不改 Akochan 的任何源码。
#   用法（在 MSYS2 的 bash 里，或 Git Bash 调 C:/msys64/usr/bin/bash.exe -lc）：
#     packaging/build_akochan.sh <akochan 源码目录> <输出目录>
#   需要：pacman -S --needed mingw-w64-x86_64-gcc mingw-w64-x86_64-libgomp mingw-w64-x86_64-boost make
# Akochan 的利用规约允许非营利者在不改 AI 部分（ai_src/）的前提下注明出处再分发；这里源码原样，只换编译参数：
#   - 新版 Boost 的 system 库只有头文件，不再链接 boost_system
#   - GCC 13 起 <cstdint> 不再被间接包含，旧代码（share/json11.cpp）会报 uint8_t 未定义：用 -include 补上
#   - 不编 system.exe：它的对局服务器客户端用到新版 Boost 删掉的接口，复盘也用不到；换成 prototype/akochan_host
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
SRC=$(cd "$1" && pwd)
OUT=$2
# 源码的提交号：为何切按它认出是哪一版 Akochan。MSYS2 的登录 shell 里通常没有 git，所以直接读 .git
COMMIT=$(git -C "$SRC" rev-parse HEAD 2>/dev/null || true)
if [ -z "$COMMIT" ] && [ -f "$SRC/.git/HEAD" ]; then
  H=$(cat "$SRC/.git/HEAD")
  case "$H" in
    "ref: "*) R=${H#ref: }; COMMIT=$(cat "$SRC/.git/$R" 2>/dev/null || grep " $R\$" "$SRC/.git/packed-refs" | cut -d' ' -f1) ;;
    *) COMMIT=$H ;;
  esac
fi
[ -n "$COMMIT" ] || { echo "找不到 Akochan 源码的提交号（$SRC 不是 git 仓库？）" >&2; exit 1; }
export PATH=/mingw64/bin:/usr/bin:$PATH
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cp -r "$SRC"/. "$WORK"/
rm -rf "$WORK/.git"
cd "$WORK"
mkdir -p obj share/obj ai_src/obj ai_src/learn/obj
FLAGS="-g -MMD -MP -std=c++11 -O3 -fopenmp -DWINSTD -include cstdint"
# NPROCS：Akochan 每次计算用的线程数（编译时定死），8 在多数电脑上合适
make -C ai_src -j8 CFLAGS="$FLAGS -DNPROCS=8" LIBS="-lws2_32" ai.dll
g++ -std=c++11 -O2 -fopenmp -DWINSTD -include cstdint -I. "$HERE/prototype/akochan_host/host.cpp" share/*.cpp -L. -lai -lws2_32 -o akochan_host.exe
mkdir -p "$OUT"
cp ai.dll akochan_host.exe setup_mjai.json LICENSE readme.md readme_jpn.md "$OUT"/
cp -r params "$OUT"/
# MinGW 运行库（GCC 运行库例外条款允许随程序分发）
for f in $(ldd akochan_host.exe ai.dll | awk '/mingw64/ {print $3}' | sort -u); do cp "$f" "$OUT"/; done
echo "$COMMIT" > "$OUT/SOURCE_COMMIT"
echo "done: $OUT"
