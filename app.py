#!/usr/bin/env python3
"""AI 地下城主：纯标准库 HTTP 服务 + llama.cpp 本地推理。

启动：
    python app.py --model models/qwen3-4b-instruct-2507-q4_k_m.gguf

然后浏览器打开 http://127.0.0.1:8080/ 。

设计取舍：
- 只依赖 llama-cpp-python 一个第三方包；HTTP 用标准库。
- 默认只监听 127.0.0.1。这是没有鉴权、没有限流的演示服务，
  不要直接暴露到公网。
- 对话记录默认不写库。设置 TEXTRPG_DSN 后才写；是否同时存 IP
  由 TEXTRPG_STORE_IP=1 单独控制。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SYSTEM_PROMPT = (
    "你是一位文字角色扮演游戏的地下城主(DM)，正在带领玩家进行一场奇幻冒险。"
    "规则：\n"
    "1) 用第二人称'你'生动地描述玩家所处的环境、遭遇与结果；\n"
    "2) 每次回应控制在 3-5 句话，保持剧情张力与画面感；\n"
    "3) 根据玩家的动作合理推进世界，包含适度的挑战、谜题与惊喜；\n"
    "4) 当遇到危险或关键行动时，描述一次'检定'（例如'你尝试撬锁，需要一次敏捷检定——"
    "骰子落下，结果勉强成功'）并给出结果；\n"
    "5) 绝不替玩家做决定，只描述世界如何回应玩家的行动；\n"
    "6) 用中文回答，语气像一位沉稳的讲述者。"
)

DEFAULT_MODEL = os.environ.get(
    "TEXTRPG_MODEL", os.path.join("models", "qwen3-4b-instruct-2507-q4_k_m.gguf"))


class Game:
    """一个进程内只保留单条会话历史，够玩具用。"""

    def __init__(self, model_path: str, n_ctx: int = 2048, n_threads: int = 4):
        from llama_cpp import Llama

        print("loading model ...", file=sys.stderr)
        self.llama = Llama(
            model_path=model_path,
            n_ctx=n_ctx,
            n_threads=n_threads,
            n_gpu_layers=0,
            verbose=False,
        )
        print("model loaded", file=sys.stderr)
        self.lock = threading.RLock()
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def new_game(self) -> str:
        with self.lock:
            self.history = [{"role": "system", "content": SYSTEM_PROMPT}]
            prompt = ("请为这场冒险生成一段开场描述（4-5 句），给玩家一个引人入胜的起点，"
                      "例如：玩家从何处醒来或出发，眼前能看到什么，空气中弥漫着什么气息。")
            try:
                r = self.llama.create_chat_completion(
                    messages=self.history + [{"role": "user", "content": prompt}],
                    temperature=0.9,
                    top_p=0.9,
                    max_tokens=320,
                    repeat_penalty=1.1,
                )
                opening = r["choices"][0]["message"]["content"].strip()
            except Exception as ex:  # noqa: BLE001
                opening = "（系统：开场生成失败，请重试）" + str(ex)
            self.history.append({"role": "assistant", "content": opening})
            return opening

    def reply(self, action: str) -> str:
        """整段生成并返回，便于读屏一次性朗读。"""
        with self.lock:
            action = (action or "").strip()
            if not action:
                return "（你似乎犹豫着，什么也没做……）"
            self.history.append({"role": "user", "content": "玩家行动：" + action})
            msgs = self.history[:1] + self.history[1:][-12:]
            try:
                r = self.llama.create_chat_completion(
                    messages=msgs,
                    temperature=0.8,
                    top_p=0.9,
                    max_tokens=300,
                    repeat_penalty=1.1,
                    stop=["玩家行动：", "玩家：", "\n玩家"],
                )
                text = r["choices"][0]["message"]["content"].strip()
                self.history.append({"role": "assistant", "content": text})
                return text
            except Exception as ex:  # noqa: BLE001
                return "（系统：生成出错：" + str(ex) + "）"


def save_turn(kind: str, action: str, response: str, ip: str | None, enabled: bool) -> None:
    """把一轮对话写进 PostgreSQL；默认关闭，失败只记日志。"""
    dsn = os.environ.get("TEXTRPG_DSN", "")
    if not enabled or not dsn:
        return
    store_ip = os.environ.get("TEXTRPG_STORE_IP") == "1"
    try:
        import psycopg2

        conn = psycopg2.connect(dsn, connect_timeout=3)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO conversations(ip, kind, action, response) VALUES (%s,%s,%s,%s)",
                    (ip if store_ip else None, kind, action, response),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as ex:  # noqa: BLE001
        sys.stderr.write("DB_SAVE_FAIL: %s\n" % ex)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else body.encode("utf-8"))

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            try:
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), "rb") as f:
                    self._send(200, f.read(), "text/html; charset=utf-8")
            except OSError:
                self._send(500, "index.html not found")
        elif self.path == "/favicon.ico":
            self._send(204, b"")
        else:
            host = html.escape(self.headers.get("Host", "127.0.0.1:8080"))
            page = (
                "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
                "<title>AI 地下城</title></head><body "
                "style='font-family:sans-serif;background:#161310;color:#e9dcc0;padding:40px;line-height:1.7'>"
                "<h2>⚔ AI 地下城 · 文字冒险</h2>"
                "<p>这是后端 API 服务，不能通过在地址栏直接输入来访问。</p>"
                "<p>请用浏览器打开首页开始游戏："
                "<a style='color:#c8913f' href='http://" + host + "/'>http://" + host + "/</a></p>"
                "</body></html>"
            )
            self._send(200, page, "text/html; charset=utf-8")

    def do_POST(self) -> None:
        game = self.server.game  # type: ignore[attr-defined]
        no_db = self.server.no_db  # type: ignore[attr-defined]
        ip = self.client_address[0]
        if self.path == "/api/new":
            opening = game.new_game()
            save_turn("opening", "", opening, ip, not no_db)
            self._send(200, json.dumps({"text": opening}, ensure_ascii=False))
            return
        if self.path == "/api/act":
            length = int(self.headers.get("Content-Length", 0))
            try:
                data = json.loads((self.rfile.read(length) or b"{}").decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                data = {}
            action = data.get("action", "")
            text = game.reply(action)
            save_turn("action", action, text, ip, not no_db)
            self._send(200, json.dumps({"text": text}, ensure_ascii=False))
            return
        self._send(404, "not found")

    def log_message(self, fmt: str, *args) -> None:
        try:
            sys.stderr.write("%s - - [%s] %s\n" % (
                self.address_string(), self.log_date_time_string(), fmt % args if args else fmt))
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="AI 地下城主：本地 LLM 文字冒险服务")
    ap.add_argument("--host", default=os.environ.get("TEXTRPG_HOST", "127.0.0.1"),
                    help="监听地址，默认只监听本机")
    ap.add_argument("--port", type=int, default=int(os.environ.get("TEXTRPG_PORT", "8080")))
    ap.add_argument("--model", default=DEFAULT_MODEL, help="GGUF 模型路径")
    ap.add_argument("--threads", type=int, default=4, help="CPU 线程数")
    ap.add_argument("--ctx", type=int, default=2048, help="上下文长度")
    ap.add_argument("--no-db", action="store_true", help="即使设置了 TEXTRPG_DSN 也不写对话记录")
    args = ap.parse_args()

    if not os.path.exists(args.model):
        raise SystemExit(
            f"找不到模型文件：{args.model}\n"
            "请先下载 GGUF（见 README 的“模型”一节），或用 --model 指定路径。")

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("警告：正在监听非本机地址。这个服务没有鉴权和限流，"
              "只适合可信网络或放在反向代理后面。", file=sys.stderr)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.game = Game(args.model, args.ctx, args.threads)  # type: ignore[attr-defined]
    server.no_db = args.no_db  # type: ignore[attr-defined]
    print(f"serving on http://{args.host}:{args.port}/ （Ctrl+C 退出）", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
