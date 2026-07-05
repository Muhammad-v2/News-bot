import asyncpg
from config import DATABASE_URL

_pool: asyncpg.Pool | None = None


async def init_db():
    global _pool
    _pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)
    async with _pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS discovered_channels (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                title TEXT,
                topic TEXT,
                subscribers INT,
                active BOOLEAN DEFAULT TRUE,
                last_checked_msg_id BIGINT DEFAULT 0,
                added_at TIMESTAMP DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS posted_source_messages (
                id SERIAL PRIMARY KEY,
                source_username TEXT NOT NULL,
                source_msg_id BIGINT NOT NULL,
                posted_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(source_username, source_msg_id)
            );

            CREATE TABLE IF NOT EXISTS digest_log (
                id SERIAL PRIMARY KEY,
                content TEXT,
                posted_at TIMESTAMP DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS session_files (
                name TEXT PRIMARY KEY,
                data BYTEA NOT NULL,
                updated_at TIMESTAMP DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS topics (
                topic TEXT PRIMARY KEY
            );

            CREATE TABLE IF NOT EXISTS control_flags (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            """
        )

        # засеваем темы из конфига, только если таблица ещё пустая
        count = await conn.fetchval("SELECT COUNT(*) FROM topics")
        if count == 0:
            from config import TOPICS as DEFAULT_TOPICS
            for t in DEFAULT_TOPICS:
                await conn.execute(
                    "INSERT INTO topics (topic) VALUES ($1) ON CONFLICT DO NOTHING", t
                )
    return _pool


def pool() -> asyncpg.Pool:
    assert _pool is not None, "DB не инициализирована, вызови init_db() сначала"
    return _pool


# ---------- discovered_channels ----------

async def channel_exists(username: str) -> bool:
    row = await pool().fetchrow(
        "SELECT 1 FROM discovered_channels WHERE username = $1", username
    )
    return row is not None


async def add_channel(username: str, title: str, topic: str, subscribers: int):
    await pool().execute(
        """
        INSERT INTO discovered_channels (username, title, topic, subscribers)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (username) DO NOTHING
        """,
        username, title, topic, subscribers,
    )


async def get_active_channels():
    return await pool().fetch(
        "SELECT * FROM discovered_channels WHERE active = TRUE"
    )


async def update_last_checked(username: str, msg_id: int):
    await pool().execute(
        "UPDATE discovered_channels SET last_checked_msg_id = $1 WHERE username = $2",
        msg_id, username,
    )


async def deactivate_channel(username: str):
    await pool().execute(
        "UPDATE discovered_channels SET active = FALSE WHERE username = $1", username
    )


# ---------- posted_source_messages ----------

async def is_posted(source_username: str, source_msg_id: int) -> bool:
    row = await pool().fetchrow(
        "SELECT 1 FROM posted_source_messages WHERE source_username=$1 AND source_msg_id=$2",
        source_username, source_msg_id,
    )
    return row is not None


async def mark_posted(source_username: str, source_msg_id: int):
    await pool().execute(
        """
        INSERT INTO posted_source_messages (source_username, source_msg_id)
        VALUES ($1, $2)
        ON CONFLICT DO NOTHING
        """,
        source_username, source_msg_id,
    )


async def log_digest(content: str):
    await pool().execute(
        "INSERT INTO digest_log (content) VALUES ($1)", content
    )


# ---------- session_files ----------

async def save_session_file(name: str, data: bytes):
    await pool().execute(
        """
        INSERT INTO session_files (name, data, updated_at)
        VALUES ($1, $2, NOW())
        ON CONFLICT (name) DO UPDATE SET data = $2, updated_at = NOW()
        """,
        name, data,
    )


async def load_session_file(name: str):
    row = await pool().fetchrow("SELECT data FROM session_files WHERE name=$1", name)
    return row["data"] if row else None


# ---------- topics ----------

async def get_topics() -> list[str]:
    rows = await pool().fetch("SELECT topic FROM topics ORDER BY topic")
    return [r["topic"] for r in rows]


async def add_topic(topic: str):
    await pool().execute(
        "INSERT INTO topics (topic) VALUES ($1) ON CONFLICT DO NOTHING", topic
    )


async def remove_topic(topic: str) -> bool:
    result = await pool().execute("DELETE FROM topics WHERE topic=$1", topic)
    return result.endswith("1")


# ---------- control_flags ----------

async def get_flag(key: str, default: str = "") -> str:
    row = await pool().fetchrow("SELECT value FROM control_flags WHERE key=$1", key)
    return row["value"] if row else default


async def set_flag(key: str, value: str):
    await pool().execute(
        """
        INSERT INTO control_flags (key, value) VALUES ($1, $2)
        ON CONFLICT (key) DO UPDATE SET value = $2
        """,
        key, value,
    )


async def is_paused() -> bool:
    return await get_flag("paused", "0") == "1"


async def set_paused(paused: bool):
    await set_flag("paused", "1" if paused else "0")


async def pop_trigger_now() -> bool:
    """Проверяет флаг ручного запуска дайджеста и сразу сбрасывает его."""
    val = await get_flag("trigger_now", "0")
    if val == "1":
        await set_flag("trigger_now", "0")
        return True
    return False


async def request_trigger_now():
    await set_flag("trigger_now", "1")


# ---------- статистика для /status ----------

async def get_stats() -> dict:
    active_sources = await pool().fetchval(
        "SELECT COUNT(*) FROM discovered_channels WHERE active = TRUE"
    )
    total_sources = await pool().fetchval("SELECT COUNT(*) FROM discovered_channels")
    total_posts = await pool().fetchval("SELECT COUNT(*) FROM digest_log")
    last_post = await pool().fetchrow(
        "SELECT posted_at FROM digest_log ORDER BY posted_at DESC LIMIT 1"
    )
    return {
        "active_sources": active_sources,
        "total_sources": total_sources,
        "total_posts": total_posts,
        "last_post_at": last_post["posted_at"] if last_post else None,
    }
