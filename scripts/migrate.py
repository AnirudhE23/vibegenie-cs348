"""Apply one checked-in migration with an all-or-nothing transaction."""

import argparse
from contextlib import closing
from pathlib import Path

import psycopg2


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", choices=sorted(path.name for path in MIGRATIONS.glob("*.sql")))
    args = parser.parse_args()

    try:
        from database import db

        statement = (MIGRATIONS / args.file).read_text(encoding="utf-8")
        with closing(psycopg2.connect(**db.connection_params, connect_timeout=15)) as conn:
            with conn, conn.cursor() as cursor:
                cursor.execute("SET LOCAL lock_timeout = '5s'")
                cursor.execute(statement)
    except (psycopg2.Error, OSError, ValueError) as error:
        print(f"{args.file}: {type(error).__name__}")
        return 1
    print(f"{args.file}: applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
