#!/data/data/com.termux/files/usr/bin/bash
# 一键启动：先起 llama-server（模型），再起 AI 酒馆服务端
# 用法：
#   ./run.sh                          # 用默认模型启动
#   ./run.sh /path/to/model.gguf     # 指定模型
#   ./run.sh /path/to/model.gguf 4096 # 指定模型和上下文大小
set -e

# 配置
MODEL="${1:-$HOME/models/qwen3.5-9b-instruct-q4_k_m.gguf}"
CTX="${2:-8192}"
ALIAS="qwen-local"
LLAMA_PORT=8080
SERVER_PORT=8090
PROJECT_DIR="$HOME/AI-Tavern-Mobile"

# 检查模型是否存在
if [ ! -f "$MODEL" ]; then
  echo "❌ 模型文件不存在: $MODEL"
  echo ""
  echo "请先下载模型："
  echo "  cd $PROJECT_DIR/on-device"
  echo "  ./download_model.sh 9b   # 下载9B模型（约5.6GB）"
  echo "  ./download_model.sh 4b   # 下载4B模型（约2.5GB，更快）"
  exit 1
fi

# 检查 llama-server 是否编译
if [ ! -f "$HOME/llama.cpp/build/bin/llama-server" ]; then
  echo "❌ llama-server 未编译，请先运行："
  echo "  cd $PROJECT_DIR/on-device"
  echo "  ./setup_llamacpp.sh"
  exit 1
fi

# 清理旧进程
pkill -f "llama-server" 2>/dev/null || true
pkill -f "mobile_server.py" 2>/dev/null || true
sleep 1

echo "=========================================="
echo "  AI 酒馆 · 手机离线模式"
echo "=========================================="
echo "  模型: $(basename "$MODEL")"
echo "  上下文: ${CTX} tokens"
echo "  模型服务: http://127.0.0.1:${LLAMA_PORT}"
echo "  酒馆服务: http://127.0.0.1:${SERVER_PORT}"
echo "=========================================="
echo ""

# 启动 llama-server
echo "🚀 启动模型推理服务（llama-server）…"
"$HOME/llama.cpp/build/bin/llama-server" \
  -m "$MODEL" \
  --host 127.0.0.1 \
  --port "$LLAMA_PORT" \
  -c "$CTX" \
  --alias "$ALIAS" \
  --no-mmap \
  > "$HOME/llama-server.log" 2>&1 &
LLAMA_PID=$!

# 等待 llama-server 启动
echo "⏳ 等待模型加载（约10-30秒）…"
for i in $(seq 1 30); do
  if curl -s "http://127.0.0.1:${LLAMA_PORT}/v1/models" >/dev/null 2>&1; then
    echo "✅ 模型服务已就绪"
    break
  fi
  if ! kill -0 "$LLAMA_PID" 2>/dev/null; then
    echo "❌ 模型服务启动失败，查看日志："
    cat "$HOME/llama-server.log"
    exit 1
  fi
  sleep 1
done

echo ""
echo "🚀 启动 AI 酒馆服务端…"
cd "$PROJECT_DIR"
python mobile_server.py \
  --engine llamacpp \
  --host 127.0.0.1 \
  --port "$SERVER_PORT" \
  --model "$ALIAS" \
  --data "$PROJECT_DIR/data"

# 清理
kill "$LLAMA_PID" 2>/dev/null || true
echo ""
echo "已停止所有服务"
