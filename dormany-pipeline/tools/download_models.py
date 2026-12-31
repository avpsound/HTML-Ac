"""Скачивает модели для генерации картинок в папку ComfyUI (или SimpleGen, если он использует ту же структуру models/).
  python tools/download_models.py --dir "D:\\ComfyUI\\models" --presets sdxl,flux-schnell-fp8
  python tools/download_models.py --list
Докачивает оборванные загрузки, пропускает уже скачанное. Токен Hugging Face нужен только для закрытых моделей (HF_TOKEN)."""
import argparse, os, sys
from pathlib import Path
import requests

HF = "https://huggingface.co"
PRESETS = {
    # RTX 4070 Super (12 ГБ): SDXL влезает целиком; Flux schnell fp8 работает с выгрузкой в RAM (желательно 32 ГБ ОЗУ)
    "sdxl": [("stabilityai/stable-diffusion-xl-base-1.0", "sd_xl_base_1.0.safetensors", "checkpoints", 6.9)],
    "flux-schnell-fp8": [("Comfy-Org/flux1-schnell", "flux1-schnell-fp8.safetensors", "checkpoints", 17.2)],
    # для workflow с раздельными загрузчиками (UNETLoader + DualCLIPLoader), по умолчанию не нужны:
    "flux-encoders": [("comfyanonymous/flux_text_encoders", "clip_l.safetensors", "clip", 0.25),
                      ("comfyanonymous/flux_text_encoders", "t5xxl_fp8_e4m3fn.safetensors", "clip", 4.9)],
}

def fetch(repo, fname, dest: Path):
    url = f"{HF}/{repo}/resolve/main/{fname}"
    h = {"Authorization": f"Bearer {os.getenv('HF_TOKEN')}"} if os.getenv("HF_TOKEN") else {}
    head = requests.head(url, headers=h, allow_redirects=True, timeout=60)
    if head.status_code in (401, 403): sys.exit(f"{repo}: нужен токен и принятая лицензия (HF_TOKEN)")
    head.raise_for_status(); total = int(head.headers["Content-Length"])
    if dest.exists() and dest.stat().st_size == total: print(f"  уже есть: {dest.name}"); return
    part = dest.with_suffix(dest.suffix + ".part"); have = part.stat().st_size if part.exists() else 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers={**h, **({"Range": f"bytes={have}-"} if have else {})}, stream=True, timeout=60) as r:
        r.raise_for_status()
        if have and r.status_code != 206: have = 0                     # сервер не умеет докачку — начинаем заново
        with open(part, "ab" if have else "wb") as f:
            done, last = have, 0
            for chunk in r.iter_content(8 << 20):
                f.write(chunk); done += len(chunk)
                if done - last > 256 << 20 or done == total: print(f"  {dest.name}: {done/1e9:.1f}/{total/1e9:.1f} ГБ", flush=True); last = done
    if part.stat().st_size != total: sys.exit(f"{dest.name}: размер не сошёлся, запустите ещё раз (докачает)")
    part.rename(dest)

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--dir", help="папка models у ComfyUI"); a.add_argument("--presets", default="sdxl,flux-schnell-fp8")
    a.add_argument("--list", action="store_true"); a.add_argument("--dry-run", action="store_true")
    a = a.parse_args()
    if a.list:
        for k, v in PRESETS.items(): print(k, f"~{sum(x[3] for x in v):.1f} ГБ", [x[1] for x in v])
        return
    if not a.dir: sys.exit("укажите --dir (папка models у ComfyUI)")
    names = [p.strip() for p in a.presets.split(",") if p.strip()]
    for n in names:
        if n not in PRESETS: sys.exit(f"нет пресета {n}; доступны: {', '.join(PRESETS)}")
    print(f"всего ~{sum(x[3] for n in names for x in PRESETS[n]):.1f} ГБ, свободное место на диске нужно с запасом")
    for n in names:
        for repo, fname, sub, gb in PRESETS[n]:
            dest = Path(a.dir) / sub / fname; print(f"[{n}] {fname} (~{gb} ГБ) → {dest}")
            if not a.dry_run: fetch(repo, fname, dest)

if __name__ == "__main__":
    main()
