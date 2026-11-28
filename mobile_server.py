# -*- coding: utf-8 -*-
"""
AI 酒馆 · 移动版服务端（AI Tavern Mobile）
零第三方依赖，仅 Python 标准库。

一套代码，两种用法：
  1) 本机(手机离线)模式：本文件 + llama.cpp(llama-server) 都跑在手机上(Termux)
  2) 远程(连接电脑)模式：本文件跑在电脑上，代理电脑的 Ollama，手机扫码/输密码连入

双模型引擎：
  --engine ollama    代理本机 Ollama（默认 http://127.0.0.1:11434）
  --engine llamacpp  代理 llama.cpp 的 OpenAI 兼容接口（默认 http://127.0.0.1:8080）

安全：
  --password 设置访问密码后，所有 /api/* 接口需 Bearer 令牌；手机扫码/输密码即可连接。
  /api/serverinfo 公开（只返回局域网 IP / 端口 / 是否设密码，不含密码本身）。

数据目录与旧版酒馆(server.py)完全兼容：characters/worldbooks/chats/memory/avatars/persona.json
"""
import http.server
import socketserver
import urllib.request
import urllib.parse
import urllib.error
import json
import os
import re
import socket
import time
import uuid
import hmac
import argparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(BASE_DIR, "app")


def parse_args():
    ap = argparse.ArgumentParser(description="AI 酒馆移动版服务端")
    ap.add_argument("--host", default="0.0.0.0", help="监听地址，默认 0.0.0.0(局域网可访问)")
    ap.add_argument("--port", type=int, default=8090, help="监听端口，默认 8090")
    ap.add_argument("--engine", default="ollama", choices=["ollama", "llamacpp"], help="模型引擎")
    ap.add_argument("--model", default="", help="默认模型名(空则由前端从列表选择)")
    ap.add_argument("--data", default=os.path.join(BASE_DIR, "data"), help="数据目录")
    ap.add_argument("--password", default="", help="访问密码(空=不鉴权)")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434", help="Ollama 地址")
    ap.add_argument("--llamacpp-url", default="http://127.0.0.1:8080", help="llama.cpp 地址")
    return ap.parse_args()


ARGS = parse_args()
PORT = ARGS.port
ENGINE = ARGS.engine
PASSWORD = ARGS.password
ENGINE_MODEL = ARGS.model or ("qwen36-35b:iq2" if ENGINE == "ollama" else "")
OLLAMA = ARGS.ollama_url.rstrip("/")
LLAMACPP = ARGS.llamacpp_url.rstrip("/")
DATA = ARGS.data
BOOKS_DIR = os.path.join(DATA, "books")
DEFAULT_BOOK = "默认书库"

os.makedirs(BOOKS_DIR, exist_ok=True)

# ========== 记忆辅助 ==========
def memory_path(char_id, book=DEFAULT_BOOK):
    return os.path.join(book_dir(book), "memory", safe_name(char_id) + ".json")


def load_memory(char_id, book=DEFAULT_BOOK):
    return read_json(memory_path(char_id, book), {"entries": []})


def save_memory(char_id, obj, book=DEFAULT_BOOK):
    write_json_atomic(memory_path(char_id, book), obj)


def query_memory(char_id, keywords_text, max_results=8, book=DEFAULT_BOOK):
    mem = load_memory(char_id, book)
    entries = mem.get("entries", [])
    if not entries:
        return []
    kw = set(re.findall(r'[\u4e00-\u9fa5a-zA-Z]{2,}', keywords_text.lower()))
    scored = []
    for e in entries:
        if e.get("enabled", True) is False:
            continue
        text = (e.get("content", "") + " " + e.get("keywords", "")).lower()
        score = sum(1 for k in kw if k in text)
        if score > 0:
            scored.append((score, e))
    for e in entries:
        if e.get("constant") and e.get("enabled", True) is not False:
            if not any(e2[1].get("id") == e.get("id") for e2 in scored):
                scored.append((999, e))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [e for _, e in scored[:max_results]]


# ========== 通用工具 ==========
def get_lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", str(name)).strip().strip(".")
    return name[:60] or "untitled"


# ========== 书籍管理 ==========
def book_dir(book_name):
    """返回某本书的数据目录。"""
    return os.path.join(BOOKS_DIR, safe_name(book_name or DEFAULT_BOOK))

