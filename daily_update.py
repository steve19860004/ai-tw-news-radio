#!/usr/bin/env python3
"""
每日早上自動更新管線：
1. 抓取最新 Google News 台灣 RSS（AI 焦點＋台灣焦點）
2. 產出 Markdown 早報摘要：reports/morning_digest_YYYY-MM-DD.md
3. 呼叫 Edge-TTS 產生全套台灣主播 MP3 與完整連播 daily_digest.mp3
4. 回寫 news_data.json
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import sys
from pathlib import Path

from fetch_news import DATA_FILE, refresh_news
from tts_builder import DEFAULT_VOICE, build_audio_async

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
LOG_FILE = REPORTS_DIR / "daily_update.log"


def write_markdown_digest(data: dict) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.datetime.now().strftime("%Y-%m-%d")
    report_path = REPORTS_DIR / f"morning_digest_{today}.md"
    ai_items = [x for x in data.get("items", []) if x.get("category") == "ai"]
    tw_items = [x for x in data.get("items", []) if x.get("category") == "tw"]

    lines = [
        f"# AI × 台灣 重點早報（{today}）",
        "",
        f"- 更新時間：{data.get('updated_at', '')}",
        f"- 主播語音：{data.get('voice_label', DEFAULT_VOICE)}",
        f"- 連播音檔：`audio/daily_digest.mp3`",
        "",
        "## 🤖 AI 重點新聞",
        "",
    ]
    for i, item in enumerate(ai_items, 1):
        lines.append(f"{i}. **{item['title']}**（{item.get('source', '')}）")
        if item.get("summary") and item["summary"] != item["title"]:
            lines.append(f"   - {item['summary']}")
        if item.get("url"):
            lines.append(f"   - 連結：{item['url']}")

    lines.extend(["", "## 🇹🇼 台灣重點新聞", ""])
    for i, item in enumerate(tw_items, 1):
        lines.append(f"{i}. **{item['title']}**（{item.get('source', '')}）")
        if item.get("summary") and item["summary"] != item["title"]:
            lines.append(f"   - {item['summary']}")
        if item.get("url"):
            lines.append(f"   - 連結：{item['url']}")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def run_daily(voice: str = DEFAULT_VOICE, skip_fetch: bool = False) -> dict:
    if skip_fetch and DATA_FILE.exists():
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    else:
        data = refresh_news()
    data = asyncio.run(build_audio_async(data, voice=voice, rate="+8%", build_digest=True))
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = write_markdown_digest(data)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{now}] OK | items={len(data.get('items', []))} | voice={voice} | report={report_path.name}\n"
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(log_line)
    return {"data": data, "report": str(report_path)}


def main() -> int:
    skip_fetch = "--skip-fetch" in sys.argv
    voice = DEFAULT_VOICE
    for arg in sys.argv[1:]:
        if arg.startswith("zh-TW-"):
            voice = arg
    try:
        res = run_daily(voice=voice, skip_fetch=skip_fetch)
        print(f"早報更新完成：{len(res['data']['items'])} 則新聞＋MP3＋摘要 {res['report']}")
        return 0
    except Exception as exc:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{now}] ERROR | {exc}\n")
        print(f"早報更新失敗：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
