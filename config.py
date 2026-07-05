import os

# --- Telegram (Pyrogram userbot) ---
API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]

# Вариант 1 (рекомендуется): строка сессии в переменной окружения
SESSION_STRING = os.environ.get("SESSION_STRING", "")

# Вариант 2: файл сессии .session, лежащий в корне проекта
# (если используешь файл — просто оставь SESSION_STRING пустым)
SESSION_NAME = os.environ.get("SESSION_NAME", "news_userbot")

# --- Бот-приёмщик session-файла (отдельный маленький бот через BotFather) ---
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))  # твой Telegram user id

# Канал, куда постим дайджесты. Можно указать @username или числовой id (-100...)
TARGET_CHANNEL = os.environ["TARGET_CHANNEL"]

# --- Anthropic (Claude) ---
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")

# --- Postgres (Neon.tech) ---
DATABASE_URL = os.environ["DATABASE_URL"]  # postgres://user:pass@host/db

# --- Темы для автопоиска каналов-источников ---
# через запятую в env TOPICS, например: "технологии,мировые новости,бизнес,наука,крипта"
TOPICS = [t.strip() for t in os.environ.get(
    "TOPICS", "технологии,мировые новости,бизнес,наука,крипта"
).split(",") if t.strip()]

# Минимум подписчиков, чтобы канал считался источником (фильтр от мусорных каналов)
MIN_SUBSCRIBERS = int(os.environ.get("MIN_SUBSCRIBERS", "3000"))

# Сколько новых каналов добавлять максимум за один прогон discovery (анти-бан)
MAX_NEW_CHANNELS_PER_RUN = int(os.environ.get("MAX_NEW_CHANNELS_PER_RUN", "5"))

# Как часто искать новые каналы-источники (в часах)
DISCOVERY_INTERVAL_HOURS = int(os.environ.get("DISCOVERY_INTERVAL_HOURS", "6"))

# Как часто публиковать дайджест (в минутах)
POST_INTERVAL_MINUTES = int(os.environ.get("POST_INTERVAL_MINUTES", "30"))

# Сколько постов-кандидатов максимум собираем за один цикл (защита от перегруза)
MAX_CANDIDATES_PER_CYCLE = int(os.environ.get("MAX_CANDIDATES_PER_CYCLE", "40"))

# Сколько новостей включать в один дайджест
DIGEST_SIZE = int(os.environ.get("DIGEST_SIZE", "4"))
