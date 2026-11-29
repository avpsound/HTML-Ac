"""Управляемый Chrome с постоянным профилем (вы входите в аккаунт один раз вручную).
python -m pipeline.browser login flow|chatgpt [аккаунт]   — открыть окно и войти
python -m pipeline.browser check flow|chatgpt [аккаунт]   — проверить, что поле ввода найдено
"""
import base64, json, os, sys, time
from pathlib import Path
from . import config as C

class QuotaError(Exception): pass
class BrowserError(Exception): pass

def sites() -> dict:
    return json.loads(Path(C.env("BROWSER_SITES_FILE", str(C.ROOT / "browser_sites.json"))).read_text(encoding="utf-8"))

_sessions: dict = {}
_pw = None

def _playwright():
    """Один Playwright на процесс: второй sync_playwright() в том же потоке падает."""
    global _pw
    if _pw is None:
        from playwright.sync_api import sync_playwright
        _pw = sync_playwright().start()
    return _pw

class Session:
    def __init__(self, site: str, account: str = "main", headless: bool | None = None):
        self.site, self.account, self.cfg = site, account, sites()[site]
        self.pw = _playwright()
        opts = dict(headless=C.env("BROWSER_HEADLESS", "0") == "1" if headless is None else headless,
                    accept_downloads=True, viewport={"width": 1440, "height": 900})
        if C.env("BROWSER_EXECUTABLE"): opts["executable_path"] = C.env("BROWSER_EXECUTABLE")
        elif C.env("BROWSER_CHANNEL", "chrome"): opts["channel"] = C.env("BROWSER_CHANNEL", "chrome")
        prof = C.ROOT / "browser_profiles" / site / account; prof.mkdir(parents=True, exist_ok=True)
        self.ctx = self.pw.chromium.launch_persistent_context(str(prof), **opts)
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        self.opened = False

    def url(self) -> str:
        env = self.cfg.get("project_url_env")
        return (C.env(env) if env else "") or self.cfg["url"]

    def open(self, force=False):
        if force or not self.opened or self.cfg.get("new_chat_each_time"):
            self.page.goto(self.url(), wait_until="domcontentloaded"); self.opened = True
            self.page.wait_for_timeout(int(C.env("BROWSER_SETTLE_MS", "2500")))

    def srcs(self) -> list[str]:
        return self.page.eval_on_selector_all(self.cfg["images"], "els=>els.map(e=>e.currentSrc||e.src)")

    def _limit(self):
        txt = (self.page.inner_text("body") or "").lower()
        if any(m in txt for m in self.cfg.get("limit_markers", [])): raise QuotaError(f"{self.site}/{self.account}: лимит")

    def fetch(self, src: str) -> bytes:
        try:
            b64 = self.page.evaluate("""async s=>{const r=await fetch(s);const b=await r.arrayBuffer();
                let t='';const u=new Uint8Array(b);for(let i=0;i<u.length;i+=32768)t+=String.fromCharCode(...u.subarray(i,i+32768));return btoa(t)}""", src)
            return base64.b64decode(b64)
        except Exception:
            r = self.ctx.request.get(src); return r.body()

    def generate(self, prompt: str, refs: list[str] | None = None) -> bytes:
        self.open()
        before = set(self.srcs())
        if refs and self.cfg.get("file_input"):
            self.page.set_input_files(self.cfg["file_input"], [str(r) for r in refs]); self.page.wait_for_timeout(2500)
        box = self.page.locator(self.cfg["prompt"]).first
        try: box.wait_for(state="visible", timeout=30000)
        except Exception: raise BrowserError(f"{self.site}: поле ввода не найдено (войдите в аккаунт или поправьте browser_sites.json)")
        box.click(); box.fill(prompt)
        if self.cfg.get("submit_selector"): self.page.click(self.cfg["submit_selector"])
        else: self.page.keyboard.press(self.cfg.get("submit", "Enter"))
        end = time.time() + self.cfg.get("timeout_sec", 240); stable, last = 0, -1
        while time.time() < end:
            self.page.wait_for_timeout(2000)
            new = [s for s in self.srcs() if s not in before]
            if len(new) >= self.cfg.get("min_new_images", 1):
                stable = stable + 1 if len(new) == last else 0; last = len(new)
                if stable >= 2: return self.fetch(new[0])      # число картинок перестало расти
            else: self._limit()
        raise BrowserError(f"{self.site}: картинка не появилась за {self.cfg.get('timeout_sec')} с")

    def close(self):
        try: self.ctx.close()
        except Exception: pass

def get(site: str, account: str = "main") -> Session:
    k = (site, account)
    if k not in _sessions: _sessions[k] = Session(site, account)
    return _sessions[k]

def close_all():
    global _pw
    for s in _sessions.values(): s.close()
    _sessions.clear()
    if _pw:
        try: _pw.stop()
        except Exception: pass
        _pw = None

if __name__ == "__main__":
    cmd, site = sys.argv[1], sys.argv[2]; acc = sys.argv[3] if len(sys.argv) > 3 else "main"
    s = Session(site, acc, headless=(cmd == "check" and C.env("BROWSER_HEADLESS", "0") == "1"))
    s.open(force=True)
    if cmd == "login":
        input(f"Войдите в аккаунт в открывшемся окне ({site}/{acc}) и нажмите Enter здесь…")
    else:
        ok = s.page.locator(s.cfg["prompt"]).first.is_visible(timeout=15000) if s.page.locator(s.cfg["prompt"]).count() else False
        print("поле ввода найдено" if ok else "поле ввода НЕ найдено: войдите (login) или поправьте browser_sites.json")
    s.close()
