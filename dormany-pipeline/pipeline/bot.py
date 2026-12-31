"""Telegram-пульт: бот работает на ПК (long polling), очередь выполняет воркер в фоне.
Команды: /new <тема> | /short <тема> | /status | /queue | /pause | /resume | /remove <id> | /first <id>"""
import threading
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from . import config as C, queue as Q

OWNER = int(C.env("TELEGRAM_OWNER_ID", "0"))   # только вы управляете ботом

def guard(fn):
    async def w(u: Update, c: ContextTypes.DEFAULT_TYPE):
        if OWNER and u.effective_user.id != OWNER: return
        await fn(u, c)
    return w

@guard
async def new(u, c, fmt="long"):
    t = " ".join(c.args)
    if not t: return await u.message.reply_text("Напишите тему: /new Тема ролика")
    await u.message.reply_text(f"В очереди #{Q.add(t, fmt)}: {t}")

@guard
async def short(u, c): await new(u, c, "short")

@guard
async def queue(u, c):
    rows = Q.listing(10)
    await u.message.reply_text("\n".join(f"#{r['id']} {r['status']} {r['stage']} · {r['topic']}" for r in rows) or "Пусто")

@guard
async def pause(u, c): Q.pause(True); await u.message.reply_text("Пауза (текущий ролик дорабатывает этап)")
@guard
async def resume(u, c): Q.pause(False); await u.message.reply_text("Продолжаю")
@guard
async def remove(u, c): Q.remove(int(c.args[0])); await u.message.reply_text("Убрал")
@guard
async def first(u, c): Q.front(int(c.args[0])); await u.message.reply_text("В начало")

def main():
    app = Application.builder().token(C.env("TELEGRAM_BOT_TOKEN")).build()
    for n, f in [("new", new), ("short", short), ("queue", queue), ("status", queue), ("pause", pause),
                 ("resume", resume), ("remove", remove), ("first", first)]:
        app.add_handler(CommandHandler(n, f))
    chat = int(C.env("TELEGRAM_OWNER_ID", "0"))
    def notify(msg):
        if chat:
            import requests
            requests.post(f"https://api.telegram.org/bot{C.env('TELEGRAM_BOT_TOKEN')}/sendMessage",
                          json={"chat_id": chat, "text": msg}, timeout=15)
    threading.Thread(target=Q.worker, args=(notify,), daemon=True).start()
    app.run_polling()

if __name__ == "__main__":
    main()
