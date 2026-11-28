# 📱 AI 酒馆 · 手机离线模式部署指南

## 超简单三步搞定

### 第一步：安装 Termux
从 **F-Droid** 下载安装 Termux（**不要用 Google Play 版**，已停更会报错）：
- 地址：https://f-droid.org/packages/com.termux/
- 打开 Termux，执行一次：`pkg update -y`

### 第二步：放模型文件
把电脑上的 `.gguf` 模型文件拷到手机，任选一种方式：

**方式A（数据线/微信传输）：**
- 把模型文件放到手机的 **Download** 目录
- 启动器会自动扫描到

**方式B（直接在手机下载）：**
```bash
cd ~/AI-Tavern-Mobile/on-device
./download_model.sh 9b    # 下载9B Q4（约5.6GB，骁龙8+推荐）
# 或
./download_model.sh 4b    # 下载4B Q4（约2.5GB，速度更快）
```

### 第三步：安装并启动
```bash
# 1. 一键安装（一次性，约10-20分钟）
cd ~/AI-Tavern-Mobile/on-device
bash install.sh

# 2. 启动（以后每次用都运行这个）
./start.sh
```

启动器会自动：
- 扫描所有模型文件（Download 目录 + models 目录）
- 让你选择用哪个模型
- 让你选择上下文大小
- 自动启动模型服务和酒馆服务

启动后，手机浏览器打开 **http://127.0.0.1:8090**，选择「本机模式」即可使用！

---

## 📦 把项目拷到手机

如果项目还没在手机上：

1. 把整个 `AI-Tavern-Mobile_doubao优化版` 文件夹拷到手机 Download 目录
2. 在 Termux 里执行：
```bash
termux-setup-storage
cp -r /sdcard/Download/AI-Tavern-Mobile_doubao优化版 ~/AI-Tavern-Mobile
```

---

## ⚡ 速度参考（骁龙8+，CPU）

| 模型 | 大小 | 速度 | 推荐场景 |
|------|------|------|----------|
| Qwen3-4B Q4 | 2.5GB | 8-15 tok/s | 快速响应，日常聊天 |
| Qwen3.5-9B Q4 | 5.6GB | 3-6 tok/s | 质量更好，角色扮演 |
| Qwen2.5-7B Q4 | 4.7GB | 5-8 tok/s | 平衡之选 |

> 想更快可开启 GPU 加速（Vulkan），但较折腾，CPU 版已够用。

---

## ❓ 常见问题

**Q：启动器说"没有找到模型文件"**
A：把 `.gguf` 文件放到手机 Download 目录，或者运行 `./download_model.sh 9b` 下载。

**Q：模型加载失败/内存不足**
A：换更小的模型（4B），或启动时选择 4096 上下文。

**Q：手机发热严重**
A：正常，模型推理吃 CPU。玩完记得按 Ctrl+C 停止。

**Q：Termux 里 pkg 命令报错**
A：确认是从 F-Droid 安装的 Termux，不是 Google Play 版。

**Q：怎么添加到桌面像 App 一样用？**
A：Chrome 打开 http://127.0.0.1:8090 → 右上角菜单 →「添加到主屏幕」。

---

## 📁 目录结构

```
~/（Termux 主目录）
├── AI-Tavern-Mobile/     # 项目目录
│   ├── mobile_server.py   # 酒馆服务端
│   ├── app/               # 前端界面
│   ├── data/              # 数据（角色/世界书/对话）
│   └── on-device/         # 手机部署脚本
│       ├── install.sh     # 一键安装
│       ├── start.sh       # 启动器（选择模型）
│       └── download_model.sh # 下载模型
├── llama.cpp/             # 模型推理引擎
└── models/                # 模型文件目录
```
