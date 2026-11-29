from __future__ import annotations

import logging

import app.models.entities  # noqa: F401
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import User

logger = logging.getLogger(__name__)

def init_db() -> None:
    """Ensure all database tables exist and optionally seed default demo data if enabled."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.is_production:
        Base.metadata.create_all(bind=engine)
        # Normalize legacy SQLite enum casing if any
        if "sqlite" in settings.database_url:
            from sqlalchemy import text
            with engine.connect() as conn:
                for table, col in [
                    ("users", "role"),
                    ("applications", "status"),
                    ("jobs", "status"),
                    ("resumes", "processing_status"),
                    ("resumes", "needs_attention_reason"),
                ]:
                    try:
                        conn.execute(text(f"UPDATE {table} SET {col} = lower({col}) WHERE {col} IS NOT NULL"))
                        conn.commit()
                    except Exception:
                        pass
    else:
        logger.info("Production mode: schema migrations are managed via Alembic; skipping create_all.")
        return

    if not settings.auto_seed_demo_data:
        logger.debug("Database auto-seeding is disabled (auto_seed_demo_data=False).")
        return

    db = SessionLocal()
    try:
        user_count = db.query(User).count()
        if user_count == 0:
            logger.info("Database is empty and auto_seed_demo_data is enabled. Running development seed...")
            from seed import seed_database
            seed_database()
            logger.info("Database auto-seeded successfully!")
    except Exception as e:
        logger.warning(f"Database auto-init check encountered error: {e}")
    finally:
        db.close()

