import argparse
from pathlib import Path
from . import stages as S

ORDER = ["script", "voice", "shots", "motion", "edit", "thumb"]

def main():
    a = argparse.ArgumentParser()
    a.add_argument("topic", nargs="?", default="")
    a.add_argument("--name", required=True)
    a.add_argument("--format", choices=["long", "short"], default="long")
    a.add_argument("--only")
    a = a.parse_args()
    pd = Path(__file__).resolve().parent.parent / "projects" / a.name
    pd.mkdir(parents=True, exist_ok=True)
    for st in ([a.only] if a.only else ORDER):
        print(f"[{st}]")
        fn = getattr(S, st)
        fn(pd, a.topic, a.format) if st == "script" else fn(pd)

if __name__ == "__main__":
    main()
