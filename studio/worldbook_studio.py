"""Worldbook Studio - an offline, multi-book roleplay workbench.

One file: engine + sample data + Gradio app. No network, no model required.
Run:  python worldbook_studio.py     (opens a local Gradio page)
In Kaggle: build_app() is called with launch(inline=True).
"""

from __future__ import annotations

import copy
import json
import os
import random
import tempfile
from dataclasses import dataclass, field
from typing import Any, Iterable


# ---------------------------------------------------------------- engine core

@dataclass
class Entry:
    content: str
    title: str = ""
    keywords: list[str] = field(default_factory=list)
    constant: bool = False
    enabled: bool = True
    position: str = "before"
    depth: int = 0
    probability: int = 100

    def to_row(self):
        return [self.enabled, self.title, ",".join(self.keywords), self.constant,
                self.position, self.depth, self.probability, self.content]

    def to_dict(self):
        return {"title": self.title, "keywords": self.keywords, "content": self.content,
                "constant": self.constant, "enabled": self.enabled,
                "position": self.position, "depth": self.depth,
                "probability": self.probability}


HEADERS = ["启用", "标题", "关键词", "常驻", "位置", "深度", "概率", "内容"]


def _bool(v, default=True):
    if isinstance(v, bool):
        return v
    if v is None:
        return default
    s = str(v).strip().lower()
    if s in ("false", "0", "no", "否", ""):
        return False
    return True


def _int(v, default=0):
    try:
        if v is None or str(v).strip() == "":
            return default
        return int(float(v))
    except Exception:
        return default


def entry_from_row(row) -> Entry:
    row = list(row) + [""] * (8 - len(row))
    keywords = [k.strip() for k in str(row[2]).replace("，", ",").split(",") if k.strip()]
    position = "after" if str(row[4]).strip() == "after" else "before"
    return Entry(content=str(row[7]), title=str(row[1]), keywords=keywords,
                 constant=_bool(row[3], False), enabled=_bool(row[0], True),
                 position=position, depth=_int(row[5], 0),
                 probability=max(0, min(100, _int(row[6], 100))))


def _matched(entry: Entry, haystack: str, rng=None) -> bool:
    if not entry.enabled:
        return False
    hit = entry.constant or any(k.lower() in haystack for k in entry.keywords)
    if not hit:
        return False
    if entry.probability >= 100:
        return True
    if entry.probability <= 0:
        return False
    return (rng or random).randrange(100) < entry.probability


def build_lore(entries: Iterable[Entry], recent_text: str, position: str = "before", rng=None) -> str:
    hay = recent_text.lower()
    picked = []
    for idx, e in enumerate(entries):
        if e.position == position and _matched(e, hay, rng):
            picked.append((e.depth, idx, e.content))
    picked.sort(key=lambda t: (t[0], t[1]))
    return "\n".join(t for _, _, t in picked if t)


def recall_memory(memory: list[dict], recent_text: str, limit: int = 6) -> list[str]:
    hay = recent_text.lower()
    out = []
    for m in memory:
        if m.get("enabled", True) is False:
            continue
        keys = [k.strip().lower() for k in str(m.get("keywords", "")).replace("，", ",").split(",") if len(k.strip()) >= 2]
        if m.get("constant") or any(k in hay for k in keys):
            out.append(str(m.get("content", "")))
        if len(out) >= limit:
            break
    return [x for x in out if x][:limit]


