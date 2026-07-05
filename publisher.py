import logging

from pyrogram import Client
from pyrogram.enums import ParseMode

import db
from config import TARGET_CHANNEL

log = logging.getLogger("publisher")


async def publish_digest(client: Client, digest_text: str, used_candidates: list[dict]):
    if not digest_text.strip():
        log.info("Нет достойного контента в этом цикле — публикация пропущена")
        return

    await client.send_message(
        TARGET_CHANNEL,
        digest_text,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=False,
    )
    await db.log_digest(digest_text)

    for c in used_candidates:
        await db.mark_posted(c["source"], c["msg_id"])

    log.info(f"Опубликован дайджест из {len(used_candidates)} новостей")
