# 世界书与角色卡数据结构

数据落在 `data/books/<书名>/` 下，一本书一套，互不共享。

## 世界书 `worldbooks/<id>.json`

```json
{
  "id": "xuanyuan_continent",
  "name": "玄渊大陆",
  "entries": [
    {
      "title": "灵气枯竭",
      "keywords": ["灵气", "修炼", "境界"],
      "content": "三百年灵气衰减，金丹以上已绝迹……",
      "constant": false,
      "enabled": true
    },
    {
      "title": "主线身份",
      "keywords": [],
      "content": "你是玄渊宗最后一名守经人。",
      "constant": true,
      "enabled": true
    }
  ]
}
```

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `id` | string | 是 | 文件名与引用键，保存时由服务端生成或沿用 |
| `name` | string | 是 | 显示名 |
| `entries[].title` | string | 否 | 条目标题，仅用于界面 |
| `entries[].keywords` | string[] | 触发条目必填 | 命中任一即注入，子串匹配、忽略大小写 |
| `entries[].content` | string | 是 | 真正进入 prompt 的文本 |
| `entries[].constant` | bool | 否 | `true` 时无条件注入 |
| `entries[].enabled` | bool | 否 | `false` 时整条跳过 |

约定：

- `constant: true` 的条目不要再填关键词，避免语义重复；
- 单条 `content` 建议 ≤ 300 字，否则容易挤占上下文；
- `keywords` 用逗号或顿号分隔录入，前端会 split 成数组。

## 角色卡 `characters/<id>.json`

```json
{
  "id": "suni_tavern",
  "name": "苏霓",
  "desc": "玄渊宗守经人，外表二十出头……",
  "personality": "克制、话少、对陌生人保持距离",
  "scene": "夜雨，藏经阁",
  "speechStyle": "短句，少用感叹号",
  "first": "（抬头看你一眼）……你来晚了。",
  "example": "{{char}}：别碰那卷经。\n{{user}}：为什么？",
  "avatar": "avatars/suni.png",
  "bookId": "玄渊大陆"
}
```

| 字段 | 进入 prompt 的段落 |
|---|---|
| `desc` | `# 角色设定` |
| `personality` | `# 性格特点` |
| `scene` / `scenario` | `# 当前场景` |
| `speechStyle` | `# 说话风格` |
| `example` | `# 对话风格示例`（`{{char}}` / `{{user}}` 会被替换） |
| `first` | 新对话的第一条 assistant 消息 |

## 记忆 `memory/<charId>.json`

```json
{
  "entries": [
    {"content": "你把铜锁交给了苏霓。", "keywords": "铜锁,交接", "constant": false, "enabled": true}
  ]
}
```

召回规则与世界书一致，但**最多注入 6 条**。

## 人设 `persona.json`

```json
{"name": "我", "desc": "初入玄渊宗的外门弟子"}
```

## 书库元数据

`data/books/<书名>/meta.json` 记录创建时间与角色数量，用于书库选择页展示；不参与 prompt 组装。
