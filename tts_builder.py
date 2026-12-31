#!/usr/bin/env python3
"""
使用 Edge-TTS（微軟台灣神經語音）為 news_data.json 產生真實感主播 MP3：
- 單則新聞：audio/<id>.mp3
- 完整連播版：audio/daily_digest.mp3
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import edge_tts

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "news_data.json"
AUDIO_DIR = BASE_DIR / "audio"

VOICE_LABELS = {
    "zh-TW-HsiaoChenNeural": "曉臻（台灣自然女聲）",
    "zh-TW-YunJheNeural": "雲哲（台灣沉穩男聲）",
    "zh-TW-HsiaoYuNeural": "曉雨（台灣清新女聲）",
}
DEFAULT_VOICE = "zh-TW-HsiaoChenNeural"


async def _synth_one(text: str, voice: str, rate: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


async def build_audio_async(
    data: dict,
    voice: str = DEFAULT_VOICE,
    rate: str = "+8%",
    build_digest: bool = True,
) -> dict:
    if voice not in VOICE_LABELS:
        voice = DEFAULT_VOICE
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # 清理舊的單則 mp3 避免混淆
    for old_mp3 in AUDIO_DIR.glob("*.mp3"):
        try:
            old_mp3.unlink()
        except Exception:
            pass

    items = data.get("items", [])
    tasks = []
    for item in items:
        item_id = item.get("id", "item")
        script = (item.get("script") or item.get("summary") or item.get("title") or "").strip()
        if not script:
            continue
        out_path = AUDIO_DIR / f"{item_id}.mp3"
        item["audio_url"] = f"./audio/{item_id}.mp3"
        item["audio_voice"] = voice
        tasks.append(_synth_one(script, voice, rate, out_path))

    # 適度併發，加快合成速度又不觸發限流
    sem = asyncio.Semaphore(3)

    async def _run(coro):
        async with sem:
            await coro

    await asyncio.gather(*[_run(t) for t in tasks])

    if build_digest and items:
        edition = data.get("edition", "今日重點速報")
        ai_items = [x for x in items if x.get("category") == "ai"]
        tw_items = [x for x in items if x.get("category") == "tw"]
        parts = [f"早安，歡迎收聽 AI 與台灣重點聽新聞，目前為您播報 {edition}。"]
        if ai_items:
            parts.append("首先為您帶來 AI 人工智慧焦點。")
            parts.extend((x.get("script") or x.get("title") or "") for x in ai_items)
        if tw_items:
            parts.append("接下來是台灣重點新聞。")
            parts.extend((x.get("script") or x.get("title") or "") for x in tw_items)
        parts.append("以上是今天全部的重點新聞，感謝您的收聽，祝您有美好的一天。")
        digest_text = "\n\n".join(p.strip() for p in parts if p.strip())
        digest_path = AUDIO_DIR / "daily_digest.mp3"
        await _synth_one(digest_text, voice, rate, digest_path)
        data["digest_audio"] = "./audio/daily_digest.mp3"

    data["voice"] = voice
    data["voice_label"] = VOICE_LABELS.get(voice, voice)
    return data


def build_audio_for_file(
    voice: str = DEFAULT_VOICE,
    rate: str = "+8%",
    build_digest: bool = True,
) -> dict:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    data = asyncio.run(build_audio_async(data, voice=voice, rate=rate, build_digest=build_digest))
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def main() -> int:
    voice = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_VOICE
    rate = sys.argv[2] if len(sys.argv) > 2 else "+8%"
    data = build_audio_for_file(voice=voice, rate=rate, build_digest=True)
    mp3s = sorted(AUDIO_DIR.glob("*.mp3"))
    total_kb = sum(p.stat().st_size for p in mp3s) / 1024
    print(f"Edge-TTS 合成完成：{len(mp3s)} 個 MP3（總大小 {total_kb:.1f} KB），主播：{data['voice_label']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
