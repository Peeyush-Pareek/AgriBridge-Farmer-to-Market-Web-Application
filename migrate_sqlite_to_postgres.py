"""Copy AgriBridge SQLite records into the configured PostgreSQL database.

Run once from PowerShell after setting DATABASE_URL to Render's EXTERNAL
Database URL. The script is safe to rerun for the same IDs (it upserts by PK).
It never modifies the source SQLite file.
"""
import argparse
import os
import sqlite3
from datetime import date, datetime

import psycopg
from psycopg.rows import dict_row

TABLES = [
    "users", "farmers", "buyers", "vendors", "crops", "listings",
    "locality_prices", "orders", "order_items", "deliveries", "reviews"
]
PRIMARY_KEYS = {
    "users": "user_id", "farmers": "farmer_id", "buyers": "buyer_id",
    "vendors": "vendor_id", "crops": "crop_id", "listings": "product_id",
    "locality_prices": "price_id", "orders": "order_id",
    "order_items": "order_item_id", "deliveries": "delivery_id", "reviews": "review_id"
}
DATE_COLUMNS = {"available_date", "recorded_date"}
TIMESTAMP_COLUMNS = {"created_at", "assigned_at"}


def convert_value(column, value):
    if value is None:
        return None
    if column in DATE_COLUMNS and isinstance(value, str):
        return date.fromisoformat(value[:10])
    if column in TIMESTAMP_COLUMNS and isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlite", default="agribridge.db", help="Path to the source SQLite database")
    args = parser.parse_args()

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise SystemExit("DATABASE_URL is not set. Set it to your Render EXTERNAL Database URL first.")
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    if not os.path.isfile(args.sqlite):
        raise SystemExit(f"SQLite file not found: {args.sqlite}")

    source = sqlite3.connect(args.sqlite)
    source.row_factory = sqlite3.Row
    target = psycopg.connect(database_url, row_factory=dict_row, sslmode="require", connect_timeout=20)

    try:
        with target:
            for table in TABLES:
                rows = source.execute(f'SELECT * FROM "{table}"').fetchall()
                if not rows:
                    print(f"{table}: 0 rows (nothing to copy)")
                    continue
                columns = rows[0].keys()
                pk = PRIMARY_KEYS[table]
                col_sql = ", ".join(f'"{c}"' for c in columns)
                placeholders = ", ".join(["%s"] * len(columns))
                update_cols = [c for c in columns if c != pk]
                if update_cols:
                    conflict = f'ON CONFLICT ("{pk}") DO UPDATE SET ' + ", ".join(
                        f'"{c}" = EXCLUDED."{c}"' for c in update_cols
                    )
                else:
                    conflict = f'ON CONFLICT ("{pk}") DO NOTHING'
                sql = f'INSERT INTO "{table}" ({col_sql}) VALUES ({placeholders}) {conflict}'
                for row in rows:
                    values = [convert_value(c, row[c]) for c in columns]
                    target.execute(sql, values)
                print(f"{table}: copied {len(rows)} row(s)")

            # Move each generated identity sequence past the imported IDs.
            for table, pk in PRIMARY_KEYS.items():
                target.execute(
                    "SELECT setval(pg_get_serial_sequence(%s, %s), "
                    "COALESCE((SELECT MAX(" + f'"{pk}"' + ") FROM " + f'"{table}"' + "), 1), "
                    "EXISTS(SELECT 1 FROM " + f'"{table}"' + "))",
                    (f"public.{table}", pk)
                )
        print("\nMigration completed. Source SQLite database was not changed.")
    finally:
        target.close()
        source.close()


if __name__ == "__main__":
    main()
