#!/data/data/com.termux/files/usr/bin/bash
# 下载 GGUF 模型
# 用法：
#   ./download_model.sh              # 默认下载 Qwen3.5-9B Q4（约5.6GB，骁龙8+推荐）
#   ./download_model.sh 4b           # 下载 4B 模型（约2.5GB，速度更快）
#   ./download_model.sh 7b           # 下载 7B 模型（约4.7GB，平衡）
#   ./download_model.sh "自定义URL"   # 下载指定URL的模型
set -e
mkdir -p "$HOME/models"
cd "$HOME/models"

# 国内镜像（魔搭社区，下载快）
MIRROR="https://modelscope.cn/models"

case "${1:-9b}" in
  4b|4B)
    URL="$MIRROR/Qwen/Qwen3-4B-GGUF/resolve/master/qwen3-4b-q4_k_m.gguf"
    FNAME="qwen3-4b-q4_k_m.gguf"
    ;;
  7b|7B)
    URL="$MIRROR/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/master/qwen2.5-7b-instruct-q4_k_m.gguf"
    FNAME="qwen2.5-7b-instruct-q4_k_m.gguf"
    ;;
  9b|9B)
    # Qwen3.5-9B Q4（用户常用模型，约5.6GB）
    # ModelScope 真实仓库：bartowski/Qwen_Qwen3.5-9B-GGUF
    URL="$MIRROR/bartowski/Qwen_Qwen3.5-9B-GGUF/resolve/master/Qwen3.5-9B-Q4_K_M.gguf"
    FNAME="Qwen3.5-9B-Q4_K_M.gguf"
    ;;
  http*|https*)
    URL="$1"
    FNAME="$(basename "$URL")"
    ;;
  *)
    echo "未知参数: $1"
    echo "用法: ./download_model.sh [4b|7b|9b|URL]"
    exit 1
    ;;
esac

if [ ! -f "$FNAME" ]; then
  echo "=========================================="
  echo "  下载模型: $FNAME"
  echo "  来源: 魔搭社区（国内镜像）"
  echo "=========================================="
  curl -L --progress-bar -o "$FNAME" "$URL"
  echo ""
  echo "下载完成！"
else
  echo "模型已存在: $FNAME（跳过下载）"
fi

# 显示文件大小
SIZE=$(du -h "$FNAME" | cut -f1)
echo "模型大小: $SIZE"
echo "模型路径: $HOME/models/$FNAME"
echo ""
echo "下一步: ./run.sh \"$HOME/models/$FNAME\""
