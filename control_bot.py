"""
Бот-пульт управления (обычный Telegram-бот через BotFather, НЕ юзербот).
Пишешь ему в личке — он:
  - принимает .session файл и сохраняет для юзербота
  - показывает статус (сколько источников, когда был последний пост)
  - ставит на паузу / снимает с паузы автопостинг
  - публикует дайджест прямо сейчас, не дожидаясь расписания
  - управляет списком тем для поиска источников

Запускать как ОТДЕЛЬНЫЙ сервис на Railway (не тот же процесс, что main.py).
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties

import db
from config import BOT_TOKEN, OWNER_ID, SESSION_NAME

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("control_bot")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

HELP_TEXT = (
    "<b>Команды:</b>\n"
    "/status — статус бота и статистика\n"
    "/pause — поставить автопостинг на паузу\n"
    "/resume — снять с паузы\n"
    "/post_now — опубликовать дайджест прямо сейчас\n"
    "/sources — список найденных каналов-источников\n"
    "/topics — список тем поиска\n"
    "/add_topic &lt;тема&gt; — добавить тему поиска\n"
    "/remove_topic &lt;тема&gt; — убрать тему поиска\n\n"
    "Также можешь прислать файл <code>.session</code> — я сохраню его для юзербота."
)


def _is_owner(message: Message) -> bool:
    return bool(message.from_user) and message.from_user.id == OWNER_ID


@dp.message(Command("start"))
async def start(message: Message):
    if not _is_owner(message):
        await message.answer("Этот бот приватный, доступ только владельцу.")
        log.warning(f"Попытка доступа от чужого id: {message.from_user.id if message.from_user else '?'}")
        return
    await message.answer("Привет! Я пульт управления новостным ботом.\n\n" + HELP_TEXT)


@dp.message(Command("help"))
async def help_cmd(message: Message):
    if not _is_owner(message):
        return
    await message.answer(HELP_TEXT)


@dp.message(F.document)
async def handle_document(message: Message):
    if not _is_owner(message):
        await message.answer("Этот бот приватный, доступ только владельцу.")
        return

    doc = message.document
    if not doc.file_name or not doc.file_name.endswith(".session"):
        await message.answer(
            "Это не похоже на .session файл. Пришли файл с расширением именно <code>.session</code>"
        )
        return

    tg_file = await bot.get_file(doc.file_id)
    file_bytes_io = await bot.download_file(tg_file.file_path)
    data = file_bytes_io.read()

    await db.save_session_file(SESSION_NAME, data)

    await message.answer(
        "✅ Файл сессии сохранён.\n\n"
        "Теперь перезапусти (Redeploy) сервис новостного бота — "
        "он загрузит эту сессию из базы автоматически при старте."
    )
    log.info(f"Session file saved by owner, size={len(data)} bytes")


@dp.message(Command("status"))
async def status(message: Message):
    if not _is_owner(message):
        return
    stats = await db.get_stats()
    paused = await db.is_paused()
    topics = await db.get_topics()

    last_post = stats["last_post_at"].strftime("%d.%m.%Y %H:%M") if stats["last_post_at"] else "ещё не было"

    text = (
        f"<b>Статус:</b> {'⏸ на паузе' if paused else '▶️ работает'}\n"
        f"<b>Источников активно:</b> {stats['active_sources']} (всего найдено: {stats['total_sources']})\n"
        f"<b>Опубликовано дайджестов:</b> {stats['total_posts']}\n"
        f"<b>Последний пост:</b> {last_post}\n"
        f"<b>Тем поиска:</b> {len(topics)} ({', '.join(topics) if topics else '—'})"
    )
    await message.answer(text)


@dp.message(Command("pause"))
async def pause(message: Message):
    if not _is_owner(message):
        return
    await db.set_paused(True)
    await message.answer("⏸ Автопостинг и поиск источников поставлены на паузу.")


@dp.message(Command("resume"))
async def resume(message: Message):
    if not _is_owner(message):
        return
    await db.set_paused(False)
    await message.answer("▶️ Бот снова работает по расписанию.")


@dp.message(Command("post_now"))
async def post_now(message: Message):
    if not _is_owner(message):
        return
    await db.request_trigger_now()
    await message.answer(
        "Запрос принят — юзербот опубликует дайджест в течение ~15 секунд, "
        "если найдёт что публиковать."
    )


@dp.message(Command("sources"))
async def sources(message: Message):
    if not _is_owner(message):
        return
    rows = await db.pool().fetch(
        "SELECT username, title, subscribers, active FROM discovered_channels "
        "ORDER BY subscribers DESC LIMIT 30"
    )
    if not rows:
        await message.answer("Источников пока не найдено.")
        return
    lines = []
    for r in rows:
        mark = "✅" if r["active"] else "❌"
        lines.append(f"{mark} @{r['username']} — {r['title']} ({r['subscribers']} подписчиков)")
    await message.answer("<b>Источники (топ-30 по подписчикам):</b>\n" + "\n".join(lines))


@dp.message(Command("topics"))
async def topics_cmd(message: Message):
    if not _is_owner(message):
        return
    topics = await db.get_topics()
    await message.answer(
        "<b>Темы поиска:</b>\n" + ("\n".join(f"• {t}" for t in topics) if topics else "—")
    )


@dp.message(Command("add_topic"))
async def add_topic_cmd(message: Message):
    if not _is_owner(message):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /add_topic крипта")
        return
    topic = parts[1].strip()
    await db.add_topic(topic)
    await message.answer(f"Тема добавлена: {topic}")


@dp.message(Command("remove_topic"))
async def remove_topic_cmd(message: Message):
    if not _is_owner(message):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /remove_topic крипта")
        return
    topic = parts[1].strip()
    removed = await db.remove_topic(topic)
    await message.answer(f"Тема удалена: {topic}" if removed else "Такой темы не было в списке.")


async def main():
    await db.init_db()
    log.info("Control bot запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
