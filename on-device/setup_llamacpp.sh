#!/data/data/com.termux/files/usr/bin/bash
# 一次性安装脚本：装编译环境 + 编译 llama.cpp（CPU 版，所有骁龙手机通用）
set -e
echo "[1/4] 更新包…"
pkg update -y
echo "[2/4] 安装依赖…"
pkg install -y git cmake make clang python curl
echo "[3/4] 下载 llama.cpp…"
cd "$HOME"
if [ ! -d llama.cpp ]; then
  git clone --depth 1 https://github.com/ggerganov/llama.cpp.git
fi
cd llama.cpp
echo "[4/4] 编译（约 10-20 分钟）…"
cmake -B build
cmake --build build --config Release -j "$(nproc)"
echo "完成！二进制在 $HOME/llama.cpp/build/bin/llama-server"
