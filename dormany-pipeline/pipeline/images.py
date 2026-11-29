"""Картинки: несколько бэкендов за одним интерфейсом + роутер с откатом.
Назначение → порядок бэкендов (через запятую; следующий включается при сбое/лимите):
  IMAGE_SCENES=flow,openai      кадры сценария (по умолчанию mock)
  IMAGE_THUMBS=chatgpt,openai   превью
Бэкенды: mock | comfyui (локально, бесплатно) | flow | chatgpt (браузер) | openai | gemini (API)."""
import base64, io
from pathlib import Path
from . import config as C

class QuotaOrFail(Exception): pass

def _save_fit(data: bytes, out: Path, size: tuple[int, int]):
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(data)).convert("RGB")
    ImageOps.fit(im, size, Image.LANCZOS).save(out)          # заполнить кадр без искажений

class Mock:
    name = "mock"
    def generate(self, prompt, out, size, idx=0, refs=None):
        from .providers import mock_image; mock_image(prompt, out, size, idx)

class OpenAIApi:
    name = "openai"
    def generate(self, prompt, out, size, idx=0, refs=None):
        import requests
        key = C.env("OPENAI_API_KEY"); model = C.env("OPENAI_IMAGE_MODEL", "gpt-image-1")
        if not key: raise QuotaOrFail("нет OPENAI_API_KEY")
        sz = "1536x1024" if size[0] > size[1] else "1024x1536"
        h = {"Authorization": f"Bearer {key}"}
        if refs:
            files = [("image[]", (Path(r).name, open(r, "rb"), "image/png")) for r in refs]
            r = requests.post("https://api.openai.com/v1/images/edits", headers=h, files=files,
                              data={"model": model, "prompt": prompt, "size": sz}, timeout=300)
        else:
            r = requests.post("https://api.openai.com/v1/images/generations", headers=h,
                              json={"model": model, "prompt": prompt, "size": sz}, timeout=300)
        if r.status_code in (402, 429): raise QuotaOrFail(f"openai {r.status_code}")
        r.raise_for_status(); _save_fit(base64.b64decode(r.json()["data"][0]["b64_json"]), out, size)

class GeminiApi:
    name = "gemini"
    def generate(self, prompt, out, size, idx=0, refs=None):
        import requests
        key = C.env("GEMINI_API_KEY"); model = C.env("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
        if not key: raise QuotaOrFail("нет GEMINI_API_KEY")
        parts = [{"text": prompt}]
        for r in refs or []:
            parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(Path(r).read_bytes()).decode()}})
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          headers={"x-goog-api-key": key}, json={"contents": [{"parts": parts}],
                          "generationConfig": {"responseModalities": ["IMAGE"]}}, timeout=300)
        if r.status_code in (402, 429): raise QuotaOrFail(f"gemini {r.status_code}")
        r.raise_for_status()
        for p in r.json()["candidates"][0]["content"]["parts"]:
            d = p.get("inlineData") or p.get("inline_data")
            if d: return _save_fit(base64.b64decode(d["data"]), out, size)
        raise QuotaOrFail("gemini: картинки в ответе нет")

