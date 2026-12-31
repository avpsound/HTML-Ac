import json, subprocess, textwrap
from pathlib import Path
from . import config as C, providers as P

def _skip(p: Path) -> bool: return p.exists() and p.stat().st_size > 0
def _load(pd, name): return json.loads((pd / name).read_text(encoding="utf-8"))
def _save(pd, name, obj): (pd / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
def _ff(*a): subprocess.check_call(["ffmpeg", "-v", "error", "-y", *map(str, a)])

# ---------------- 1. Сценарий ----------------
def _mock_script(topic):
    S = lambda t, v, ins=None: {"text": t, "visual_prompt": v, "insert": ins}
    return {"title": topic, "sections": [
        {"name": "Хук", "phrases": [
            S(f"{topic}. Эта история начинается с одной странной детали.", f"dramatic archival photo, {topic}"),
            S("Никто не обратил на неё внимания, пока не стало поздно.", "old document on a desk, dim light"),
            S("В тысяча девятьсот тринадцатом году всё изменилось.", "calendar page, vintage", {"type": "date", "data": {"value": "1913"}}),
            S("Цифры оказались пугающими.", "ledger with numbers", {"type": "number", "data": {"label": "ПОТЕРИ", "value": "0.254"}})]},
        {"name": "Развитие", "phrases": [
            S("Сначала всё выглядело как обычная случайность.", "street at dusk, sepia"),
            S("Но свидетели рассказывали совсем другое.", "witness portrait, vintage", {"type": "card", "data": {"title": "Свидетель", "text": "«Я видел это своими глазами»"}}),
            S("Документы подтвердили самые тёмные догадки.", "stack of old files"),
            S("И тогда правда вышла наружу.", "light through window, dust")]}]}

SCRIPT_SYS = "Ты сценарист документальных YouTube-роликов. Пиши оригинально, без копирования чужих фраз, только проверяемые факты. Ответ — только JSON."

def script(pd: Path, topic: str, fmt: str, template: dict | None = None):
    if _skip(pd / "script.json"): return
    if C.LLM == "mock":
        _save(pd, "script.json", _mock_script(topic)); return
    minutes = 34 if fmt == "long" else 1
    tpl = (template or {}).get("master_prompt", "")
    plan = P.llm_json(f"""{tpl}
Тема: {topic}. Формат: {'длинный 16:9' if fmt=='long' else 'вертикальный 9:16'}, ~{minutes} мин.
Верни {{"title":str,"sections":[{{"name":str,"goal":str}}]}} — план из {10 if fmt=='long' else 3} разделов, сильный хук в первом.""", SCRIPT_SYS)
    sections = []
    for i, sec in enumerate(plan["sections"]):
        done = " / ".join(s["name"] for s in sections)
        r = P.llm_json(f"""Тема ролика: {topic}. Раздел {i+1}/{len(plan['sections'])}: {sec['name']} — {sec.get('goal','')}.
Уже написано: {done or 'ничего'}. Без повторов.
Верни {{"phrases":[{{"text":str (1–2 предложения для диктора),"visual_prompt":str (английский, описание кадра),
"insert":null|{{"type":"date|number|card","data":{{...}}}}}}]}}. ~{1000 if fmt=='long' else 120} слов.""", SCRIPT_SYS)
        sections.append({"name": sec["name"], "phrases": r["phrases"]})
    _save(pd, "script.json", {"title": plan.get("title", topic), "sections": sections})

# ---------------- 2. Озвучка + тайминги ----------------
def voice(pd: Path):
    if _skip(pd / "timeline.json"): return
    s = _load(pd, "script.json"); (pd / "audio").mkdir(exist_ok=True)
    phrases, parts, off = [], [], 0.0
    for si, sec in enumerate(s["sections"]):
        texts = [p["text"] for p in sec["phrases"]]
        ext = "mp3" if C.TTS == "elevenlabs" else "wav"
        f = pd / "audio" / f"{si:02d}.{ext}"
        words = P.tts(" ".join(texts), f)
        dur = P._dur(f); parts.append(f)
        k = 0
        for t in texts:                                    # привязка слов к фразам по количеству слов
            n = len(t.split()); ws = words[k:k + n]; k += n
            phrases.append({"text": t, "words": [{"w": w["w"], "start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3)} for w in ws]})
        off += dur
    lst = pd / "audio" / "list.txt"; lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    _ff("-f", "concat", "-safe", 0, "-i", lst, "-ar", 44100, "-ac", 2, pd / "voice.wav")
    _save(pd, "timeline.json", {"duration": P._dur(pd / "voice.wav"), "phrases": phrases})

# ---------------- 3. Кадры ----------------
def shots(pd: Path, fmt: str = "long"):
    s = _load(pd, "script.json"); (pd / "shots").mkdir(exist_ok=True); i = 0
    for sec in s["sections"]:
        for p in sec["phrases"]:
            f = pd / "shots" / f"{i:04d}.png"
            if not _skip(f):
                used = P.image(p["visual_prompt"], f, C.FORMATS[fmt], i)
                print(f"  кадр {i}: {used}", flush=True)
            i += 1

# ---------------- 4. Вставки (даты, числа, карточки) → PNG-оверлеи ----------------
def motion(pd: Path, fmt: str = "long"):
    from PIL import Image, ImageDraw, ImageFont
    s = _load(pd, "script.json"); tl = _load(pd, "timeline.json"); (pd / "motion").mkdir(exist_ok=True)
    W, H = C.FORMATS[fmt]; items = []
    F = lambda sz, b=True: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if b else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", sz)
    i = 0
    for sec in s["sections"]:
        for p in sec["phrases"]:
            ins = p.get("insert")
            if ins:
                ph = tl["phrases"][i]; a = ph["words"][0]["start"] if ph["words"] else 0
                b = tl["phrases"][i + 1]["words"][0]["start"] if i + 1 < len(tl["phrases"]) else tl["duration"]
                im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); t, dt = ins["type"], ins["data"]
                if t == "number":
                    d.rectangle([W // 14, H // 4, W // 14 + 12, H // 4 + H // 3], fill=(217, 164, 65, 255))
                    d.text((W // 14 + 40, H // 4), dt.get("label", ""), font=F(H // 30, False), fill=(217, 164, 65, 255))
                    d.text((W // 14 + 40, H // 4 + H // 14), str(dt["value"]), font=F(H // 4), fill=(255, 255, 255, 255))
                elif t == "date":
                    d.rounded_rectangle([W // 14, H // 8, W // 14 + W // 4, H // 8 + H // 6], 14, fill=(30, 24, 20, 220), outline=(217, 164, 65, 255), width=4)
                    d.text((W // 14 + 30, H // 8 + 14), str(dt["value"]), font=F(H // 9), fill=(243, 236, 227, 255))
                else:
                    bx = [W // 8, H // 3, W * 7 // 8, H // 3 + H // 4]
                    d.rounded_rectangle(bx, 16, fill=(236, 230, 214, 235))
                    d.text((bx[0] + 40, bx[1] + 30), dt.get("title", ""), font=F(H // 22), fill=(40, 30, 20, 255))
                    y = bx[1] + 30 + H // 14
                    for line in textwrap.wrap(dt.get("text", ""), 46 if W > H else 26)[:4]:
                        d.text((bx[0] + 40, y), line, font=F(H // 30, False), fill=(60, 50, 40, 255)); y += H // 24
                f = pd / "motion" / f"{i:04d}.png"; im.save(f)
                items.append({"file": str(f), "start": a, "end": b})
            i += 1
    _save(pd, "motion.json", items)

# ---------------- 5. Монтаж ----------------
def _ass(pd, tl, fmt):
    W, H = C.FORMATS[fmt]; short = fmt == "short"
    ts = lambda t: f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,Outline,Shadow,Alignment,MarginV
Style: D,DejaVu Sans,{int(H*(0.05 if short else 0.052))},&H00FFFFFF,&H00000000,&H80000000,1,4,0,2,{int(H*(0.30 if short else 0.07))}
[Events]
Format: Layer,Start,End,Style,Text
"""
    ev = []
    for ph in tl["phrases"]:
        ws = ph["words"]
        if not ws: continue
        if short:                                           # по слову
            for k, w in enumerate(ws):
                end = ws[k + 1]["start"] if k + 1 < len(ws) else w["end"]
                ev.append(f"Dialogue: 0,{ts(w['start'])},{ts(end)},D,{{\\fs{int(H*0.06)}}}{w['w']}")
        else:                                               # фраза целиком
            ev.append(f"Dialogue: 0,{ts(ws[0]['start'])},{ts(ws[-1]['end'])},D,{' '.join(w['w'] for w in ws)}")
    (pd / "subs.ass").write_text(hdr + "\n".join(ev), encoding="utf-8")

def edit(pd: Path, fmt: str = "long", subtitles: bool = True):
    tl = _load(pd, "timeline.json"); W, H = C.FORMATS[fmt]; (pd / "clips").mkdir(exist_ok=True)
    starts = [ph["words"][0]["start"] if ph["words"] else 0 for ph in tl["phrases"]] + [tl["duration"]]
    starts[0] = 0.0; clips = []
    for i in range(len(tl["phrases"])):
        dur = max(0.4, starts[i + 1] - starts[i]); n = int(dur * C.FPS) + 1
        z = f"zoompan=z='1.0+0.12*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={C.FPS}" if i % 2 == 0 else \
            f"zoompan=z='1.12-0.12*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={C.FPS}"
        out = pd / "clips" / f"{i:04d}.mp4"
        if not _skip(out):
            _ff("-loop", 1, "-i", pd / "shots" / f"{i:04d}.png", "-vf", f"scale={W*2}:{H*2},{z},format=yuv420p",
                "-t", f"{dur:.3f}", "-c:v", C.ENCODER, "-preset", C.PRESET, out)
        clips.append(out)
    lst = pd / "clips" / "list.txt"; lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    _ff("-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", pd / "video_raw.mp4")
    inputs = ["-i", pd / "video_raw.mp4", "-i", pd / "voice.wav"]; chain = "[0:v]"; k = 2; filt = []
    mo = json.loads((pd / "motion.json").read_text()) if (pd / "motion.json").exists() else []
    for m in mo:
        inputs += ["-loop", 1, "-i", m["file"]]
        filt.append(f"{chain}[{k}:v]overlay=enable='between(t,{m['start']:.2f},{m['end']:.2f})'[v{k}]"); chain = f"[v{k}]"; k += 1
    if subtitles:
        _ass(pd, tl, fmt); filt.append(f"{chain}subtitles={(pd / 'subs.ass').as_posix()}[vout]"); chain = "[vout]"
    fc = ";".join(filt)
    cmd = [*inputs, *(["-filter_complex", fc, "-map", chain] if fc else ["-map", "0:v"]), "-map", "1:a",
           "-c:v", C.ENCODER, "-preset", C.PRESET, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", pd / "final.mp4"]
    _ff(*cmd)

# ---------------- 6. Превью ----------------
def thumb(pd: Path, fmt: str = "long"):
    from PIL import Image, ImageDraw, ImageFont
    s = _load(pd, "script.json"); W, H = 1280, 720
    from . import images as I
    if I.router("thumbs").chain and I.router("thumbs").chain[0].name != "mock":
        refs = [pd / "shots" / "0000.png"]                       # образец стиля/героя из первого кадра
        try:
            P.image(f"YouTube thumbnail 16:9, high contrast, bold readable text '{s['title'][:40]}', dramatic subject, "
                    f"match the style of the attached image", pd / "thumb.png", (W, H), 0, refs, "thumbs"); return
        except Exception as e:
            print(f"  превью через ИИ не вышло ({e}), собираю простое", flush=True)
    im = Image.new("RGB", (W, H), (0, 0, 0)); first = Image.open(pd / "shots" / "0000.png").convert("RGB")
    im.paste(first.resize((W * 5 // 9, H)), (0, 0)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 92)
    y = H // 4
    for line in textwrap.wrap(s["title"].upper(), 12)[:4]:
        d.text((W * 5 // 9 + 40, y), line, font=f, fill=(230, 30, 30)); y += 110
    im.save(pd / "thumb.png")
