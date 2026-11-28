# offline/ — 无依赖的世界书引擎内核

这个目录把 `ai-worldbook-engine` 的核心逻辑抽成**纯 Python、零依赖、无网络**的三个函数，用来在受限环境里跑通整条注入管线——典型场景是 Kaggle Notebook（kernel 不能联网、每周 30 小时 GPU，但也不需要联网）。

```
worldbook_agent.py       Entry / build_lore / recall_memory / build_system / build_messages / MockLLM
test_worldbook_agent.py  11 条单元测试，覆盖触发、位置、深度、概率、记忆上限、消息窗口
demo.py                  打印一次完整装配出的 prompt（不需要模型）
```

跑起来：

```bash
python -m unittest -v test_worldbook_agent.py
python demo.py
```

## 注入管线

```
user_input + 最近 N 条历史
        │
        ├─ 触发扫描（不区分大小写子串匹配，constant 无条件）
        │     ├─ position=before → 「# 世界设定」块，按 depth 升序
        │     └─ position=after  → 「# 近期设定」块，紧跟角色描述之后
        ├─ 长期记忆召回（关键词命中，最多 6 条）
        └─ 模板顺序：角色扮演总则 → 世界设定 → 角色/性格/场景/风格
                      → 你面对的人 → 近期设定 → 长期记忆 → 对话示例 → 输出要求
```

`position` 的意义：`before` 放“这个世界的物理法则”，越靠前越不容置疑；`after` 放“眼下这间屋子里的事实”，离台词越近，模型越容易在当轮用上。世界书条目的 `depth` 越大越靠后，用来做“总则 → 细则 → 临时状态”的分层。

## 和在线版的关系

在线版（`mobile_server.py`）里这两段逻辑藏在 `buildLoreText()` / `buildSystem()` 里，带 DOM 与网络依赖。这里是把相同语义重写为可测试的函数，行为差异只有一处：在线版按“最近 6 条消息 + 当前输入”整体做匹配，这里把 `recent_text` 显式传入，便于在 notebook 或测试里控制上下文。
