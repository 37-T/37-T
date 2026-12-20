"""Loopback-only demo server. Run with Python 3.10+."""
import csv
import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Timer

from faq import answer
from feedback import analyze
from schedule import audit

ROUTES = {"/api/faq": answer, "/api/feedback": analyze, "/api/schedule": audit}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, mime="application/json"):
        if mime == "application/json":
            body = json.dumps(body, ensure_ascii=False)
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/":
            return self.send(404, {"error": "地址不存在"})
        self.send(200, Path(__file__).with_name("index.html").read_text("utf-8"), "text/html")

    def do_POST(self):
        if self.path not in ROUTES:
            return self.send(404, {"error": "接口不存在"})
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "请使用 application/json"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                return self.send(413, {"error": "请求为空或超过 64 KiB"})
            obj = json.loads(self.rfile.read(size))
            if not isinstance(obj, dict) or not isinstance(obj.get("text"), str):
                raise ValueError("需要字符串字段 text")
            result = ROUTES[self.path](obj["text"])
        except (ValueError, csv.Error, RecursionError) as error:
            return self.send(400, {"error": str(error)})
        self.send(200, result)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        url = "http://127.0.0.1:8765/"
        print(url, "  Ctrl+C to stop")
        Timer(0.5, webbrowser.open, args=[url]).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
