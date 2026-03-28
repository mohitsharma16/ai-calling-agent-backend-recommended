import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.config import settings

logger = logging.getLogger(__name__)

engine = create_async_engine(settings.DATABASE_URL, echo=True, future=True)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def init_models():
    from app.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def migrate_faq_uniqueness():
    """
    Migrate FAQ uniqueness from `intent` to (`intent`, `language`) for SQLite DBs.
    Safe no-op if already migrated.
    """
    if not settings.DATABASE_URL.startswith("sqlite"):
        return

    async with engine.begin() as conn:
        table_sql_result = await conn.execute(
            text("SELECT sql FROM sqlite_master WHERE type='table' AND name='faqs'")
        )
        table_sql = table_sql_result.scalar()
        if not table_sql:
            return

        normalized_sql = table_sql.upper()
        already_migrated = (
            "UNIQUE (INTENT, LANGUAGE)" in normalized_sql
            or "UNIQUE(INTENT,LANGUAGE)" in normalized_sql
        )
        if already_migrated:
            return

        logger.info("Migrating FAQ uniqueness to composite (intent, language)")

        await conn.execute(text("ALTER TABLE faqs RENAME TO faqs_old"))
        await conn.execute(
            text(
                """
                CREATE TABLE faqs (
                    id INTEGER NOT NULL PRIMARY KEY,
                    intent VARCHAR(128),
                    question TEXT,
                    answer TEXT,
                    language VARCHAR(10),
                    is_active BOOLEAN,
                    keywords JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT uq_faq_intent_language UNIQUE (intent, language)
                )
                """
            )
        )
        await conn.execute(
            text(
                """
                INSERT INTO faqs (
                    id, intent, question, answer, language, is_active, keywords, created_at, updated_at
                )
                SELECT
                    id, intent, question, answer, language, is_active, keywords, created_at, updated_at
                FROM faqs_old
                """
            )
        )
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_faqs_id ON faqs (id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_faqs_intent ON faqs (intent)"))
        await conn.execute(text("DROP TABLE faqs_old"))
