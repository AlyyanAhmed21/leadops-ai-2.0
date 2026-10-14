"""Manual database connectivity check; run directly, not as a pytest test."""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

database_url = os.environ["DATABASE_URL"]
engine = create_engine(database_url, pool_pre_ping=True)

try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database(), current_user")
        )
        database, user = result.one()
        print(f"Connection successful: database={database}, user={user}")
except Exception as exc:
    print(f"Connection failed: {exc}")
    raise
finally:
    engine.dispose()