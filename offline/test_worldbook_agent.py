import random
import unittest

from worldbook_agent import (
    Entry,
    build_lore,
    build_messages,
    build_system,
    recall_memory,
)


def e(**kw):
    defaults = dict(content="x", keywords=[], constant=False, enabled=True,
                    position="before", depth=0, probability=100)
    defaults.update(kw)
    return Entry(**defaults)


class TestLore(unittest.TestCase):
    def test_constant_always_injected(self):
        entries = [e(content="世界法则", constant=True)]
        self.assertEqual(build_lore(entries, "随便一句话"), "世界法则")

    def test_keyword_trigger(self):
        entries = [e(content="灵气枯竭", keywords=["灵气"])]
        self.assertEqual(build_lore(entries, "这里的灵气很稀薄"), "灵气枯竭")
        self.assertEqual(build_lore(entries, "今天天气不错"), "")

    def test_disabled_entry_skipped(self):
        entries = [e(content="废设定", constant=True, enabled=False)]
        self.assertEqual(build_lore(entries, ""), "")

    def test_position_split(self):
        entries = [e(content="前置", position="before", constant=True),
                   e(content="后置", position="after", constant=True)]
        self.assertEqual(build_lore(entries, "", "before"), "前置")
        self.assertEqual(build_lore(entries, "", "after"), "后置")

    def test_depth_order(self):
        entries = [e(content="深", depth=2, constant=True),
                   e(content="浅", depth=0, constant=True)]
        self.assertEqual(build_lore(entries, ""), "浅\n深")

    def test_probability_bounds(self):
        entries = [e(content="永不", keywords=["a"], probability=0)]
        self.assertEqual(build_lore(entries, "a", rng=random.Random(1)), "")
        entries = [e(content="必中", keywords=["a"], probability=100)]
        self.assertEqual(build_lore(entries, "a", rng=random.Random(1)), "必中")

    def test_probability_is_deterministic_with_seed(self):
        entries = [e(content="半概率", keywords=["a"], probability=50)]
        self.assertEqual(
            build_lore(entries, "a", rng=random.Random(7)),
            build_lore(entries, "a", rng=random.Random(7)),
        )


class TestMemory(unittest.TestCase):
    def test_limit_six(self):
        memory = [{"content": f"m{i}", "constant": True} for i in range(10)]
        self.assertEqual(len(recall_memory(memory, "")), 6)

    def test_keyword_recall(self):
        memory = [{"content": "铜锁交给了苏霓", "keywords": "铜锁,交接"},
                  {"content": "无关记忆", "keywords": "别的"}]
        self.assertEqual(recall_memory(memory, "那把铜锁呢"), ["铜锁交给了苏霓"])


class TestSystem(unittest.TestCase):
    card = {"name": "苏霓", "desc": "守经人", "personality": "克制",
            "scene": "夜雨", "speechStyle": "短句",
            "example": "{{char}}：别碰。\n{{user}}：为什么？"}
    persona = {"name": "我", "desc": "外门弟子"}
    entries = [e(content="玄渊宗有三条戒律", constant=True, position="before"),
               e(content="藏经阁今夜封楼", keywords=["藏经阁"], position="after")]
    memory = [{"content": "你把铜锁交给她", "keywords": "铜锁"}]

    def test_sections_order(self):
        system = build_system(self.card, self.persona, self.entries,
                              self.memory, "我拿着铜锁站在藏经阁门口")
        idx = [system.index(s) for s in ("# 世界设定", "# 角色设定", "# 性格特点",
                                        "# 当前场景", "# 说话风格", "# 你面对的人",
                                        "# 近期设定", "# 之前发生的事", "# 对话风格示例", "# 输出要求")]
        self.assertEqual(idx, sorted(idx))
        self.assertIn("藏经阁今夜封楼", system)
        self.assertIn("苏霓：别碰。", system)

    def test_window_limits_history(self):
        history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"第{i}句"}
                   for i in range(10)]
        messages = build_messages(self.card, self.persona, self.entries,
                                  self.memory, history, "现在呢", window=6)
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(len(messages), 1 + 6 + 1)
        self.assertIn("第4句", messages[1]["content"])
        self.assertNotIn("第3句", messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
