"""Offline port of the world-book engine core.

No third-party dependencies, no DOM, no network. The two functions that matter
(`build_lore`, `build_system`) are pure and can run inside a Kaggle notebook,
a CLI, or a unit test.

Schema (compatible with `data/books/<book>/worldbooks/*.json`):

    {
      "id": "xuanyuan",
      "name": "玄渊大陆",
      "entries": [
        {"title": "...", "keywords": ["灵气"], "content": "...",
         "constant": false, "enabled": true,
         "position": "before", "depth": 0, "probability": 100}
      ]
    }

`position` decides where the hit is injected:
    before -> in the world-book block, ahead of character description
    after  -> after the character description (closer to the dialogue)
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass
class Entry:
    content: str
    keywords: list[str] = field(default_factory=list)
    constant: bool = False
    enabled: bool = True
    position: str = "before"
    depth: int = 0
    probability: int = 100


def _as_entry(raw: dict) -> Entry:
    return Entry(
        content=str(raw.get("content", "")),
        keywords=[str(k) for k in raw.get("keywords", []) if k],
        constant=bool(raw.get("constant", False)),
        enabled=raw.get("enabled", True) is not False,
        position="after" if raw.get("position") == "after" else "before",
        depth=int(raw.get("depth", 0)),
        probability=int(raw.get("probability", 100)),
    )


def load_worldbook(path: str | Path) -> list[Entry]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [_as_entry(e) for e in data.get("entries", [])]


def _hit(entry: Entry, haystack: str, rng: random.Random | None) -> bool:
    if entry.constant:
        matched = True
    else:
        matched = any(k.lower() in haystack for k in entry.keywords)
    if not matched:
        return False
    if entry.probability >= 100:
        return True
    if entry.probability <= 0:
        return False
    return (rng or random).randrange(100) < entry.probability


def build_lore(
    entries: Iterable[Entry],
    recent_text: str,
    position: str = "before",
    rng: random.Random | None = None,
) -> str:
    """Return the world-book block for one position, ordered by depth then index."""
    haystack = recent_text.lower()
    selected: list[tuple[int, int, str]] = []
    for idx, entry in enumerate(entries):
        if not entry.enabled or entry.position != position:
            continue
        if _hit(entry, haystack, rng):
            selected.append((entry.depth, idx, entry.content))
    selected.sort(key=lambda t: (t[0], t[1]))
    return "\n".join(text for _, _, text in selected if text)


def recall_memory(
    memory: Iterable[dict],
    recent_text: str,
    limit: int = 6,
) -> list[str]:
    haystack = recent_text.lower()
    hits: list[str] = []
    for item in memory:
        if item.get("enabled", True) is False:
            continue
        if item.get("constant"):
            hits.append(str(item.get("content", "")))
            continue
        keys = [k for k in str(item.get("keywords", "")).replace("，", ",").split(",") if len(k) >= 2]
        if any(k.strip().lower() in haystack for k in keys):
            hits.append(str(item.get("content", "")))
        if len(hits) >= limit:
            break
    return [h for h in hits if h][:limit]


def build_system(
    card: dict,
    persona: dict,
    entries: Iterable[Entry],
    memory: Iterable[dict],
    recent_text: str,
    rng: random.Random | None = None,
) -> str:
    name = card.get("name", "角色")
    parts: list[str] = [
        f"你正在与用户进行沉浸式角色扮演。你要扮演的角色是「{name}」，"
        f"全程以{name}的第一人称回应，绝不跳出角色、不以作者或AI视角解释，不提及你是语言模型。\n"
    ]

    lore_before = build_lore(entries, recent_text, "before", rng)
    if lore_before:
        parts.append(f"\n# 世界设定（必须严格遵循，不得与之矛盾）\n{lore_before}\n")

    for label, key in (("角色设定", "desc"), ("性格特点", "personality"),
                       ("当前场景", "scene"), ("说话风格", "speechStyle")):
        value = card.get(key) or (card.get("scenario") if key == "scene" else "")
        if value:
            parts.append(f"\n# {label}\n{value}\n")

    persona_name = persona.get("name") or "我"
    if persona.get("desc") or persona_name:
        parts.append(f"\n# 你面对的人（{persona_name}）\n{persona.get('desc') or persona_name}\n")

    lore_after = build_lore(entries, recent_text, "after", rng)
    if lore_after:
        parts.append(f"\n# 近期设定（与本轮对话直接相关）\n{lore_after}\n")

    memories = recall_memory(memory, recent_text)
    if memories:
        parts.append("\n# 之前发生的事（长期记忆，必须遵循）\n" + "\n".join(f"- {m}" for m in memories) + "\n")

    if card.get("example"):
        example = str(card["example"]).replace("{{char}}", name).replace("{{user}}", persona_name)
        parts.append(f"\n# 对话风格示例\n{example}\n")

    parts.append(
        f"\n# 输出要求\n直接输出{name}的反应。可用 *动作/神态/环境* 描写增强画面感，"
        "台词自然、符合人设与当前情绪；推进剧情，不要重复用户的话，不要罗列要点。"
        "每次回复包含动作描写+对话，篇幅充实，细节丰富。"
    )
    return "".join(parts)


def build_messages(
    card: dict,
    persona: dict,
    entries: Iterable[Entry],
    memory: Iterable[dict],
    history: list[dict],
    user_input: str,
    window: int = 6,
) -> list[dict]:
    recent = "\n".join(m.get("content", "") for m in history[-window:]) + user_input
    system = build_system(card, persona, entries, memory, recent)
    messages = [{"role": "system", "content": system}]
    messages.extend(history[-window:])
    messages.append({"role": "user", "content": user_input})
    return messages


class MockLLM:
    """Deterministic stand-in so the pipeline can be demoed without a model."""

    def __init__(self, name: str) -> None:
        self.name = name

    def reply(self, messages: list[dict], user_input: str) -> str:
        system = messages[0]["content"]
        tags = []
        if "# 世界设定" in system:
            tags.append("world-before")
        if "# 近期设定" in system:
            tags.append("world-after")
        if "# 之前发生的事" in system:
            tags.append("memory")
        return (
            f"（{self.name}抬眼看向你，指尖在桌沿停了一瞬）"
            f"「{user_input[:12]}……我记住了。」"
            f"[injected: {', '.join(tags) or 'none'}]"
        )
