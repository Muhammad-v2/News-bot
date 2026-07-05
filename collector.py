import logging
import random
import asyncio

from pyrogram import Client
from pyrogram.errors import FloodWait, UsernameNotOccupied, ChannelPrivate

import db
from config import MAX_CANDIDATES_PER_CYCLE

log = logging.getLogger("collector")


async def collect_candidates(client: Client):
    """
    Проходит по активным каналам-источникам, забирает новые сообщения
    (те, что появились после last_checked_msg_id и ещё не были опубликованы),
    возвращает список кандидатов для дайджеста.
    """
    channels = await db.get_active_channels()
    candidates = []

    for row in channels:
        if len(candidates) >= MAX_CANDIDATES_PER_CYCLE:
            break

        username = row["username"]
        try:
            latest_id = 0
            async for msg in client.get_chat_history(username, limit=10):
                if not msg.text and not msg.caption:
                    continue
                text = msg.text or msg.caption
                if len(text) < 40:
                    continue  # слишком короткое, скорее всего не новость

                latest_id = max(latest_id, msg.id)

                if msg.id <= row["last_checked_msg_id"]:
                    continue
                if await db.is_posted(username, msg.id):
                    continue

                candidates.append({
                    "source": username,
                    "source_title": row["title"],
                    "msg_id": msg.id,
                    "text": text,
                    "link": f"https://t.me/{username}/{msg.id}",
                })

            if latest_id > row["last_checked_msg_id"]:
                await db.update_last_checked(username, latest_id)

        except FloodWait as e:
            log.warning(f"FloodWait {e.value}s при чтении @{username}, ждём")
            await asyncio.sleep(e.value)
        except (UsernameNotOccupied, ChannelPrivate):
            log.info(f"Канал @{username} недоступен, отключаю как источник")
            await db.deactivate_channel(username)
        except Exception as e:
            log.warning(f"Ошибка чтения @{username}: {e}")

        # анти-бан: рандомная пауза между чтением каналов
        await asyncio.sleep(random.uniform(1.5, 4))

    return candidates
