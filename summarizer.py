import json
import logging

from anthropic import Anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, DIGEST_SIZE

log = logging.getLogger("summarizer")

client = Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Ты — редактор новостного Telegram-канала-агрегатора.
Тебе дают список сырых постов из разных каналов-источников.
Твоя задача:
1. Убрать дубликаты и малоинтересные/рекламные посты.
2. Выбрать самые важные и интересные новости (не больше {n}).
3. Переписать каждую новость СВОИМИ словами (кратко, 1-3 предложения, без копирования исходного текста дословно).
4. Оформить как единый пост для канала: с эмодзи-заголовком к каждой новости, четкой структурой, ссылкой на источник в конце каждого пункта в формате "Источник" (текст ссылки, не URL целиком).

Отвечай СТРОГО в формате JSON, без markdown-обёртки, без пояснений:
{{
  "digest_text": "готовый текст поста для Telegram (с эмодзи, переносами строк, HTML-разметкой <b></b> для заголовков)",
  "used_indices": [0, 2, 5]
}}
used_indices — индексы (из входного списка, начиная с 0) постов, которые вошли в дайджест.
Если среди присланных постов нет ничего достойного публикации, верни "digest_text": "" и пустой used_indices.
""".format(n=DIGEST_SIZE)


def build_digest(candidates: list[dict]) -> tuple[str, list[int]]:
    """
    candidates: список dict с ключами source, source_title, msg_id, text, link
    Возвращает (готовый_текст_поста, [индексы использованных кандидатов])
    """
    if not candidates:
        return "", []

    items_for_prompt = [
        {"index": i, "source": c["source_title"] or c["source"], "text": c["text"][:800]}
        for i, c in enumerate(candidates)
    ]

    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": json.dumps(items_for_prompt, ensure_ascii=False)}
        ],
    )

    raw = "".join(block.text for block in message.content if block.type == "text").strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(raw)
        return parsed.get("digest_text", ""), parsed.get("used_indices", [])
    except Exception as e:
        log.error(f"Не удалось распарсить ответ Claude: {e}\nОтвет был: {raw[:500]}")
        return "", []
