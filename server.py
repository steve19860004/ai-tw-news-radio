#!/usr/bin/env python3
"""
AI × 台灣 重點聽新聞 本機伺服器（免裝 Flask）。
功能：
- 提供 PWA 網頁介面 (http://127.0.0.1:8787)
- 同區網手機也可連 http://<電腦IP>:8787 開啟收聽
- GET /api/news 讀取 news_data.json
- POST /api/refresh 即時重抓 Google News RSS 並呼叫 Edge-TTS 產生台灣主播 MP3
"""
from __future__ import annotations

import asyncio
import functools
import http.server
import json
import os
import socket
import socketserver
from pathlib import Path

from fetch_news import DATA_FILE, refresh_news
from tts_builder import DEFAULT_VOICE, VOICE_LABELS, build_audio_async

BASE_DIR = Path(__file__).resolve().parent
PORT = int(os.environ.get("NEWS_RADIO_PORT", "8787"))


class NewsRadioHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".mp3": "audio/mpeg",
        ".json": "application/json; charset=utf-8",
        ".webmanifest": "application/manifest+json; charset=utf-8",
    }

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/news":
            self._send_news_json()
            return
        if path == "/api/voices":
            self._send_json(200, {"voices": VOICE_LABELS, "default": DEFAULT_VOICE})
            return
        if path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        body = self._read_json_body()
        if path == "/api/refresh":
            try:
                voice = body.get("voice") or DEFAULT_VOICE
                with_tts = body.get("with_tts", True)
                payload = refresh_news()
                if with_tts:
                    payload = asyncio.run(build_audio_async(payload, voice=voice, rate="+8%", build_digest=True))
                    DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json(200, payload)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return
        if path == "/api/synth":
            try:
                voice = body.get("voice") or DEFAULT_VOICE
                data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
                payload = asyncio.run(build_audio_async(data, voice=voice, rate="+8%", build_digest=True))
                DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                self._send_json(200, payload)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return
        self._send_json(404, {"error": "Not found"})

    def _read_json_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def _send_news_json(self) -> None:
        if not DATA_FILE.exists():
            try:
                payload = refresh_news()
                self._send_json(200, payload)
                return
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
                return
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        self._send_json(200, data)

    def _send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        print(f"[NewsRadio] {self.address_string()} - {format % args}")


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def main() -> None:
    handler = functools.partial(NewsRadioHandler, directory=str(BASE_DIR))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("0.0.0.0", PORT), handler) as httpd:
        lan_ip = get_lan_ip()
        print("=" * 56)
        print("  AI × 台灣 重點聽新聞電台 v2.0（Edge-TTS 主播版）")
        print(f"  電腦開啟：http://127.0.0.1:{PORT}")
        print(f"  手機同 Wi-Fi 開啟：http://{lan_ip}:{PORT}")
        print("  按 Ctrl+C 關閉伺服器")
        print("=" * 56)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已關閉伺服器。")


if __name__ == "__main__":
    main()