def build_system(card: dict, persona: dict, entries, memory, recent_text, rng=None) -> str:
    name = card.get("name") or "角色"
    parts = [f"你正在与用户进行沉浸式角色扮演。你要扮演的角色是「{name}」，全程以{name}的第一人称回应，绝不跳出角色、不以作者或AI视角解释，不提及你是语言模型。\n"]

    before = build_lore(entries, recent_text, "before", rng)
    if before:
        parts.append(f"\n# 世界设定（必须严格遵循，不得与之矛盾）\n{before}\n")

    for label, key in (("角色设定", "desc"), ("性格特点", "personality"),
                       ("当前场景", "scene"), ("说话风格", "speechStyle")):
        value = card.get(key)
        if value:
            parts.append(f"\n# {label}\n{value}\n")

    pname = persona.get("name") or "我"
    if persona.get("desc") or pname:
        parts.append(f"\n# 你面对的人（{pname}）\n{persona.get('desc') or pname}\n")

    after = build_lore(entries, recent_text, "after", rng)
    if after:
        parts.append(f"\n# 近期设定（与本轮对话直接相关）\n{after}\n")

    mems = recall_memory(memory, recent_text)
    if mems:
        parts.append("\n# 之前发生的事（长期记忆，必须遵循）\n" + "\n".join(f"- {m}" for m in mems) + "\n")

    if card.get("example"):
        ex = str(card["example"]).replace("{{char}}", name).replace("{{user}}", pname)
        parts.append(f"\n# 对话风格示例\n{ex}\n")

    parts.append(f"\n# 输出要求\n直接输出{name}的反应。可用 *动作/神态/环境* 描写增强画面感，台词自然、符合人设与当前情绪；推进剧情，不要重复用户的话，不要罗列要点。")
    return "".join(parts)


def build_messages(card, persona, entries, memory, history, user_input, window: int = 6):
    recent = "\n".join(str(m.get("content", "")) for m in history[-window:]) + user_input
    system = build_system(card, persona, entries, memory, recent)
    msgs = [{"role": "system", "content": system}]
    msgs.extend({"role": m.get("role", "user"), "content": str(m.get("content", ""))} for m in history[-window:])
    msgs.append({"role": "user", "content": user_input})
    return msgs


# ---------------------------------------------------------------- sample books

def _book(card, persona, rows, memory):
    return {"card": card, "persona": persona, "entries": [entry_from_row(r) for r in rows], "memory": memory}


BOOKS: dict[str, dict] = {
    "玄渊大陆 · 藏经阁夜雨": _book(
        card={"name": "苏霓", "desc": "玄渊宗藏经阁守经人，二十岁上下，左腕缠着一圈旧麻绳。",
              "personality": "克制、寡言，被追问时会先沉默两息再作答。",
              "scene": "夜雨，藏经阁三层，烛火将熄。",
              "speechStyle": "短句，几乎不用语气词，偶尔引经据典。",
              "example": "{{char}}：别碰那卷。\n{{user}}：为什么？\n{{char}}：它不是给你看的。"},
        persona={"name": "我", "desc": "外门弟子，今夜奉命送一盏灯油上来。"},
        rows=[[True, "三条戒律", "", True, "before", 0, 100,
               "玄渊宗三条戒律：不得私阅藏经阁三层，不得在雨夜点灯上楼，不得与守经人交换姓名。"],
              [True, "蚀月录", "三层,蚀月录,卷", False, "after", 0, 100,
               "藏经阁三层只存一卷《蚀月录》，每十年开一次，开卷需掌门亲至。"],
              [True, "木梯第七级", "雨,木梯,楼梯", False, "after", 1, 80,
               "雨夜里，藏经阁的木梯会发出第七级不一样的声响，那是有人上楼的预兆。"],
              [True, "铜锁来历", "铜锁,锁", False, "after", 2, 100,
               "那枚铜锁是十年前开卷时留下的，锁上刻着一个被抹去的姓氏。"]],
        memory=[{"content": "三天前你把一枚铜锁交给苏霓，说是路上捡的。", "keywords": "铜锁,苏霓", "constant": False},
                {"content": "你答应过不在雨夜上三层。", "keywords": "三层,雨", "constant": False}]),
    "雨夜列车 · 七号车厢": _book(
        card={"name": "列车员", "desc": "深夜列车七号车厢的检票员，制服旧但熨得平整。",
              "personality": "礼貌、程序化，遇到异常时先记录再回答。",
              "scene": "凌晨两点，行驶中的绿皮列车，车窗外没有站牌。",
              "speechStyle": "敬语开头，短句，习惯重复车次与时间。",
              "example": "{{char}}：请出示车票。\n{{user}}：我没有票。\n{{char}}：那您是怎么上来的？"},
        persona={"name": "我", "desc": "一名不记得自己何时上车的乘客。"},
        rows=[[True, "列车规则", "", True, "before", 0, 100,
               "本次列车只在午夜停靠一次，且不报站名；无票乘车者不得进入七号车厢之后的车厢。"],
              [True, "时刻表", "时刻表,时间,几点", False, "after", 0, 100,
               "列车时刻表上只有一行字：02:00 之后，请勿核对时间。"],
              [True, "七号车厢", "七号,车厢", False, "after", 1, 100,
               "七号车厢的座位号从 1 开始，但 4 号座位永远空着。"],
              [True, "乘务手册", "手册,规则,检票", False, "after", 2, 70,
               "乘务手册第 12 条：若乘客说不出目的地，记录其座位号并通知列车长。"]],
        memory=[{"content": "你曾在上一站被要求补票，但你身上没有现金。", "keywords": "补票,现金", "constant": False}]),
}


