#!/data/data/com.termux/files/usr/bin/bash
# ==========================================
#  AI 酒馆 · 手机启动器
#  自动扫描模型 → 选择模型 → 启动服务
# ==========================================
set -e

MODEL_DIR="$HOME/models"
PROJECT_DIR="$HOME/AI-Tavern-Mobile"
LLAMA_BIN="$HOME/llama.cpp/build/bin/llama-server"
LLAMA_PORT=8080
SERVER_PORT=8090

clear

# 检查 llama.cpp 是否安装
if [ ! -f "$LLAMA_BIN" ]; then
  echo "❌ llama.cpp 未安装"
  echo ""
  echo "请先运行安装脚本："
  echo "  cd $PROJECT_DIR/on-device"
  echo "  bash install.sh"
  exit 1
fi

# 检查项目目录
if [ ! -f "$PROJECT_DIR/mobile_server.py" ]; then
  echo "❌ 项目文件不存在: $PROJECT_DIR/mobile_server.py"
  exit 1
fi

# 扫描模型
echo "╔══════════════════════════════════════╗"
echo "║        AI 酒馆 · 选择模型             ║"
echo "╚══════════════════════════════════════╝"
echo ""

# 同时扫描 models 目录和 Download 目录
MODELS=()
for dir in "$MODEL_DIR" "/sdcard/Download"; do
  if [ -d "$dir" ]; then
    for f in "$dir"/*.gguf; do
      if [ -f "$f" ]; then
        MODELS+=("$f")
      fi
    done
  fi
done

if [ ${#MODELS[@]} -eq 0 ]; then
  echo "❌ 没有找到模型文件（.gguf）"
  echo ""
  echo "请把模型文件放到以下任一目录："
  echo "  1. $MODEL_DIR"
  echo "  2. /sdcard/Download（手机下载目录）"
  echo ""
  echo "或者直接下载模型："
  echo "  cd $PROJECT_DIR/on-device"
  echo "  ./download_model.sh 9b   # 9B Q4（约5.6GB）"
  echo "  ./download_model.sh 4b   # 4B Q4（约2.5GB，更快）"
  echo ""
  exit 1
fi

# 列出模型
echo "📦 找到以下模型："
echo ""
for i in "${!MODELS[@]}"; do
  f="${MODELS[$i]}"
  name=$(basename "$f")
  size=$(du -h "$f" | cut -f1)
  echo "  [$((i+1))] $name ($size)"
done
echo ""

# 选择模型
if [ ${#MODELS[@]} -eq 1 ]; then
  MODEL="${MODELS[0]}"
  echo "✅ 自动选择: $(basename "$MODEL")"
else
  read -p "请选择模型编号 [1-${#MODELS[@]}]: " choice
  if ! [[ "$choice" =~ ^[0-9]+$ ]] || [ "$choice" -lt 1 ] || [ "$choice" -gt ${#MODELS[@]} ]; then
    echo "❌ 无效选择"
    exit 1
  fi
  MODEL="${MODELS[$((choice-1))]}"
  echo "✅ 已选择: $(basename "$MODEL")"
fi

# 选择上下文大小
echo ""
echo "📐 上下文大小（越大记忆越长，但越慢越占内存）"
echo "  [1] 4096 （快速，省内存）"
echo "  [2] 8192 （平衡，推荐）"
echo "  [3] 16384（长记忆，较慢）"
read -p "请选择 [1-3，默认2]: " ctx_choice
case "${ctx_choice:-2}" in
  1) CTX=4096 ;;
  2) CTX=8192 ;;
  3) CTX=16384 ;;
  *) CTX=8192 ;;
esac
echo "✅ 上下文: ${CTX} tokens"

# 清理旧进程
echo ""
echo "🧹 清理旧进程..."
pkill -f "llama-server" 2>/dev/null || true
pkill -f "mobile_server.py" 2>/dev/null || true
sleep 1

# 启动 llama-server
echo ""
echo "🚀 启动模型推理服务..."
echo "   模型: $(basename "$MODEL")"
echo "   上下文: ${CTX}"
echo "   端口: ${LLAMA_PORT}"
echo ""

"$LLAMA_BIN" \
  -m "$MODEL" \
  --host 127.0.0.1 \
  --port "$LLAMA_PORT" \
  -c "$CTX" \
  --alias "qwen-local" \
  --no-mmap \
  > "$HOME/llama-server.log" 2>&1 &
LLAMA_PID=$!

# 等待 llama-server 启动
echo "⏳ 等待模型加载（约10-60秒，取决于模型大小）..."
READY=0
for i in $(seq 1 60); do
  if curl -s "http://127.0.0.1:${LLAMA_PORT}/v1/models" >/dev/null 2>&1; then
    READY=1
    break
  fi
  if ! kill -0 "$LLAMA_PID" 2>/dev/null; then
    echo "❌ 模型服务启动失败！"
    echo ""
    echo "错误日志："
    tail -20 "$HOME/llama-server.log"
    exit 1
  fi
  echo -n "."
  sleep 1
done
echo ""

if [ "$READY" -eq 0 ]; then
  echo "❌ 模型加载超时，请检查内存是否足够"
  echo "   尝试更小的模型或更小的上下文"
  kill "$LLAMA_PID" 2>/dev/null || true
  exit 1
fi

echo "✅ 模型服务已就绪！"
echo ""

# 启动酒馆服务端
echo "🚀 启动 AI 酒馆服务端..."
echo "   地址: http://127.0.0.1:${SERVER_PORT}"
echo ""

cd "$PROJECT_DIR"
python mobile_server.py \
  --engine llamacpp \
  --host 127.0.0.1 \
  --port "$SERVER_PORT" \
  --model "qwen-local" \
  --data "$PROJECT_DIR/data" &
SERVER_PID=$!

# 等待服务端启动
sleep 2
if ! kill -0 "$SERVER_PID" 2>/dev/null; then
  echo "❌ 酒馆服务端启动失败"
  kill "$LLAMA_PID" 2>/dev/null || true
  exit 1
fi

# 完成
clear
echo "╔══════════════════════════════════════╗"
echo "║        ✅ AI 酒馆已启动！              ║"
echo "╚══════════════════════════════════════╝"
echo ""
echo "📱 手机浏览器打开："
echo "   http://127.0.0.1:${SERVER_PORT}"
echo ""
echo "📖 使用说明："
echo "   1. 连接页选择「本机模式」"
echo "   2. 地址自动填好 http://127.0.0.1:${SERVER_PORT}"
echo "   3. 密码留空，点「连接」"
echo "   4. 选择书库，开始聊天！"
echo ""
echo "💡 提示："
echo "   - 把网页「添加到主屏幕」，以后点图标直接用"
echo "   - 按 Ctrl+C 停止所有服务"
echo "   - 模型日志：$HOME/llama-server.log"
echo ""
echo "═══════════════════════════════════════"
echo "服务运行中... 按 Ctrl+C 停止"
echo "═══════════════════════════════════════"

# 等待用户中断
trap 'echo ""; echo "🛑 正在停止服务..."; kill "$LLAMA_PID" 2>/dev/null; kill "$SERVER_PID" 2>/dev/null; echo "✅ 已停止"; exit 0' INT TERM

wait