def ensure_book(book_name):
    """确保某本书的子目录存在。"""
    bd = book_dir(book_name)
    for sub in ("characters", "worldbooks", "chats", "avatars", "memory"):
        os.makedirs(os.path.join(bd, sub), exist_ok=True)
    return bd

def list_books():
    """列出所有书籍。"""
    books = []
    if os.path.isdir(BOOKS_DIR):
        for name in os.listdir(BOOKS_DIR):
            fp = os.path.join(BOOKS_DIR, name)
            if os.path.isdir(fp):
                meta = read_json(os.path.join(fp, "_meta.json"), {})
                books.append({
                    "name": meta.get("name", name),
                    "id": name,
                    "desc": meta.get("desc", ""),
                    "createdAt": meta.get("createdAt", 0),
                    "charCount": len([f for f in os.listdir(os.path.join(fp, "characters")) if f.endswith(".json")]) if os.path.isdir(os.path.join(fp, "characters")) else 0,
                })
    books.sort(key=lambda x: x.get("createdAt", 0))
    return books

def create_book(name, desc=""):
    """创建新书。"""
    bd = ensure_book(name)
    meta = {"name": name, "desc": desc, "createdAt": time.time()}
    write_json_atomic(os.path.join(bd, "_meta.json"), meta)
    return meta

def delete_book(name):
    """删除整本书（含所有数据）。"""
    bd = book_dir(name)
    if os.path.isdir(bd) and safe_name(name) != safe_name(DEFAULT_BOOK):
        import shutil
        shutil.rmtree(bd, ignore_errors=True)
        return True
    return False

# 初始化默认书库
ensure_book(DEFAULT_BOOK)
if not os.path.isfile(os.path.join(book_dir(DEFAULT_BOOK), "_meta.json")):
    write_json_atomic(os.path.join(book_dir(DEFAULT_BOOK), "_meta.json"),
                      {"name": DEFAULT_BOOK, "desc": "默认书库", "createdAt": time.time()})


def path_of(kind, fname, book=DEFAULT_BOOK):
    return os.path.join(book_dir(book), kind, fname)


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:  # utf-8-sig 兼容带 BOM 的文件
            return json.load(f)
    except Exception:
        return default


def write_json_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def list_dir_json(kind, book=DEFAULT_BOOK):
    out = []
    d = os.path.join(book_dir(book), kind)
    if not os.path.isdir(d):
        return out
    for fn in os.listdir(d):
        if fn.endswith(".json") and not fn.startswith("_"):
            obj = read_json(os.path.join(d, fn))
            if obj is not None:
                out.append(obj)
    out.sort(key=lambda x: x.get("updatedAt", 0), reverse=True)
    return out


