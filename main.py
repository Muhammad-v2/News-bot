import asyncio
import logging
import os

from pyrogram import Client
from apscheduler.schedulers.asyncio import AsyncIOScheduler

import db
from config import (
    API_ID, API_HASH, SESSION_STRING, SESSION_NAME,
    POST_INTERVAL_MINUTES, DISCOVERY_INTERVAL_HOURS,
)
from discovery import discover_new_channels
from collector import collect_candidates
from summarizer import build_digest
from publisher import publish_digest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("main")

app: Client | None = None


async def build_client() -> Client:
    if SESSION_STRING:
        log.info("Авторизация через SESSION_STRING")
        return Client(
            "news_userbot",
            api_id=API_ID,
            api_hash=API_HASH,
            session_string=SESSION_STRING,
            in_memory=True,
        )

    session_path = f"{SESSION_NAME}.session"
    if not os.path.exists(session_path):
        log.info("Локального session-файла нет, пробую загрузить из базы данных...")
        data = await db.load_session_file(SESSION_NAME)
        if not data:
            raise RuntimeError(
                "Нет ни SESSION_STRING, ни файла сессии в базе данных.\n"
                "Отправь .session файл боту-приёмщику (session_bot.py) в Telegram, "
                "затем перезапусти этот сервис."
            )
        with open(session_path, "wb") as f:
            f.write(data)
        log.info("Session-файл загружен из базы данных и сохранён локально")

    return Client(SESSION_NAME, api_id=API_ID, api_hash=API_HASH)


async def discovery_job():
    if await db.is_paused():
        log.info("Бот на паузе — discovery пропущен")
        return
    log.info("Запуск поиска новых каналов-источников...")
    try:
        added = await discover_new_channels(app)
        log.info(f"Discovery завершён, добавлено новых каналов: {added}")
    except Exception:
        log.exception("Ошибка в discovery_job")


async def digest_job():
    if await db.is_paused():
        log.info("Бот на паузе — публикация пропущена")
        return
    log.info("Запуск цикла сбора и публикации дайджеста...")
    try:
        candidates = await collect_candidates(app)
        log.info(f"Собрано кандидатов: {len(candidates)}")
        if not candidates:
            return

        digest_text, used_indices = build_digest(candidates)
        used_candidates = [candidates[i] for i in used_indices if 0 <= i < len(candidates)]

        await publish_digest(app, digest_text, used_candidates)
    except Exception:
        log.exception("Ошибка в digest_job")


async def trigger_watcher():
    """Каждые 15 секунд проверяет, не попросили ли через бота-пульт
    опубликовать дайджест прямо сейчас (команда /post_now)."""
    while True:
        try:
            if await db.pop_trigger_now():
                log.info("Получена команда ручного запуска дайджеста (/post_now)")
                await digest_job()
        except Exception:
            log.exception("Ошибка в trigger_watcher")
        await asyncio.sleep(15)


async def main():
    global app
    await db.init_db()
    app = await build_client()
    await app.start()
    log.info("Userbot запущен")

    scheduler = AsyncIOScheduler()
    scheduler.add_job(digest_job, "interval", minutes=POST_INTERVAL_MINUTES, next_run_time=None)
    scheduler.add_job(discovery_job, "interval", hours=DISCOVERY_INTERVAL_HOURS)
    scheduler.start()

    # первый прогон сразу при старте, дальше по расписанию
    await discovery_job()
    await digest_job()

    asyncio.create_task(trigger_watcher())

    log.info(f"Планировщик запущен: дайджест каждые {POST_INTERVAL_MINUTES} мин, "
             f"поиск источников каждые {DISCOVERY_INTERVAL_HOURS} ч")

    await asyncio.Event().wait()  # держим процесс живым


if __name__ == "__main__":
    asyncio.run(main())
