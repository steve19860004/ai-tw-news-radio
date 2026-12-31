#!/usr/bin/env python3
"""
即時抓取 Google News 台灣 RSS 的「AI 重點新聞」與「台灣重點新聞」，
整理成適合用聽的播報稿並輸出為 news_data.json。
"""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "news_data.json"

FEEDS = [
    {
        "category": "ai",
        "tag": "AI 焦點",
        "limit": 8,
        "url": (
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote("AI 人工智慧 OR OpenAI OR Gemini OR Claude OR 輝達 when:2d")
            + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
        ),
    },
    {
        "category": "tw",
        "tag": "台灣焦點",
        "limit": 8,
        "url": "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
    },
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}


def strip_html(raw: str) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_title_source(title: str, fallback_source: str) -> tuple[str, str]:
    clean = strip_html(title)
    if " - " in clean:
        parts = clean.rsplit(" - ", 1)
        if len(parts[1]) <= 24:
            return parts[0].strip(), parts[1].strip()
    return clean, (fallback_source or "Google 新聞").strip()


def normalize_key(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())[:20]


def make_script(idx: int, category: str, title: str, source: str, summary: str) -> str:
    cat_label = "AI 焦點" if category == "ai" else "台灣重點"
    prefix = f"第 {idx} 則{cat_label}。"
    spoken_summary = ""
    if summary and normalize_key(summary) != normalize_key(title):
        # 避免 Google News RSS 描述重複標題或過長
        trimmed = summary.replace(title, "").strip(" ：:—-｜|")
        if 12 <= len(trimmed) <= 120:
            spoken_summary = f"{trimmed}。"
    source_note = f"消息來源：{source}。" if source else ""
    return f"{prefix}{title}。{spoken_summary}{source_note}"


def parse_pub_date(raw: str) -> str:
    if not raw:
        return dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            return parsed.strftime("%Y-%m-%d %H:%M")
        return parsed.astimezone().strftime("%Y-%m-%d %H:%M")
    except Exception:
        return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def fetch_feed(feed: dict) -> list[dict]:
    req = urllib.request.Request(feed["url"], headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items: list[dict] = []
    seen: set[str] = set()
    seq = 1
    for node in root.findall("./channel/item"):
        raw_title = node.findtext("title") or ""
        source_el = node.find("source")
        fallback_source = source_el.text if source_el is not None else ""
        title, source = split_title_source(raw_title, fallback_source)
        if not title:
            continue
        key = normalize_key(title)
        if key in seen:
            continue
        seen.add(key)

        raw_desc = node.findtext("description") or ""
        summary = strip_html(raw_desc)
        # Google News 的 description 常常是「標題 + 來源」，清掉雜訊
        if summary.startswith(title):
            summary = summary[len(title):].strip(" -｜|")
        if summary == source or len(summary) < 10:
            summary = f"{title}（來源：{source}）"

        url = (node.findtext("link") or "").strip()
        pub_at = parse_pub_date(node.findtext("pubDate") or "")
        cat = feed["category"]
        items.append(
            {
                "id": f"{cat}-{seq}",
                "category": cat,
                "tag": feed["tag"],
                "title": title,
                "summary": summary,
                "script": make_script(seq, cat, title, source, summary if summary != f"{title}（來源：{source}）" else ""),
                "source": source,
                "url": url,
                "published_at": pub_at,
            }
        )
        seq += 1
        if len(items) >= feed["limit"]:
            break
    return items


def refresh_news() -> dict:
    all_items: list[dict] = []
    errors: list[str] = []
    for feed in FEEDS:
        try:
            all_items.extend(fetch_feed(feed))
        except Exception as exc:
            errors.append(f"{feed['tag']}: {exc}")

    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    if not all_items:
        if DATA_FILE.exists():
            existing = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            existing["last_error"] = "；".join(errors) or "抓取失敗，保留上一版新聞"
            return existing
        raise RuntimeError("無法抓取任何新聞：" + "；".join(errors))

    payload = {
        "updated_at": now_str,
        "edition": f"{dt.datetime.now().strftime('%Y年%m月%d日 %H:%M')} 即時版",
        "source_mode": "google_news_rss",
        "errors": errors,
        "items": all_items,
    }
    DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    try:
        data = refresh_news()
        ai_cnt = sum(1 for x in data["items"] if x["category"] == "ai")
        tw_cnt = sum(1 for x in data["items"] if x["category"] == "tw")
        print(f"已更新 {DATA_FILE.name}：AI {ai_cnt} 則、台灣 {tw_cnt} 則（{data['updated_at']}）")
        if data.get("errors"):
            print("部分來源錯誤：", "；".join(data["errors"]))
        return 0
    except Exception as exc:
        print(f"更新失敗：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
