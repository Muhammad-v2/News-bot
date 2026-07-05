"""
Запусти этот файл ЛОКАЛЬНО (в Termux/Pydroid, но НЕ на Railway/Render),
чтобы один раз авторизоваться в свой аккаунт и получить SESSION_STRING.

После авторизации скрипт сам пришлёт строку тебе в "Избранное" (Saved Messages),
чтобы её было удобно скопировать с телефона.

Установка перед запуском (в Termux):
    pkg install python
    pip install pyrogram tgcrypto
    python generate_session.py
"""

from pyrogram import Client

API_ID = 39326700
API_HASH = "81153f77544e5232414ef2143bea3d4f"

with Client("gen_session", api_id=API_ID, api_hash=API_HASH, in_memory=True) as app:
    session_string = app.export_session_string()

    # Отправляем строку в "Избранное" (Saved Messages) — "me" это специальный chat_id
    # для собственного аккаунта в Pyrogram/Telegram
    app.send_message(
        "me",
        f"🔑 Твоя SESSION_STRING для юзербота:\n\n<code>{session_string}</code>\n\n"
        f"Скопируй и вставь в Railway → Variables → SESSION_STRING.\n"
        f"⚠️ Никому не показывай — это полный доступ к аккаунту.",
        parse_mode="html",
    )

    print("\n✅ Готово! Строка сессии отправлена тебе в Избранное (Saved Messages) в Telegram.")
    print("Открой Telegram → Избранное → скопируй строку оттуда.\n")

    # На всякий случай выводим и в консоль тоже
    print("=== SESSION_STRING (на случай если сообщение не пришло) ===\n")
    print(session_string)
    print("\n=============================================================\n")
