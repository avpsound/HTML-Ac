"""Внешние сервисы за единым интерфейсом. Режим выбирается в config (mock — без ключей)."""
import base64, json, math, re, subprocess
from pathlib import Path
from . import config as C

# ---------- LLM ----------
def llm_json(prompt: str, system: str = "") -> dict:
    if C.LLM == "mock":
        raise RuntimeError("mock LLM обрабатывается в stages.script")
    import anthropic
    r = anthropic.Anthropic().messages.create(
        model=C.LLM_MODEL, max_tokens=16000, system=system or "Отвечай только валидным JSON.",
        messages=[{"role": "user", "content": prompt}])
    txt = r.content[0].text.strip()
    txt = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.M).strip()
    return json.loads(txt)

# ---------- TTS: возвращает аудиофайл и тайминги слов [{w,start,end}] относительно начала файла ----------
def _dur(path) -> float:
    o = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", str(path)])
    return float(o.strip())

def tts(text: str, out_path: Path) -> list[dict]:
    words = text.split()
    if C.TTS == "mock":
        sec = max(1.0, len(words) / 2.6)  # ~156 слов/мин
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                               f"sine=f=180:d={sec}", "-af", "volume=0.05", str(out_path)])
        t, out = 0.0, []
        per = sec / max(1, sum(len(w) + 2 for w in words))
        for w in words:
            d = (len(w) + 2) * per
            out.append({"w": w, "start": round(t, 3), "end": round(t + d, 3)}); t += d
        return out
    import requests
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{C.VOICE_ID}/with-timestamps",
        headers={"xi-api-key": C.env("ELEVENLABS_API_KEY")},
        json={"text": text, "model_id": C.env("ELEVENLABS_MODEL", "eleven_multilingual_v2")}, timeout=300)
    r.raise_for_status()
    j = r.json()
    out_path.write_bytes(base64.b64decode(j["audio_base64"]))
    al = j["alignment"]; chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    out, cur, s0, e0 = [], "", None, 0
    for ch, a, b in zip(chars, st, en):
        if ch.isspace():
            if cur: out.append({"w": cur, "start": s0, "end": e0}); cur, s0 = "", None
            continue
        if s0 is None: s0 = a
        cur += ch; e0 = b
    if cur: out.append({"w": cur, "start": s0, "end": e0})
    return out

# ---------- Картинки ----------
def image(prompt: str, out_path: Path, size: tuple[int, int], idx: int = 0, refs=None, purpose: str = "scenes") -> str:
    """Генерация через роутер (images.py): порядок бэкендов и откат задаются в .env. Возвращает имя сработавшего бэкенда."""
    from . import images
    return images.router(purpose).generate(prompt, out_path, size, idx, refs)

def mock_image(prompt: str, out_path: Path, size: tuple[int, int], idx: int = 0) -> None:
    from PIL import Image, ImageDraw, ImageFont
    import colorsys, textwrap
    w, h = size
    hue = (idx * 0.137) % 1
    c1 = tuple(int(x * 255) for x in colorsys.hsv_to_rgb(hue, .55, .35))
    c2 = tuple(int(x * 255) for x in colorsys.hsv_to_rgb((hue + .08) % 1, .6, .12))
    im = Image.new("RGB", size); d = ImageDraw.Draw(im)
    for y in range(h):
        k = y / h; d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(c1, c2)))
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", max(24, h // 22))
    y = h // 3
    for line in textwrap.wrap(prompt, width=34 if w > h else 22)[:7]:
        d.text((w // 12, y), line, font=f, fill=(240, 230, 215)); y += int(f.size * 1.35)
    im.save(out_path)
