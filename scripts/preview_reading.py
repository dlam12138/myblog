"""Run a loopback-only blog preview with a local WeRead configuration form."""
from __future__ import annotations

import argparse
import html
import json
import os
import secrets
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import sync_weread

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "output/local-blog"
TOKEN = secrets.token_urlsafe(32)
STATE = {"busy": False, "message": "保存 Key 后，点击同步即可读取你的数据。", "ok": True}
LOCK = threading.Lock()


def save_key(key: str) -> None:
    if not key.startswith("wrk-") or not 12 <= len(key) <= 1024 or any(c.isspace() for c in key) or not key.isascii():
        raise ValueError("请输入完整的微信读书 API Key（以 wrk- 开头）。")
    path = ROOT / ".env"
    if path.is_symlink():
        raise ValueError("本地配置文件不能是符号链接。")
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    lines = [line for line in lines if line.strip().partition("=")[0] != "WEREAD_API_KEY"]
    lines.append(f"WEREAD_API_KEY={key}")
    temporary = ROOT / ".env.weread.tmp"
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.chmod(0o600)
    temporary.replace(path)
    os.environ["WEREAD_API_KEY"] = key


def configured() -> bool:
    try:
        return bool(sync_weread.api_key())
    except ValueError:
        return False


def build(port: int) -> None:
    process = subprocess.run([
        "hugo", "--environment", "local-preview", "--baseURL", f"http://localhost:{port}/",
        "--destination", str(PUBLIC), "--buildDrafts", "--minify"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if process.returncode:
        raise RuntimeError("本地页面构建失败，请检查 Hugo 配置。")


def synchronize(port: int) -> None:
    try:
        key = sync_weread.api_key()
        changed = sync_weread.synchronize(ROOT / "data/weread.json", key, fetch_api=sync_weread.request_api)
        build(port)
        message = "同步完成，已替换为你的真实阅读记录。返回阅读页查看。" if changed else "同步成功，数据没有变化。"
        with LOCK:
            STATE.update(message=message, ok=True)
    except Exception:
        # No raw API responses, headers, key strings, or traceback in browser/logs.
        with LOCK:
            STATE.update(message="同步未完成，原数据已保留。请检查 Key 是否有效、网络是否可用，以及官方 Skill 是否需要升级。", ok=False)
    finally:
        with LOCK:
            STATE["busy"] = False


def settings_html() -> str:
    return (ROOT / "scripts/weread-settings.html").read_text(encoding="utf-8").replace("{{CSRF_TOKEN}}", html.escape(TOKEN, quote=True))


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def log_message(self, format, *args):
        pass

    def valid_host(self) -> bool:
        try:
            host = urlsplit("http://" + self.headers.get("Host", ""))
            return host.hostname in {"127.0.0.1", "localhost"} and host.port == self.server.server_port
        except ValueError:
            return False

    def send_body(self, body: str, content_type="application/json; charset=utf-8", status=200):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if content_type.startswith("text/html"):
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; form-action 'self'; base-uri 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.valid_host():
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path.rstrip("/") == "/_local/weread":
            self.send_body(settings_html(), "text/html; charset=utf-8")
        elif path == "/_local/weread/status":
            with LOCK:
                state = {**STATE, "configured": configured(), "has_data": (ROOT / "data/weread.json").exists()}
            self.send_body(json.dumps(state, ensure_ascii=False))
        elif path.startswith("/_local/") or any(part.startswith(".") for part in path.split("/") if part):
            self.send_error(404)
        else:
            super().do_GET()

    def do_HEAD(self):
        if not self.valid_host() or urlsplit(self.path).path.startswith("/_local/"):
            self.send_error(403)
            return
        super().do_HEAD()

    def do_POST(self):
        if not self.valid_host():
            self.send_error(403)
            return
        origin = self.headers.get("Origin", "")
        if origin != f"http://{self.headers.get('Host')}":
            self.send_error(403)
            return
        if self.headers.get("Content-Type", "").split(";")[0] != "application/x-www-form-urlencoded":
            self.send_error(415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError()
            fields = parse_qs(self.rfile.read(length).decode("utf-8"), max_num_fields=4)
        except (ValueError, UnicodeError):
            self.send_error(400)
            return
        if not secrets.compare_digest(fields.get("csrf", [""])[0], TOKEN):
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path not in {"/_local/weread/save", "/_local/weread/sync"}:
            self.send_error(404)
            return
        with LOCK:
            if STATE["busy"]:
                self.send_body(json.dumps({"message": "正在同步，请稍候。"}, ensure_ascii=False), status=409)
                return
            if path.endswith("/save"):
                try:
                    save_key(fields.get("key", [""])[0].strip())
                except ValueError as exc:
                    self.send_body(json.dumps({"message": str(exc)}, ensure_ascii=False), status=400)
                    return
                except OSError:
                    self.send_body(json.dumps({"message": "无法保存本地配置，请检查文件权限。"}, ensure_ascii=False), status=500)
                    return
                STATE.update(message="Key 已保存到本地。点击同步，加载你的热力图和笔记。", ok=True)
            else:
                if not configured():
                    self.send_body(json.dumps({"message": "请先保存 API Key。"}, ensure_ascii=False), status=400)
                    return
                STATE.update(busy=True, message="正在同步统计、日历与笔记，请稍候…", ok=True)
                threading.Thread(target=synchronize, args=(self.server.server_port,), daemon=True).start()
        self.send_body('{"ok":true}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18768)
    arguments = parser.parse_args()
    build(arguments.port)
    server = ThreadingHTTPServer(("127.0.0.1", arguments.port), Handler)
    print(f"Reading preview: http://localhost:{arguments.port}/reading/", flush=True)
    print(f"Local Key settings: http://localhost:{arguments.port}/_local/weread/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