# ========== 模型引擎适配 ==========
def _llm_complete_text(prompt, model, max_tokens=400):
    """非流式补全，用于记忆摘要。"""
    if ENGINE == "ollama":
        body = json.dumps({"model": model or ENGINE_MODEL, "stream": False, "think": False,
                           "prompt": prompt,
                           "options": {"num_predict": max_tokens, "temperature": 0.3}}).encode("utf-8")
        req = urllib.request.Request(OLLAMA + "/api/generate", data=body,
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8")).get("response", "").strip()
    else:
        # 用 /v1/chat/completions（chat 格式），兼容 llama.cpp 和 MLLM 等 OpenAI 兼容服务
        body = json.dumps({"model": model or ENGINE_MODEL,
                           "messages": [{"role": "user", "content": prompt}],
                           "max_tokens": max_tokens, "temperature": 0.3,
                           "stream": False}).encode("utf-8")
        req = urllib.request.Request(LLAMACPP + "/v1/chat/completions", data=body,
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read().decode("utf-8"))
        return (d.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---------- 基础响应 ----------
    def _bytes(self, code, ctype, body, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra:
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code=200):
        self._bytes(code, "application/json; charset=utf-8",
                    json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body_json(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _query(self):
        return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

    def _authed(self):
        if not PASSWORD:
            return True
        q = self._query()
        tok = (q.get("token") or [""])[0]
        if not tok:
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                tok = auth[7:].strip()
        return bool(tok) and hmac.compare_digest(tok, PASSWORD)

    def _book(self):
        """从请求中提取当前书籍名（query参数优先，其次body）。"""
        q = self._query()
        b = (q.get("book") or [""])[0]
        if b:
            return urllib.parse.unquote(b)
        # 尝试从body中获取
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length and length < 65536:
                raw = self.rfile.read(length)
                self._cached_body = raw
                obj = json.loads(raw.decode("utf-8"))
                if isinstance(obj, dict) and obj.get("book"):
                    return obj["book"]
        except Exception:
            pass
        return DEFAULT_BOOK

    # ---------- 静态资源 ----------
    STATIC = {
        "/": ("index.html", "text/html; charset=utf-8"),
        "/index.html": ("index.html", "text/html; charset=utf-8"),
        "/manifest.json": ("manifest.json", "application/manifest+json; charset=utf-8"),
        "/sw.js": ("sw.js", "application/javascript; charset=utf-8"),
        "/icon.svg": ("icon.svg", "image/svg+xml"),
        "/vendor/qrcode.js": (os.path.join("vendor", "qrcode.js"),
                              "application/javascript; charset=utf-8"),
    }

    def _serve_static(self, path):
        if path in self.STATIC:
            rel, ctype = self.STATIC[path]
            fp = os.path.join(APP_DIR, rel)
            try:
                with open(fp, "rb") as f:
                    self._bytes(200, ctype, f.read())
                return True
            except FileNotFoundError:
                return False
        return False

    # ---------- 模型端点 ----------
    def _tags(self):
        if ENGINE == "ollama":
            self._proxy_get(OLLAMA + "/api/tags")
        else:
            try:
                with urllib.request.urlopen(LLAMACPP + "/v1/models", timeout=15) as r:
                    d = json.loads(r.read().decode("utf-8"))
                models = [{"name": m.get("id", "model")} for m in d.get("data", [])]
                self._json({"models": models})
            except Exception as e:
                self._json({"error": "llama.cpp 未连接: %s" % e}, 502)

    def _ps(self):
        if ENGINE == "ollama":
            self._proxy_get(OLLAMA + "/api/ps")
        else:
            try:
                with urllib.request.urlopen(LLAMACPP + "/v1/models", timeout=15) as r:
                    d = json.loads(r.read().decode("utf-8"))
                models = [{"name": m.get("id", "model")} for m in d.get("data", [])]
                self._json({"models": models})
            except Exception:
                self._json({"models": []})

    def _proxy_get(self, up):
        try:
            with urllib.request.urlopen(up, timeout=15) as r:
                self._bytes(200, "application/json; charset=utf-8", r.read())
        except Exception as e:
            self._json({"error": "模型服务未连接: %s" % e}, 502)

    # ---------- GET ----------
    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/api/") and path != "/api/serverinfo" and not self._authed():
            self._json({"error": "需要访问密码"}, 401)
            return
        if path in self.STATIC:
            if self._serve_static(path):
                return
            self._bytes(404, "text/plain; charset=utf-8", b"not found")
            return
        book = self._book()
        if path == "/api/serverinfo":
            self._json({"lan_ip": get_lan_ip(), "port": PORT,
                        "password_set": bool(PASSWORD), "engine": ENGINE,
                        "default_book": DEFAULT_BOOK})
        elif path == "/api/books":
            self._json({"items": list_books(), "current": book})
        elif path == "/api/tags":
            self._tags()
        elif path == "/api/ps":
            self._ps()
        elif path == "/api/characters":
            self._json({"items": list_dir_json("characters", book), "book": book})
        elif path == "/api/worldbooks":
            self._json({"items": list_dir_json("worldbooks", book), "book": book})
        elif path == "/api/chats":
            q = self._query()
            cid = (q.get("char") or [""])[0]
            cid = urllib.parse.unquote(cid)
            folder = path_of("chats", safe_name(cid), book)
            items = []
            if cid and os.path.isdir(folder):
                for fn in os.listdir(folder):
                    if fn.endswith(".json"):
                        o = read_json(os.path.join(folder, fn))
                        if o is not None:
                            items.append({"id": o.get("id"), "title": o.get("title"),
                                          "updatedAt": o.get("updatedAt", 0)})
                items.sort(key=lambda x: x.get("updatedAt", 0), reverse=True)
            self._json({"items": items, "book": book})
        elif path == "/api/chat_load":
            q = self._query()
            cid = urllib.parse.unquote((q.get("char") or [""])[0])
            hid = urllib.parse.unquote((q.get("id") or [""])[0])
            fp = os.path.join(path_of("chats", safe_name(cid), book), safe_name(hid) + ".json")
            obj = read_json(fp)
            self._json(obj if obj is not None else {"error": "not found"}, 200 if obj else 404)
        elif path == "/api/persona":
            # 每本书独立的人设
            fp = os.path.join(book_dir(book), "persona.json")
            self._json(read_json(fp, {"name": "我", "desc": ""}))
        elif path == "/api/memory/list":
            q = self._query()
            cid = urllib.parse.unquote((q.get("char") or [""])[0])
            mem = load_memory(cid, book)
            self._json({"items": mem.get("entries", []), "book": book})
        elif path.startswith("/avatar/"):
            fn = path.split("/avatar/", 1)[-1]
            fp = os.path.join(book_dir(book), "avatars", safe_name(fn))
            if os.path.isfile(fp):
                ext = fn.lower().rsplit(".", 1)[-1]
                ctype = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                         "gif": "image/gif", "webp": "image/webp", "svg": "image/svg+xml"}.get(ext, "application/octet-stream")
                with open(fp, "rb") as f:
                    self._bytes(200, ctype, f.read())
            else:
                self._bytes(404, "text/plain", b"no avatar")
        else:
            self._bytes(404, "text/plain; charset=utf-8", b"not found")

    # ---------- POST ----------
    def do_POST(self):
        path = self.path.split("?")[0]
        if path.startswith("/api/") and not self._authed():
            self._json({"error": "需要访问密码"}, 401)
            return
        if path == "/api/chat":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length) if length else b"{}"
            if ENGINE == "ollama":
                self._stream_ollama_chat(body)
            else:
                self._stream_llamacpp_chat(body)
            return
        data = self._body_json()
        # 从body或query参数中获取book，不要调用_book()（会重复读取body导致阻塞）
        book = data.get("book") or ""
        if not book:
            q = self._query()
            book = urllib.parse.unquote((q.get("book") or [""])[0]) or DEFAULT_BOOK

        if path == "/api/books/create":
            name = data.get("name", "").strip()
            if not name:
                self._json({"ok": False, "error": "书名不能为空"}, 400)
                return
            if os.path.isdir(book_dir(name)):
                self._json({"ok": False, "error": "书库已存在"}, 400)
                return
            meta = create_book(name, data.get("desc", ""))
            self._json({"ok": True, "name": meta["name"]})
        elif path == "/api/books/delete":
            name = data.get("name", "")
            ok = delete_book(name)
            self._json({"ok": ok})
        elif path == "/api/books/update":
            name = data.get("name", "").strip()
            if not name:
                self._json({"ok": False, "error": "书名不能为空"}, 400)
                return
            bd = ensure_book(name)
            meta = read_json(os.path.join(bd, "_meta.json"), {"name": name})
            if data.get("desc") is not None: meta["desc"] = data["desc"]
            if data.get("worldview") is not None: meta["worldview"] = data["worldview"]
            if data.get("newName"):
                new_name = data["newName"].strip()
                if new_name and new_name != name:
                    new_bd = os.path.join(BOOKS_DIR, safe_name(new_name))
                    if os.path.isdir(new_bd):
                        self._json({"ok": False, "error": "新书名已存在"}, 400)
                        return
                    import shutil
                    shutil.move(bd, new_bd)
                    bd = new_bd
                    meta["name"] = new_name
                    name = new_name
            meta["updatedAt"] = time.time()
            write_json_atomic(os.path.join(bd, "_meta.json"), meta)
            self._json({"ok": True, "name": name})
        elif path == "/api/expand/worldview":
            self._expand_worldview(data, book)
        elif path == "/api/expand/character":
            self._expand_character(data, book)
        elif path == "/api/character/save":
            cid = data.get("id") or (safe_name(data.get("name", "")) + "_" + uuid.uuid4().hex[:6])
            data["id"] = cid
            data["updatedAt"] = time.time()
            write_json_atomic(path_of("characters", safe_name(cid) + ".json", book), data)
            self._json({"ok": True, "id": cid, "book": book})
        elif path == "/api/character/delete":
            fp = path_of("characters", safe_name(data.get("id", "")) + ".json", book)
            if os.path.isfile(fp):
                os.remove(fp)
            self._json({"ok": True})
        elif path == "/api/worldbook/save":
            wid = data.get("id") or (safe_name(data.get("name", "")) + "_" + uuid.uuid4().hex[:6])
            data["id"] = wid
            data["updatedAt"] = time.time()
            write_json_atomic(path_of("worldbooks", safe_name(wid) + ".json", book), data)
            self._json({"ok": True, "id": wid, "book": book})
        elif path == "/api/worldbook/delete":
            fp = path_of("worldbooks", safe_name(data.get("id", "")) + ".json", book)
            if os.path.isfile(fp):
                os.remove(fp)
            self._json({"ok": True})
        elif path == "/api/chat/save":
            cid = data.get("charId", "")
            hid = data.get("id") or uuid.uuid4().hex[:10]
            obj = {"id": hid, "charId": cid, "title": data.get("title", "新对话"),
                   "messages": data.get("messages", []), "updatedAt": time.time(),
                   "createdAt": data.get("createdAt", time.time())}
            folder = path_of("chats", safe_name(cid), book)
            os.makedirs(folder, exist_ok=True)
            write_json_atomic(os.path.join(folder, safe_name(hid) + ".json"), obj)
            self._json({"ok": True, "id": hid, "book": book})
        elif path == "/api/chat/delete":
            cid = data.get("charId", "")
            hid = data.get("id", "")
            fp = os.path.join(path_of("chats", safe_name(cid), book), safe_name(hid) + ".json")
            if os.path.isfile(fp):
                os.remove(fp)
            self._json({"ok": True})
        elif path == "/api/persona":
            fp = os.path.join(book_dir(book), "persona.json")
            write_json_atomic(fp, data)
            self._json({"ok": True})
        elif path == "/api/memory/save":
            cid = data.get("charId", "")
            mem = load_memory(cid, book)
            entries = mem.get("entries", [])
            entry = data.get("entry", {})
            if not entry.get("id"):
                entry["id"] = uuid.uuid4().hex[:10]
            entry["updatedAt"] = time.time()
            existing = next((i for i, e in enumerate(entries) if e.get("id") == entry["id"]), -1)
            if existing >= 0:
                entries[existing] = entry
            else:
                entries.append(entry)
            mem["entries"] = entries
            save_memory(cid, mem, book)
            self._json({"ok": True, "id": entry["id"], "count": len(entries)})
        elif path == "/api/memory/query":
            results = query_memory(data.get("charId", ""), data.get("text", ""), data.get("max", 8), book)
            self._json({"items": results})
        elif path == "/api/memory/delete":
            cid = data.get("charId", "")
            mid = data.get("id", "")
            mem = load_memory(cid, book)
            mem["entries"] = [e for e in mem.get("entries", []) if e.get("id") != mid]
            save_memory(cid, mem, book)
            self._json({"ok": True})
        elif path == "/api/memory/summarize":
            self._summarize(data, book)
        elif path == "/api/upload_avatar":
            self._upload_avatar(data, book)
        else:
            self._bytes(404, "text/plain; charset=utf-8", b"not found")

    # ---------- 摘要 ----------
    def _summarize(self, data, book=DEFAULT_BOOK):
        cid = data.get("charId", "")
        messages = data.get("messages", [])
        model = data.get("model", ENGINE_MODEL)
        if not messages:
            self._json({"ok": False, "error": "无消息可摘要"}, 400)
            return
        summary_prompt = ("请用中文简要总结以下对话中的关键信息（人物关系、重要事件、地点、物品、秘密、承诺等）。"
                          "每条用'关键词: 内容'格式，不超过300字。\n\n")
        for m in messages[-20:]:
            role = "用户" if m.get("role") == "user" else "角色"
            summary_prompt += f"{role}: {m.get('content','')[:200]}\n"
        try:
            summary_text = _llm_complete_text(summary_prompt, model, 400)
            if not summary_text:
                self._json({"ok": False, "error": "摘要为空"}, 502)
                return
            mem = load_memory(cid, book)
            entry = {"id": uuid.uuid4().hex[:10], "type": "summary",
                     "keywords": "摘要,剧情,重要事件", "content": summary_text,
                     "constant": False, "enabled": True,
                     "createdAt": time.time(), "updatedAt": time.time()}
            mem.setdefault("entries", []).append(entry)
            save_memory(cid, mem, book)
            self._json({"ok": True, "summary": summary_text, "id": entry["id"]})
        except Exception as e:
            self._json({"ok": False, "error": "摘要失败: %s" % e}, 502)

    # ---------- 头像 ----------
    def _upload_avatar(self, data, book=DEFAULT_BOOK):
        import base64
        name = safe_name(data.get("name", uuid.uuid4().hex[:8]))
        durl = data.get("dataUrl", "")
        m = re.match(r"data:image/(\w+);base64,(.*)", durl, re.S)
        if not m:
            self._json({"ok": False, "error": "bad image"}, 400)
            return
        ext, b64 = m.group(1).lower().replace("jpeg", "jpg"), m.group(2)
        raw = base64.b64decode(b64)
        if len(raw) > 4 * 1024 * 1024:
            self._json({"ok": False, "error": "图片过大(>4MB)"}, 400)
            return
        fn = name + "." + ext
        av_dir = os.path.join(book_dir(book), "avatars")
        os.makedirs(av_dir, exist_ok=True)
        with open(os.path.join(av_dir, fn), "wb") as f:
            f.write(raw)
        self._json({"ok": True, "url": "/avatar/" + fn + "?book=" + urllib.parse.quote(book)})

    # ---------- AI扩增：世界观 ----------
    def _expand_worldview(self, data, book):
        direction = (data.get("direction") or "").strip()
        count = int(data.get("count", 3))
        model = data.get("model", ENGINE_MODEL)
        if not direction:
            self._json({"ok": False, "error": "请输入世界观方向"}, 400)
            return
        # 获取书库已有世界观作为参考
        bd = book_dir(book)
        meta = read_json(os.path.join(bd, "_meta.json"), {})
        existing_wb = ""
        wb_files = [f for f in os.listdir(os.path.join(bd, "worldbooks")) if f.endswith(".json")] if os.path.isdir(os.path.join(bd, "worldbooks")) else []
        for wf in wb_files[:3]:
            wb = read_json(os.path.join(bd, "worldbooks", wf), {})
            if wb.get("entries"):
                for e in wb["entries"][:5]:
                    existing_wb += "- %s: %s\n" % (e.get("title") or e.get("key", ""), e.get("content", "")[:100])
        prompt = f"""你是一个世界观设定专家。请为「{book}」这本书扩增{count}条世界观设定。

书库方向：{direction}
书库简介：{meta.get('desc', '')}
已有世界观参考：
{existing_wb if existing_wb else '（暂无）'}

要求：
1. 每条设定包含一个关键词（2-6字）和详细内容（50-150字）
2. 内容要具体、有画面感，避免空泛
3. 可以涉及：地理、势力、种族、修炼体系、历史事件、禁忌规则、经济货币、职业、重要地点等
4. 不要与已有设定重复
5. 严格按JSON格式返回，不要输出其他内容

返回格式：
{{"entries":[{{"key":"关键词","content":"详细内容","constant":false}}]}}"""
        try:
            result_text = _llm_complete_text(prompt, model, 1500)
            # 解析JSON
            result_text = result_text.strip()
            if result_text.startswith("```"):
                result_text = result_text.strip("`")
                if result_text.lower().startswith("json"):
                    result_text = result_text[4:]
            # 找到第一个{和最后一个}
            start = result_text.find("{")
            end = result_text.rfind("}")
            if start >= 0 and end > start:
                result_text = result_text[start:end+1]
            result = json.loads(result_text)
            raw_entries = result.get("entries", [])
            # 归一化：AI 返回的是 key/content，转成标准世界书条目的 title/keywords/content/constant/enabled
            entries = []
            for e in raw_entries:
                key = str(e.get("key") or e.get("title") or "").strip()
                content = str(e.get("content") or "").strip()
                if not content:
                    continue
                kws = [k.strip() for k in re.split(r'[,，、]', key) if k.strip()]
                entries.append({
                    "key": key, "title": key, "keywords": kws,
                    "content": content,
                    "constant": bool(e.get("constant", False)),
                    "enabled": True
                })
            if not entries:
                self._json({"ok": False, "error": "生成结果为空", "raw": result_text[:500]}, 502)
                return
            # 保存到世界书
            wid = "expand_" + uuid.uuid4().hex[:8]
            wb_obj = {
                "id": wid,
                "name": "AI扩增-" + direction[:10],
                "entries": entries[:count],
                "updatedAt": time.time(),
                "createdAt": time.time()
            }
            write_json_atomic(path_of("worldbooks", wid + ".json", book), wb_obj)
            self._json({"ok": True, "count": len(entries[:count]), "entries": entries[:count], "worldbook_id": wid})
        except json.JSONDecodeError as e:
            self._json({"ok": False, "error": "JSON解析失败: %s" % e, "raw": result_text[:500] if 'result_text' in dir() else ""}, 502)
        except Exception as e:
            self._json({"ok": False, "error": "扩增失败: %s" % e}, 502)

    # ---------- AI扩增：角色 ----------
    def _expand_character(self, data, book):
        direction = (data.get("direction") or "").strip()
        count = int(data.get("count", 2))
        model = data.get("model", ENGINE_MODEL)
        if not direction:
            self._json({"ok": False, "error": "请输入角色方向"}, 400)
            return
        bd = book_dir(book)
        meta = read_json(os.path.join(bd, "_meta.json"), {})
        prompt = f"""你是一个角色设定专家。请为「{book}」这本书设计{count}个角色。

角色方向：{direction}
书库简介：{meta.get('desc', '')}

要求：
1. 每个角色包含：name（名字）、desc（详细描述，100-200字，包括外貌、性格、背景）、personality（性格特点）、scenario（常见场景）、speechStyle（说话风格）
2. 角色要有立体感，避免脸谱化
3. 名字要符合世界观
4. 严格按JSON格式返回，不要输出其他内容

返回格式：
{{"characters":[{{"name":"角色名","desc":"详细描述","personality":"性格","scenario":"场景","speechStyle":"说话风格"}}]}}"""
        try:
            result_text = _llm_complete_text(prompt, model, 1500)
            result_text = result_text.strip()
            if result_text.startswith("```"):
                result_text = result_text.strip("`")
                if result_text.lower().startswith("json"):
                    result_text = result_text[4:]
            start = result_text.find("{")
            end = result_text.rfind("}")
            if start >= 0 and end > start:
                result_text = result_text[start:end+1]
            result = json.loads(result_text)
            characters = result.get("characters", [])
            if not characters:
                self._json({"ok": False, "error": "生成结果为空", "raw": result_text[:500]}, 502)
                return
            saved = []
            for c in characters[:count]:
                cid = safe_name(c.get("name", "")) + "_" + uuid.uuid4().hex[:6]
                c["id"] = cid
                c["updatedAt"] = time.time()
                c["createdAt"] = time.time()
                c["avatar"] = ""
                write_json_atomic(path_of("characters", cid + ".json", book), c)
                saved.append({"id": cid, "name": c.get("name", "")})
            self._json({"ok": True, "count": len(saved), "characters": saved})
        except json.JSONDecodeError as e:
            self._json({"ok": False, "error": "JSON解析失败: %s" % e, "raw": result_text[:500] if 'result_text' in dir() else ""}, 502)
        except Exception as e:
            self._json({"ok": False, "error": "扩增失败: %s" % e}, 502)

    # ---------- 流式对话：Ollama ----------
    def _open_ollama_stream(self, body, max_retry=3):
        """连接 Ollama /api/chat，对 IQ2 低量化偶发的 peg-native 500 自动重试。
        返回已建立的 upstream response（HTTP 200）。"""
        # 兜底注入 think=False（关闭 Qwen3 思考链），并补全必要字段
        try:
            payload = json.loads(body.decode("utf-8"))
        except Exception:
            payload = {}
        payload["think"] = False
        payload.setdefault("stream", True)
        opts = payload.get("options") or {}
        # 互动小说正文需要足够长度，兜底 1024
        if not opts.get("num_predict"):
            opts["num_predict"] = 1024
        payload["options"] = opts
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        last_err = ""
        for attempt in range(max_retry):
            req = urllib.request.Request(OLLAMA + "/api/chat", data=data,
                                         headers={"Content-Type": "application/json"}, method="POST")
            try:
                return urllib.request.urlopen(req, timeout=None)
            except urllib.error.HTTPError as e:
                last_err = e.read().decode("utf-8", "replace")
                # 仅对模型偶发的格式/服务端错误重试
                if e.code == 500 and ("peg-native" in last_err or "format" in last_err or "server_error" in last_err) and attempt < max_retry - 1:
                    time.sleep(1.2)
                    continue
                raise
            except Exception:
                raise
        raise urllib.error.URLError(last_err or "连接 Ollama 失败")

    def _stream_ollama_chat(self, body):
        try:
            upstream = self._open_ollama_stream(body)  # 先连接，失败回 502
        except urllib.error.HTTPError as e:
            self._json({"error": "模型错误: %s" % e.read().decode('utf-8', 'replace')}, 502)
            return
        except Exception as e:
            self._json({"error": "Ollama 未连接: %s" % e}, 502)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        emitted = 0
        try:
            with upstream as resp:
                buf = b""
                while True:
                    line = resp.readline()
                    if not line:
                        break
                    s = line.decode("utf-8", "replace").strip()
                    if not s:
                        continue
                    # 逐行解析 Ollama NDJSON，过滤掉思考(thinking)块，只转发正文 content
                    try:
                        obj = json.loads(s)
                    except Exception:
                        # 非 JSON（理论上不会有），原样透传
                        self.wfile.write(line); self.wfile.flush(); continue
                    msg = obj.get("message") or {}
                    content = msg.get("content")
                    thinking = msg.get("thinking")
                    if obj.get("done"):
                        # 结束行：清理 message，只保留统计，转发
                        obj.pop("message", None)
                        out = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
                        self.wfile.write(out); self.wfile.flush(); continue
                    # 只有思考、没有正文 -> 丢弃，不转发给前端
                    if not content:
                        continue
                    # 转发纯正文块（去掉 thinking 字段）
                    fwd = {"message": {"role": "assistant", "content": content}}
                    if obj.get("created_at"):
                        fwd["created_at"] = obj["created_at"]
                    self.wfile.write((json.dumps(fwd, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
                    emitted += 1
                # 若一个正文块都没发出，补一个结束标记，避免前端一直转圈
                if emitted == 0:
                    self.wfile.write((json.dumps({"done": True, "done_reason": "stop", "empty": True}, ensure_ascii=False) + "\n").encode("utf-8"))
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            err = (json.dumps({"error": "生成中断: %s" % e}, ensure_ascii=False) + "\n").encode("utf-8")
            try:
                self.wfile.write(err)
                self.wfile.flush()
            except Exception:
                pass

    # ---------- 流式对话：llama.cpp ----------
    def _stream_llamacpp_chat(self, raw_body):
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except Exception:
            body = {}
        opts = body.get("options") or {}
        llm = {
            "model": body.get("model") or ENGINE_MODEL,
            "messages": [{"role": m.get("role"), "content": m.get("content", "")}
                         for m in body.get("messages", [])],
            "stream": True,
            "temperature": opts.get("temperature", 0.9),
            "top_p": opts.get("top_p", 0.9),
            "max_tokens": opts.get("num_predict", 2048),
        }
        req = urllib.request.Request(LLAMACPP + "/v1/chat/completions",
                                     data=json.dumps(llm).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            upstream = urllib.request.urlopen(req, timeout=None)
        except urllib.error.HTTPError as e:
            self._json({"error": "模型错误: %s" % e.read().decode('utf-8', 'replace')}, 502)
            return
        except Exception as e:
            self._json({"error": "llama.cpp 未连接: %s" % e}, 502)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            with upstream as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        continue
                    try:
                        obj = json.loads(data)
                    except Exception:
                        continue
                    choices = obj.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    finish = choices[0].get("finish_reason")
                    out = {}
                    reasoning = delta.get("reasoning_content") or delta.get("reasoning") or delta.get("thinking")
                    content = delta.get("content")
                    if reasoning:
                        out["message"] = {"thinking": reasoning}
                    if content:
                        out.setdefault("message", {})
                        out["message"]["content"] = content
                    if finish:
                        out["done"] = True
                        out["done_reason"] = "length" if finish == "length" else "stop"
                        if "usage" in obj:
                            out["eval_count"] = obj["usage"].get("completion_tokens", 0)
                    if out:
                        self.wfile.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))
                        self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            err = (json.dumps({"error": "生成中断: %s" % e}, ensure_ascii=False) + "\n").encode("utf-8")
            try:
                self.wfile.write(err)
                self.wfile.flush()
            except Exception:
                pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    lan = get_lan_ip()
    srv = ThreadingHTTPServer((ARGS.host, PORT), Handler)
    print("=" * 60)
    print("  AI 酒馆 · 移动版服务端")
    print("=" * 60)
    print("  引擎      : %s" % ENGINE)
    print("  数据目录  : %s" % DATA)
    print("  访问密码  : %s" % ("已设置" if PASSWORD else "未设置(局域网开放)"))
    print("  本机访问  : http://127.0.0.1:%d" % PORT)
    print("  手机访问  : http://%s:%d" % (lan, PORT))
    if PASSWORD:
        print("  扫码连接  : http://%s:%d/?token=%s" % (lan, PORT, PASSWORD))
    print("  Ctrl+C 停止")
    print("=" * 60)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
