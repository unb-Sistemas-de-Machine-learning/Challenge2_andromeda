"""Explicit, additive schema creation for local development; never on app import."""

from app.core.config import Settings
from app.database import models  # noqa: F401
from app.database.connection import Base, make_engine


def main():
    engine = make_engine(Settings().database_url)
    try:
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()
    print("Tabelas de importação criadas/verificadas.")


if __name__ == "__main__":
    main()
