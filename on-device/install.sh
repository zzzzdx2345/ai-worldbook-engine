#!/data/data/com.termux/files/usr/bin/bash
# ==========================================
#  AI 酒馆 · 手机一键安装脚本
#  用法：在 Termux 里运行 bash install.sh
# ==========================================
set -e

clear
echo "╔══════════════════════════════════════╗"
echo "║   AI 酒馆 · 手机离线模式一键安装      ║"
echo "╚══════════════════════════════════════╝"
echo ""

# 检查是否是 Termux
if [ ! -d "/data/data/com.termux" ]; then
  echo "❌ 请在 Termux 中运行此脚本"
  echo "   下载地址：https://f-droid.org/packages/com.termux/"
  exit 1
fi

# 步骤1：更新包
echo "[1/5] 更新软件包..."
pkg update -y -o Dpkg::Options::="--force-confnew" 2>/dev/null || true

# 步骤2：安装依赖
echo "[2/5] 安装依赖（cmake, clang, python, git, curl）..."
pkg install -y cmake make clang python git curl 2>/dev/null || true

# 步骤3：下载并编译 llama.cpp
echo "[3/5] 下载 llama.cpp..."
cd "$HOME"
if [ ! -d "llama.cpp" ]; then
  git clone --depth 1 https://github.com/ggerganov/llama.cpp.git
else
  echo "   llama.cpp 已存在，跳过下载"
fi

echo "[4/5] 编译 llama.cpp（约 10-20 分钟，请耐心等待）..."
cd "$HOME/llama.cpp"
cmake -B build -DCMAKE_BUILD_TYPE=Release 2>/dev/null
cmake --build build --config Release -j "$(nproc)" 2>/dev/null

if [ ! -f "$HOME/llama.cpp/build/bin/llama-server" ]; then
  echo "❌ 编译失败，请检查网络后重试"
  exit 1
fi
echo "   ✅ 编译成功"

# 步骤4：创建项目目录
echo "[5/5] 创建项目目录..."
mkdir -p "$HOME/AI-Tavern-Mobile"
mkdir -p "$HOME/models"

# 复制项目文件（如果脚本在项目目录里运行）
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/../mobile_server.py" ]; then
  cp -r "$SCRIPT_DIR/../." "$HOME/AI-Tavern-Mobile/" 2>/dev/null || true
  echo "   ✅ 项目文件已复制"
fi

# 完成
clear
echo "╔══════════════════════════════════════╗"
echo "║          ✅ 安装完成！                 ║"
echo "╚══════════════════════════════════════╝"
echo ""
echo "📁 目录结构："
echo "   项目：$HOME/AI-Tavern-Mobile"
echo "   模型：$HOME/models"
echo "   llama.cpp：$HOME/llama.cpp"
echo ""
echo "📦 下一步：把模型文件放到手机里"
echo ""
echo "   方法1（数据线）：把电脑上的 .gguf 模型文件"
echo "          拷到手机 Download 目录，然后运行："
echo "          cp /sdcard/Download/*.gguf ~/models/"
echo ""
echo "   方法2（直接下载）："
echo "          cd ~/AI-Tavern-Mobile/on-device"
echo "          ./download_model.sh 9b"
echo ""
echo "🚀 放好模型后，启动："
echo "   cd ~/AI-Tavern-Mobile/on-device"
echo "   ./start.sh"
echo ""
echo "然后手机浏览器打开 http://127.0.0.1:8090"
echo "选择「本机模式」即可使用！"
echo ""