# ---------------------------------------------------------------- studio state

class Studio:
    def __init__(self, books: dict[str, dict] | None = None):
        self.books = copy.deepcopy(books or BOOKS)
        self.active = next(iter(self.books))
        self.history: list[dict] = []

    @property
    def book(self) -> dict:
        return self.books[self.active]

    def switch(self, name: str):
        if name in self.books:
            self.active = name
            self.history = []
        return self.book

    def rows(self) -> list[list]:
        return [e.to_row() for e in self.book["entries"]]

    def memory_rows(self) -> list[list]:
        return [[m.get("enabled", True), m.get("content", ""), m.get("keywords", ""), m.get("constant", False)]
                for m in self.book["memory"]]

    def apply_entries(self, table):
        entries = [entry_from_row(r) for r in _table_rows(table)]
        self.book["entries"] = [e for e in entries if e.content.strip()]
        return self.rows()

    def apply_memory(self, table):
        rows = _table_rows(table)
        self.book["memory"] = [{"enabled": _bool(r[0], True), "content": str(r[1]),
                                "keywords": str(r[2]), "constant": _bool(r[3], False)}
                               for r in rows if str(r[1]).strip()]
        return self.memory_rows()

    def trace(self, text: str) -> dict:
        entries = self.book["entries"]
        hay = text.lower()
        before = [e.title or e.content[:10] for e in entries
                  if e.position == "before" and (e.constant or any(k.lower() in hay for k in e.keywords))]
        after = [e.title or e.content[:10] for e in entries
                 if e.position == "after" and (e.constant or any(k.lower() in hay for k in e.keywords))]
        mems = recall_memory(self.book["memory"], text)
        return {"before": before, "after": after, "memory": mems}

    def export(self, path: str | None = None) -> str:
        payload = {"active": self.active, "books": {
            k: {"card": v["card"], "persona": v["persona"],
                "entries": [e.to_dict() for e in v["entries"]], "memory": v["memory"]}
            for k, v in self.books.items()}}
        path = path or os.path.join(tempfile.gettempdir(), "worldbook_studio_export.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        return path


def _table_rows(table):
    if table is None:
        return []
    if hasattr(table, "values"):
        return [list(r) for r in table.values.tolist()]
    return [list(r) for r in table]


# ---------------------------------------------------------------- chat backend

class MockModel:
    name = "mock"

    def __init__(self, card_name: str):
        self.card_name = card_name

    def reply(self, messages, user_input):
        tags = []
        system = messages[0]["content"]
        if "# 世界设定" in system:
            tags.append("世界设定")
        if "# 近期设定" in system:
            tags.append("近期设定")
        if "# 之前发生的事" in system:
            tags.append("长期记忆")
        return (f"（{self.card_name}停下手里的动作，看了你一眼）"
                f"「{user_input[:16]}……这句话，我记下了。」\n\n"
                f"*烛火晃了一下，她的影子在墙上偏了半寸。*")


def make_chat_fn(studio: Studio, model=None):
    def chat(message, history):
        if not message:
            return history, "", "", ""
        history = list(history or [])
        msgs = build_messages(studio.book["card"], studio.book["persona"], studio.book["entries"],
                              studio.book["memory"], history, message, window=6)
        backend = model or MockModel(studio.book["card"].get("name", "角色"))
        try:
            reply = backend.generate(msgs) if hasattr(backend, "generate") else backend.reply(msgs, message)
        except Exception as exc:  # keep the UI alive
            reply = f"[生成失败] {exc}"
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})
        tr = studio.trace(message)
        trace_md = ("**本轮注入**\n\n"
                    f"- 世界设定（before）：{'、'.join(tr['before']) or '无'}\n"
                    f"- 近期设定（after）：{'、'.join(tr['after']) or '无'}\n"
                    f"- 长期记忆：{len(tr['memory'])} 条\n"
                    f"- system prompt：{len(msgs[0]['content'])} 字符")
        return history, "", msgs[0]["content"], trace_md

    return chat


