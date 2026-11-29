"""Мини-имитация ComfyUI для проверки бэкенда: /prompt, /history/<id>, /view."""
import io, json
from http.server import BaseHTTPRequestHandler, HTTPServer
from PIL import Image
STORE = {}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, o, code=200):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        wf = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["prompt"]
        sampler = next(n for n in wf.values() if n["class_type"] == "KSampler")
        assert isinstance(sampler["inputs"]["seed"], int), "метка __SEED__ не заменена"
        lat = next(n for n in wf.values() if "Latent" in n["class_type"])["inputs"]
        txt = next(n for n in wf.values() if n["class_type"] == "CLIPTextEncode")["inputs"]["text"]
        pid = f"p{len(STORE)}"; STORE[pid] = (lat["width"], lat["height"], txt); self._j({"prompt_id": pid})
    def do_GET(self):
        if self.path.startswith("/history/"):
            pid = self.path.split("/")[-1]
            self._j({pid: {"outputs": {"9": {"images": [{"filename": pid + ".png", "subfolder": "", "type": "output"}]}}}} if pid in STORE else {})
        elif self.path.startswith("/view"):
            w, h, t = STORE["p0" if "p0" in self.path else list(STORE)[-1]]
            im = Image.new("RGB", (w, h), (30, 90, 160)); b = io.BytesIO(); im.save(b, "PNG")
            self.send_response(200); self.send_header("Content-Type", "image/png"); self.end_headers(); self.wfile.write(b.getvalue())
HTTPServer(("127.0.0.1", 8199), H).serve_forever()
