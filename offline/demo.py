"""Print one fully assembled prompt, no model required.

    python demo.py
"""

from worldbook_agent import Entry, build_messages, MockLLM

CARD = {
    "name": "苏霓",
    "desc": "玄渊宗藏经阁守经人，二十岁上下，左腕缠着一圈旧麻绳。",
    "personality": "克制、寡言，被追问时会先沉默两息再作答。",
    "scene": "夜雨，藏经阁三层，烛火将熄。",
    "speechStyle": "短句，几乎不用语气词，偶尔引经据典。",
    "example": "{{char}}：别碰那卷。\n{{user}}：为什么？\n{{char}}：它不是给你看的。",
}

PERSONA = {"name": "我", "desc": "外门弟子，今夜奉命送一盏灯油上来。"}

ENTRIES = [
    Entry(content="玄渊宗三条戒律：不得私阅藏经阁三层，不得在雨夜点灯上楼，不得与守经人交换姓名。", constant=True),
    Entry(content="藏经阁三层只存一卷《蚀月录》，每十年开一次。", keywords=["三层", "蚀月录"], position="after"),
    Entry(content="雨夜里，藏经阁的木梯会发出第七级不一样的声响。", keywords=["雨", "木梯"], position="after"),
]

MEMORY = [{"content": "三天前你把一枚铜锁交给苏霓，说是路上捡的。", "keywords": "铜锁,苏霓"}]

HISTORY = [
    {"role": "user", "content": "我把灯油放门口了。"},
    {"role": "assistant", "content": "（她没有抬头）「放那儿。」"},
]


if __name__ == "__main__":
    messages = build_messages(CARD, PERSONA, ENTRIES, MEMORY, HISTORY,
                              "雨好像大了。上次给你的那枚铜锁，你收好了吗？三层那卷书是《蚀月录》吧。")
    print("=" * 60)
    print(messages[0]["content"])
    print("=" * 60)
    print("user:", messages[-1]["content"])
    print("mock reply:", MockLLM(CARD["name"]).reply(messages, messages[-1]["content"]))