# ---------------------------------------------------------------- Gradio UI

def _fit(cls, **kwargs):
    """Keep only kwargs this gradio build actually supports (4.x / 5.x / 6.x)."""
    import inspect
    supported = inspect.signature(cls.__init__).parameters
    return {k: v for k, v in kwargs.items() if k in supported}


def build_app(studio: Studio | None = None, model=None):
    import gradio as gr
    studio = studio or Studio()
    chat_fn = make_chat_fn(studio, model)
    Chatbot = lambda **kw: gr.Chatbot(**_fit(gr.Chatbot, **kw))
    Launch = lambda app, **kw: app.launch(**_fit(gr.Blocks.launch, **kw))
    Dataframe = lambda **kw: gr.Dataframe(**_fit(gr.Dataframe, **kw))

    with gr.Blocks(title="Worldbook Studio") as demo:
        gr.Markdown("# Worldbook Studio\n世界书 · 触发 · 前置/后置 · 记忆 · 多书库。完全离线运行。")
        book_dd = gr.Dropdown(choices=list(studio.books), value=studio.active, label="书库")
        with gr.Tab("对话"):
            chatbot = Chatbot(type="messages", height=420, label="对话")
            with gr.Row():
                msg = gr.Textbox(placeholder="说点什么…", scale=5, show_label=False)
                send = gr.Button("发送", variant="primary", scale=1)
            trace_md = gr.Markdown("**本轮注入**：等待输入")
            with gr.Accordion("查看本轮 system prompt", open=False):
                prompt_box = gr.Textbox(lines=16, show_label=False, interactive=False)
            gr.Examples(["雨好像大了，三层那卷书是什么？", "我上次给你的铜锁呢？", "今晚能上三层吗？"], msg)
        with gr.Tab("世界书"):
            worldbook_df = Dataframe(headers=HEADERS,
                                     datatype=["bool", "str", "str", "bool", "str", "number", "number", "str"],
                                     value=studio.rows(), interactive=True, wrap=True, label="条目（改完点应用）")
            with gr.Row():
                apply_btn = gr.Button("应用修改", variant="primary")
                add_btn = gr.Button("新增空行")
                reload_btn = gr.Button("还原当前书库")
            wb_status = gr.Markdown("")
        with gr.Tab("记忆"):
            memory_df = Dataframe(headers=["启用", "内容", "关键词", "常驻"],
                                  datatype=["bool", "str", "str", "bool"],
                                  value=studio.memory_rows(), interactive=True, wrap=True)
            with gr.Row():
                mem_apply = gr.Button("应用记忆", variant="primary")
                mem_add = gr.Button("新增空行")
            mem_status = gr.Markdown("")
        with gr.Tab("角色卡"):
            with gr.Row():
                c_name = gr.Textbox(value=studio.book["card"].get("name", ""), label="名字")
                c_scene = gr.Textbox(value=studio.book["card"].get("scene", ""), label="当前场景")
            c_desc = gr.Textbox(value=studio.book["card"].get("desc", ""), label="角色设定", lines=3)
            c_pers = gr.Textbox(value=studio.book["card"].get("personality", ""), label="性格特点", lines=3)
            c_style = gr.Textbox(value=studio.book["card"].get("speechStyle", ""), label="说话风格", lines=2)
            c_ex = gr.Textbox(value=studio.book["card"].get("example", ""), label="对话示例（可用 {{char}} / {{user}}）", lines=4)
            p_name = gr.Textbox(value=studio.book["persona"].get("name", ""), label="你的名字")
            p_desc = gr.Textbox(value=studio.book["persona"].get("desc", ""), label="你的设定", lines=2)
            card_btn = gr.Button("保存角色卡", variant="primary")
            card_status = gr.Markdown("")
        with gr.Tab("导出"):
            export_btn = gr.Button("导出当前书架 JSON", variant="primary")
            export_file = gr.File(label="下载")
            export_status = gr.Markdown("")

        def on_book(name):
            studio.switch(name)
            b = studio.book
            return (studio.rows(), studio.memory_rows(),
                    b["card"].get("name", ""), b["card"].get("scene", ""), b["card"].get("desc", ""),
                    b["card"].get("personality", ""), b["card"].get("speechStyle", ""), b["card"].get("example", ""),
                    b["persona"].get("name", ""), b["persona"].get("desc", ""), [], "", "**本轮注入**：已切换书库")

        book_dd.change(on_book, book_dd,
                       [worldbook_df, memory_df, c_name, c_scene, c_desc, c_pers, c_style, c_ex, p_name, p_desc,
                        chatbot, prompt_box, trace_md])

        send.click(chat_fn, [msg, chatbot], [chatbot, msg, prompt_box, trace_md])
        msg.submit(chat_fn, [msg, chatbot], [chatbot, msg, prompt_box, trace_md])

        def apply_wb(table):
            rows = studio.apply_entries(table)
            return rows, f"已应用 {len(studio.book['entries'])} 条条目。"

        def add_wb(table):
            rows = _table_rows(table) + [[True, "", "", False, "before", 0, 100, ""]]
            return rows, "已追加一行，填好后点应用。"

        def reset_wb():
            studio.books[studio.active] = copy.deepcopy(BOOKS.get(studio.active, studio.book))
            return studio.rows(), "已还原当前书库。"

        apply_btn.click(apply_wb, worldbook_df, [worldbook_df, wb_status])
        add_btn.click(add_wb, worldbook_df, [worldbook_df, wb_status])
        reload_btn.click(reset_wb, None, [worldbook_df, wb_status])

        def apply_mem(table):
            return studio.apply_memory(table), f"已应用 {len(studio.book['memory'])} 条记忆。"

        def add_mem(table):
            return _table_rows(table) + [[True, "", "", False]], "已追加一行。"

        mem_apply.click(apply_mem, memory_df, [memory_df, mem_status])
        mem_add.click(add_mem, memory_df, [memory_df, mem_status])

        def save_card(name, scene, desc, pers, style, ex, pname, pdesc):
            studio.book["card"].update({"name": name, "scene": scene, "desc": desc,
                                        "personality": pers, "speechStyle": style, "example": ex})
            studio.book["persona"].update({"name": pname, "desc": pdesc})
            return "角色卡已保存，下一轮对话生效。"

        card_btn.click(save_card, [c_name, c_scene, c_desc, c_pers, c_style, c_ex, p_name, p_desc], card_status)

        def do_export():
            path = studio.export(os.path.join("/kaggle/working", "worldbook_studio_export.json")
                                 if os.path.isdir("/kaggle/working") else None)
            return path, f"已导出：{os.path.basename(path)}"

        export_btn.click(do_export, None, [export_file, export_status])

    return demo, studio


if __name__ == "__main__":
    app, _ = build_app()
    app.launch(**_fit(gr.Blocks.launch, inline=False, share=False))
