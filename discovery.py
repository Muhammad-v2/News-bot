import asyncio
import logging
import random

from pyrogram import Client
from pyrogram.raw import functions, types as raw_types

import db
from config import MIN_SUBSCRIBERS, MAX_NEW_CHANNELS_PER_RUN

log = logging.getLogger("discovery")


async def _search_channels(client: Client, query: str):
    """
    Использует contacts.Search (тот же метод, что и поиск в самом Telegram)
    чтобы найти публичные каналы по ключевому слову.
    """
    result = await client.invoke(
        functions.contacts.Search(q=query, limit=25)
    )
    channels = []
    for chat in result.chats:
        if isinstance(chat, raw_types.Channel) and not chat.megagroup:
            # это broadcast-канал, а не супергруппа/чат
            username = getattr(chat, "username", None)
            if not username:
                continue
            channels.append({
                "username": username,
                "title": chat.title,
                "subscribers": getattr(chat, "participants_count", 0) or 0,
            })
    return channels


async def discover_new_channels(client: Client):
    """
    Проходит по списку тем, ищет каналы, фильтрует по количеству подписчиков
    и добавляет новые (ограниченное число за прогон, чтобы не спамить запросами).
    """
    added = 0
    topics = await db.get_topics()
    random.shuffle(topics)

    for topic in topics:
        if added >= MAX_NEW_CHANNELS_PER_RUN:
            break
        try:
            found = await _search_channels(client, topic)
        except Exception as e:
            log.warning(f"Поиск по теме '{topic}' не удался: {e}")
            continue

        for ch in found:
            if added >= MAX_NEW_CHANNELS_PER_RUN:
                break
            if ch["subscribers"] < MIN_SUBSCRIBERS:
                continue
            if await db.channel_exists(ch["username"]):
                continue

            await db.add_channel(
                username=ch["username"],
                title=ch["title"],
                topic=topic,
                subscribers=ch["subscribers"],
            )
            log.info(f"Добавлен новый источник: @{ch['username']} ({ch['subscribers']} подписчиков, тема: {topic})")
            added += 1

        # небольшая пауза между темами, чтобы не долбить API часто
        await asyncio.sleep(random.uniform(2, 5))

    return added