class ComfyUI:
    """Локальный ComfyUI (или SimpleGen, если он поднимает ComfyUI). Workflow — любой JSON в формате «Save (API Format)» с метками
    __PROMPT__ __WIDTH__ __HEIGHT__ __SEED__ __CKPT__. Картинки бесплатные и без лимитов, нужна только видеокарта."""
    name = "comfyui"
    def generate(self, prompt, out, size, idx=0, refs=None):
        import json, random, time, uuid, requests
        url = C.env("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
        wf_path = Path(C.env("COMFYUI_WORKFLOW", str(C.ROOT / "workflows" / "flux_schnell_fp8.json")))
        land = size[0] >= size[1]; w, h = (1344, 768) if land else (768, 1344)
        sub = {"__PROMPT__": prompt, "__WIDTH__": w, "__HEIGHT__": h, "__SEED__": random.randint(0, 2**31),
               "__CKPT__": C.env("COMFYUI_CKPT", "flux1-schnell-fp8.safetensors")}
        def fill(x):
            if isinstance(x, dict): return {k: fill(v) for k, v in x.items()}
            if isinstance(x, list): return [fill(v) for v in x]
            return sub.get(x, x) if isinstance(x, str) and x in sub else x
        wf = fill(json.loads(wf_path.read_text(encoding="utf-8")))
        try: r = requests.post(f"{url}/prompt", json={"prompt": wf, "client_id": str(uuid.uuid4())}, timeout=30)
        except requests.ConnectionError: raise QuotaOrFail(f"ComfyUI не запущен на {url}")
        if r.status_code != 200: raise RuntimeError(f"ComfyUI отклонил workflow: {r.text[:300]}")
        pid = r.json()["prompt_id"]; end = time.time() + int(C.env("COMFYUI_TIMEOUT", "600"))
        while time.time() < end:
            hist = requests.get(f"{url}/history/{pid}", timeout=30).json()
            if pid in hist:
                for o in hist[pid].get("outputs", {}).values():
                    if o.get("images"):
                        im = o["images"][0]
                        data = requests.get(f"{url}/view", params={"filename": im["filename"], "subfolder": im.get("subfolder", ""),
                                            "type": im.get("type", "output")}, timeout=60).content
                        return _save_fit(data, out, size)
                raise RuntimeError("ComfyUI: в результате нет картинок")
            time.sleep(1)
        raise RuntimeError("ComfyUI: таймаут генерации")

class Browser:
    """flow / chatgpt: аккаунты через запятую (FLOW_ACCOUNTS, CHATGPT_ACCOUNTS), при лимите берётся следующий."""
    def __init__(self, site): self.name, self.i = site, 0; self.accs = [a.strip() for a in C.env(f"{site.upper()}_ACCOUNTS", "main").split(",") if a.strip()]
    def generate(self, prompt, out, size, idx=0, refs=None):
        from . import browser as B
        while self.i < len(self.accs):
            try:
                data = B.get(self.name, self.accs[self.i]).generate(prompt, refs); return _save_fit(data, out, size)
            except B.QuotaError: self.i += 1                   # аккаунт исчерпан → следующий
        raise QuotaOrFail(f"{self.name}: все аккаунты исчерпаны")

def _make(name):
    if name == "mock": return Mock()
    if name == "openai": return OpenAIApi()
    if name == "gemini": return GeminiApi()
    if name == "comfyui": return ComfyUI()
    if name in ("flow", "chatgpt"): return Browser(name)
    raise ValueError(f"неизвестный бэкенд картинок: {name}")

class Router:
    def __init__(self, chain: str): self.chain = [_make(n.strip()) for n in chain.split(",") if n.strip()]; self.dead = set(); self.stat = {}
    def generate(self, prompt, out, size, idx=0, refs=None):
        err = []
        for b in self.chain:
            if b.name in self.dead: continue
            try:
                b.generate(prompt, out, size, idx, refs); self.stat[b.name] = self.stat.get(b.name, 0) + 1; return b.name
            except QuotaOrFail as e: self.dead.add(b.name); err.append(str(e)); print(f"  ! {b.name} отключён: {e}", flush=True)          # лимит: этот бэкенд больше не пробуем
            except Exception as e: err.append(f"{b.name}: {e}"); print(f"  ! {b.name} сбой: {e}", flush=True)                         # разовый сбой: пробуем следующий
        raise RuntimeError("все бэкенды картинок не сработали: " + " | ".join(err))

_r: dict = {}
def router(purpose: str) -> Router:
    if purpose not in _r:
        default = C.env("IMAGE_PROVIDER", "mock")
        _r[purpose] = Router(C.env("IMAGE_SCENES", default) if purpose == "scenes" else C.env("IMAGE_THUMBS", C.env("IMAGE_SCENES", default)))
    return _r[purpose]
