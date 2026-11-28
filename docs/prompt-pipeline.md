# 提示词装配管线

本文件说明一次对话请求里，system prompt 是怎么拼出来的。所有逻辑都在前端 `app/index.html`，服务端只负责存数据与转发模型请求。

## 1. 触发窗口

```js
const recent = state.messages.slice(-6).map(m => m.content).join("\n") + $("input").value;
```

- 取**最近 6 条**消息（用户与角色混排）；
- 拼上输入框里**尚未发送**的当前文本；
- 这段文本既是世界书的召回语料，也是记忆的召回语料。

## 2. 世界书命中

```js
for (const e of b.entries) {
  if (e.enabled === false) continue;
  if (e.constant) hit.push(e.content);                       // 常驻，无条件注入
  else if ((e.keywords || []).some(k => hay.includes(k.toLowerCase()))) hit.push(e.content);
}
return hit.filter(Boolean).join("\n");
```

- `constant: true` → 每次都进 prompt，适合"世界基本法则、主角身份"这类必须一直在场的设定；
- 其余条目按 `keywords` 做**不区分大小写的子串匹配**；
- 命中条目按世界书内顺序拼接，用换行分隔；
- 不做去重、不做长度裁剪——条目写太长会直接顶掉上下文预算。

## 3. 长期记忆

```js
const hits = state.memory.entries.filter(e => {
  if (e.enabled === false) return false;
  if (e.constant) return true;
  const t = (e.content + " " + e.keywords).toLowerCase();
  return t.split(/[,，\s]+/).some(k => k.length >= 2 && kw.includes(k));
}).slice(0, 6);
```

- 召回语料同上（最近 6 条 + 当前输入）；
- 单个关键词长度至少 2；
- **最多 6 条**，按记忆数组顺序取，不做相关性排序。

## 4. system prompt 段落顺序

| 顺序 | 段落 | 来源 | 缺失时 |
|---|---|---|---|
| 1 | 角色扮演总则 | 硬编码 | 必有 |
| 2 | `# 角色设定` | `character.desc` | 跳过 |
| 3 | `# 性格特点` | `character.personality` | 跳过 |
| 4 | `# 当前场景` | `character.scene` / `scenario` | 跳过 |
| 5 | `# 说话风格` | `character.speechStyle` | 跳过 |
| 6 | `# 你面对的人` | `persona.name` / `persona.desc` | 跳过 |
| 7 | `# 世界设定` | 世界书命中条目 | 跳过 |
| 8 | `# 之前发生的事（长期记忆，必须遵循）` | 记忆命中条目 | 跳过 |
| 9 | `# 对话风格示例` | `character.example`，替换 `{{char}}`/`{{user}}` | 跳过 |
| 10 | `# 输出要求` | 硬编码 | 必有 |

## 5. 为什么这样排

- **设定在前、记忆在后**：先给身份与世界观，再给"发生过什么"，模型更不容易把记忆当成设定；
- **示例放在记忆之后**：示例只约束文风，放最后一段能减少它被长设定淹没；
- **输出要求永远最后**：模型对末尾指令最敏感，"动作 + 台词、别复述用户"这类格式要求放在最尾部。

## 6. 移植到其他运行环境

要在无浏览器的环境（例如 Kaggle Notebook）复现同一套行为，只需实现两个纯函数：

```python
def build_lore_text(entries, recent_text):
    hits = []
    for e in entries:
        if e.get("enabled") is False: continue
        if e.get("constant"): hits.append(e["content"])
        elif any(k and k.lower() in recent_text.lower() for k in e.get("keywords", [])):
            hits.append(e["content"])
    return "\n".join(x for x in hits if x)

def build_system(card, persona, entries, memory, recent_text):
    ...
```

这两个函数不依赖 DOM、不依赖网络，是把这个引擎搬到 Kaggle/CLI 的关键。
