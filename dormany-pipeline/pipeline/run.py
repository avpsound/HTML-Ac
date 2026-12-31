import argparse, json
from pathlib import Path
from . import stages as S, config as C

ORDER = ["script", "voice", "shots", "motion", "edit", "thumb"]

def run_project(name: str, topic: str = "", fmt: str = "long", only: str | None = None, subtitles: bool = True, template=None):
    pd = C.ROOT / "projects" / name; pd.mkdir(parents=True, exist_ok=True)
    for st in ([only] if only else ORDER):
        print(f"[{st}]", flush=True)
        if st == "script": S.script(pd, topic, fmt, template)
        elif st == "voice": S.voice(pd)
        elif st == "edit": S.edit(pd, fmt, subtitles)
        else: getattr(S, st)(pd, fmt)
    return pd

def main():
    a = argparse.ArgumentParser()
    a.add_argument("topic", nargs="?", default="")
    a.add_argument("--name", required=True)
    a.add_argument("--format", choices=["long", "short"], default="long")
    a.add_argument("--only"); a.add_argument("--no-subs", action="store_true")
    a = a.parse_args()
    print(f"LLM={C.LLM} TTS={C.TTS} IMAGES={C.IMAGES} ENCODER={C.ENCODER}")
    pd = run_project(a.name, a.topic, a.format, a.only, not a.no_subs)
    print("готово:", pd)

if __name__ == "__main__":
    main()
