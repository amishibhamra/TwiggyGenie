from sqlalchemy import inspect

from backend.database.connection import Base, engine
from backend.database import models


def initialize_database():

    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)

    tables = inspector.get_table_names()

    print("=" * 50)
    print("TWIGGY GENIE DATABASE")
    print("=" * 50)

    print("Database initialized successfully.")
    print(f"Total tables: {len(tables)}")

    for index, table in enumerate(tables, start=1):
        print(f"{index}. {table}")

    print("=" * 50)


if __name__ == "__main__":
    initialize_database()