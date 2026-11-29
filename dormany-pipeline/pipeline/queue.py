"""Очередь роликов (SQLite). Воркер берёт по одному, пишет статус и этап; пауза — файл-флаг."""
import json, re, sqlite3, time, traceback
from . import config as C
from .run import ORDER, run_project

DB = C.ROOT / "queue.db"
PAUSE = C.ROOT / "PAUSE"

def _db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, name TEXT, topic TEXT, fmt TEXT,
        subs INTEGER, status TEXT DEFAULT 'queued', stage TEXT DEFAULT '', error TEXT DEFAULT '', created REAL, updated REAL)""")
    return c

def add(topic: str, fmt: str = "long", subs: bool = True) -> int:
    c = _db(); slug = re.sub(r"\W+", "_", topic.lower())[:40].strip("_") or "video"
    n = c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] + 1
    cur = c.execute("INSERT INTO jobs(name,topic,fmt,subs,created,updated) VALUES(?,?,?,?,?,?)",
                    (f"{n:03d}_{slug}", topic, fmt, int(subs), time.time(), time.time())); c.commit(); return cur.lastrowid

def listing(limit=20): return [dict(r) for r in _db().execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,))]
def remove(jid): c = _db(); c.execute("DELETE FROM jobs WHERE id=? AND status='queued'", (jid,)); c.commit()
def front(jid): c = _db(); c.execute("UPDATE jobs SET created=0 WHERE id=? AND status='queued'", (jid,)); c.commit()
def pause(on=True): PAUSE.touch() if on else PAUSE.unlink(missing_ok=True)

def work_once(notify=print) -> bool:
    if PAUSE.exists(): return False
    c = _db(); j = c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created, id LIMIT 1").fetchone()
    if not j: return False
    c.execute("UPDATE jobs SET status='running', updated=? WHERE id=?", (time.time(), j["id"])); c.commit()
    try:
        # этапы по одному, чтобы писать прогресс
        for st in ORDER:
            c.execute("UPDATE jobs SET stage=?, updated=? WHERE id=?", (st, time.time(), j["id"])); c.commit()
            run_project(j["name"], j["topic"], j["fmt"], st, bool(j["subs"]))
        c.execute("UPDATE jobs SET status='done', stage='', updated=? WHERE id=?", (time.time(), j["id"])); c.commit()
        notify(f"Готово: {j['topic']} → projects/{j['name']}/final.mp4")
    except Exception as e:
        c.execute("UPDATE jobs SET status='failed', error=?, updated=? WHERE id=?", (f"{e}\n{traceback.format_exc()[-800:]}", time.time(), j["id"])); c.commit()
        notify(f"Ошибка в «{j['topic']}» на этапе {j['stage']}: {e}")
    return True

def worker(notify=print, poll=5):
    while True:
        if not work_once(notify): time.sleep(poll)

if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "work"
    if cmd == "add": print("job", add(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "long"))
    elif cmd == "list":
        for j in listing(): print(j["id"], j["status"], j["stage"], j["fmt"], j["topic"])
    elif cmd == "work": worker()
    elif cmd == "once": work_once()
