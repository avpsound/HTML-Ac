import json, subprocess
from pathlib import Path
from . import providers as P

def _skip(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0

def script(pd: Path, topic: str, fmt: str):
    out = pd / "script.json"
    if _skip(out): return
    minutes = 34 if fmt == "long" else 1
    data = P.llm_json(f"""Тема: {topic}. Формат: {'длинный 16:9' if fmt=='long' else 'короткий 9:16'}, ~{minutes} мин.
Верни {{"title":..., "hook":..., "sections":[{{"name":..., "phrases":[{{"text":..., "visual_prompt":..., "insert":null|{{"type":"date|map|number|card","data":{{}}}}}}]}}]}}.
Оригинальная история, без копирования чужих фраз.""")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))

def voice(pd: Path):
    out = pd / "timings.json"
    if _skip(out): return
    s = json.loads((pd / "script.json").read_text())
    text = " ".join(p["text"] for sec in s["sections"] for p in sec["phrases"])
    P.tts(text, str(pd / "voice.mp3"))
    out.write_text(json.dumps(P.align(str(pd / "voice.mp3"), text), ensure_ascii=False))

def shots(pd: Path):
    (pd / "shots").mkdir(exist_ok=True)
    s = json.loads((pd / "script.json").read_text())
    i = 0
    for sec in s["sections"]:
        for p in sec["phrases"]:
            f = pd / "shots" / f"{i:04d}.png"
            if not _skip(f): P.image(p["visual_prompt"], str(f))
            i += 1

def motion(pd: Path):
    """Рендер вставок из templates/motion/*.html (Playwright/Remotion) в motion/*.webm. TODO."""
    raise NotImplementedError

def edit(pd: Path):
    """Склейка: кадр на фразу по таймингам + озвучка + субтитры + вставки (ffmpeg). TODO."""
    raise NotImplementedError

def thumb(pd: Path):
    raise NotImplementedError
