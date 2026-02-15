import os

from sqlalchemy import create_engine, text

from models import Base


def main() -> None:
    database_url = os.getenv("PG_URL")
    if not database_url:
        raise RuntimeError("PG_URL is required")

    try:
        engine = create_engine(database_url, future=True)
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            print("Postgres connection OK:", result.scalar_one())

        Base.metadata.create_all(engine)
        print("Tables synced: users, routes, coordinates")
    except Exception as error:
        print("Postgres connection failed:", error)


if __name__ == "__main__":
    main()
