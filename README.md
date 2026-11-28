# ai-worldbook-engine

> 世界书驱动的**本地** AI 角色扮演引擎。零第三方依赖（Python 标准库 + 原生 HTML/JS/PWA），手机或电脑都能离线跑。
>
> A dependency-free, locally-hosted role-play engine driven by **world books**: multi-book libraries, character cards, keyword-triggered lore injection, and long-term memory. Runs offline with Ollama or llama.cpp.

## 它解决什么问题

大多数"酒馆"类前端把世界书、角色卡、记忆全塞进一个全局状态，换个故事就互相污染。这个引擎按**书库（book）**做物理隔离：每本书有自己的角色、世界书、对话、记忆、人设、头像，互不串味。

## 特性

| 能力 | 说明 |
|---|---|
| 多书库 | 创建/切换/删除书库，数据按目录隔离 |
| 世界书 | 条目支持 `constant`（常驻）与 `keywords`（触发）两种注入方式 |
| 长期记忆 | 关键词召回 + 常驻条目，最多注入 6 条 |
| 触发窗口 | 最近 6 条消息 + 当前输入作为召回语料 |
| 双引擎 | `--engine ollama` 或 `--engine llamacpp` |
| 鉴权 | 设置密码后所有 `/api/*` 需 `Bearer` 令牌 |
| PWA | 手机扫码连电脑，或手机本机运行 |

## 架构

```
┌──────────────┐   HTTP/JSON   ┌────────────────────┐   HTTP   ┌─────────────┐
│ 手机 PWA      │ ────────────▶ │ mobile_server.py    │ ───────▶ │ Ollama      │
│ app/index.html│              │ 标准库 http.server  │          │ llama.cpp   │
│ (书库/角色/聊天)│ ◀──────────── │ 书库隔离 + 记忆检索  │ ◀─────── │ server      │
└──────────────┘               └────────────────────┘          └─────────────┘
                                        │
                                        ▼
                               data/books/<书名>/
                                 characters/ worldbooks/
                                 chats/ memory/ avatars/ persona.json
```

## 快速开始

```bash
# 1. 起一个本地模型服务（二选一）
ollama serve
# 或 llama.cpp: ./server -m model.gguf --port 8080

# 2. 起引擎
python mobile_server.py --engine ollama --port 8090 --data ./data \
  --password yourpass --model qwen35-9b:q8 \
  --ollama-url http://127.0.0.1:11434

# 3. 浏览器打开
# http://127.0.0.1:8090  → 选书库 → 开始对话
```

手机连接：电脑端点「手机连接」出二维码，手机扫码进同一个局域网地址。

## 注入管线（核心）

每次请求的 system prompt 由 `buildSystem()` 组装，顺序固定：

1. 角色扮演总则（第一人称、不跳戏）
2. `# 角色设定` / `# 性格特点` / `# 当前场景` / `# 说话风格`
3. `# 你面对的人`（用户人设 persona）
4. `# 世界设定`（世界书命中条目，见下）
5. `# 之前发生的事（长期记忆）`（最多 6 条）
6. `# 对话风格示例`（`{{char}}` / `{{user}}` 占位替换）
7. `# 输出要求`（动作描写 + 台词，推进剧情）

世界书命中规则（`buildLoreText()`）：

- `constant: true` 的条目**每次都注入**；
- 其余条目在「最近 6 条消息 + 当前输入」这段文本里做**子串匹配**，命中任一 `keywords` 就注入；
- `enabled: false` 的条目直接跳过。

细节与数据结构见 [`docs/prompt-pipeline.md`](docs/prompt-pipeline.md) 与 [`docs/worldbook-schema.md`](docs/worldbook-schema.md)。

## 目录

```
mobile_server.py      # 服务端：书库隔离、记忆检索、鉴权、静态托管
app/                  # PWA：连接页、书库选择、聊天界面、世界书编辑器
offline/              # 零依赖内核：Entry / build_lore / build_system + 11 条测试
data/books/玄渊大陆/   # 示例书库：角色卡 + 世界书
docs/                 # 注入管线与世界书结构说明
```

## 离线内核

`offline/worldbook_agent.py` 是把注入管线抽出来的纯函数版本：无 DOM、无网络、零依赖，可在 Kaggle Notebook（kernel 不能联网）里直接跑。

```bash
cd offline
python -m unittest -v test_worldbook_agent.py   # 11 passed
python demo.py                                  # 打印一次完整装配的 prompt
```

支持 `position` 分段（`before` 放世界法则、`after` 放眼下事实）、`depth` 分层、`probability` 概率触发。详见 [`offline/README.md`](offline/README.md)。

## 已知限制

- 关键词匹配是**子串匹配**，不做分词与同义词扩展；
- 召回窗口固定 6 条，长对话里早期设定会掉出窗口（常驻条目可规避）；
- 局域网内是明文 HTTP，仅适合可信网络。

## License

MIT
