import logging

from sqlalchemy import select, text

from app.db.models import Base, DEFAULT_USER_ID, User, UserProfile
from app.db.session import AsyncSessionLocal, engine

logger = logging.getLogger(__name__)


async def init_db() -> None:
    default_uid = str(DEFAULT_USER_ID)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

        # Idempotent column migrations for existing volumes
        await conn.execute(
            text("ALTER TABLE crawl_jobs ADD COLUMN IF NOT EXISTS depth INTEGER NOT NULL DEFAULT 0")
        )

        # Ensure default legacy user exists before backfilling foreign keys
        await conn.execute(
            text(
                "INSERT INTO users (id, auth_type, display_name, role) "
                "VALUES (:uid, 'anonymous', 'Default User', 'admin') "
                "ON CONFLICT (id) DO NOTHING"
            ),
            {"uid": default_uid},
        )

        # Migrate user_profile to per-user ownership (preserves existing id=1 profile!)
        await conn.execute(
            text("ALTER TABLE user_profile ADD COLUMN IF NOT EXISTS user_id UUID")
        )
        await conn.execute(
            text("UPDATE user_profile SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_uid},
        )
        await conn.execute(
            text("ALTER TABLE user_profile ALTER COLUMN user_id SET NOT NULL")
        )
        await conn.execute(
            text("CREATE UNIQUE INDEX IF NOT EXISTS ix_user_profile_user_id ON user_profile (user_id)")
        )
        # Ensure auto-increment sequence exists on user_profile.id for new rows
        await conn.execute(
            text(
                "DO $$ BEGIN "
                "IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'user_profile_id_seq') THEN "
                "CREATE SEQUENCE user_profile_id_seq; "
                "ALTER TABLE user_profile ALTER COLUMN id SET DEFAULT nextval('user_profile_id_seq'); "
                "END IF; "
                "PERFORM setval('user_profile_id_seq', COALESCE((SELECT MAX(id) FROM user_profile), 1)); "
                "END $$;"
            )
        )

        # Migrate saved_scholarships to per-user ownership
        await conn.execute(
            text("ALTER TABLE saved_scholarships ADD COLUMN IF NOT EXISTS user_id UUID")
        )
        await conn.execute(
            text("UPDATE saved_scholarships SET user_id = :uid WHERE user_id IS NULL"),
            {"uid": default_uid},
        )
        await conn.execute(
            text("ALTER TABLE saved_scholarships ALTER COLUMN user_id SET NOT NULL")
        )
        await conn.execute(
            text("ALTER TABLE saved_scholarships DROP CONSTRAINT IF EXISTS uq_saved_scholarship")
        )
        await conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_user_saved_scholarship "
                "ON saved_scholarships (user_id, scholarship_id)"
            )
        )
        await conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_saved_scholarships_user_id ON saved_scholarships (user_id)")
        )

        # Ensure HNSW indexes exist for fast cosine similarity search on bge-m3 (1024-dim)
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_scholarship_chunks_embedding_hnsw "
                "ON scholarship_chunks USING hnsw (embedding vector_cosine_ops)"
            )
        )
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_scholarships_embedding_hnsw "
                "ON scholarships USING hnsw (embedding vector_cosine_ops)"
            )
        )

    # Ensure default user has a profile row
    async with AsyncSessionLocal() as session:
        default_user = await session.get(User, DEFAULT_USER_ID)
        if default_user is None:
            session.add(User(id=DEFAULT_USER_ID, auth_type="anonymous", display_name="Default User", role="admin"))
            await session.flush()
        existing = (
            await session.execute(select(UserProfile).where(UserProfile.user_id == DEFAULT_USER_ID))
        ).scalar_one_or_none()
        if existing is None:
            session.add(UserProfile(user_id=DEFAULT_USER_ID))
            await session.commit()
            logger.info("Created default user profile.")
