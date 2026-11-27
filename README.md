# AgriBridge — PostgreSQL version for Render

This version keeps the existing Flask pages and role-based workflows while using Render PostgreSQL instead of SQLite.

## Included
- Flask app with Farmer, Buyer and Vendor dashboards.
- PostgreSQL schema with primary keys, foreign keys and unique constraints.
- `migrate_sqlite_to_postgres.py` to copy the existing `agribridge.db` records while preserving IDs.
- Render-compatible Gunicorn start command.

## IMPORTANT: Back up first
Keep the original `agribridge.db` in a safe folder. The migration script reads it and does not modify it. Do not delete the old SQLite database until the PostgreSQL app has been tested.

## 1. Install dependencies locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Create PostgreSQL tables on Render

Set `DATABASE_URL` in your Render Web Service Environment to the PostgreSQL **Internal Database URL**. Add a strong `SECRET_KEY` environment variable. The app creates its tables automatically on startup.

For a local migration run, use the PostgreSQL **External Database URL** in the local terminal as shown below. Do not commit either URL or put it in source code.

## 3. Migrate the existing SQLite data

Copy your original `agribridge.db` into this project folder (or pass its path). In PowerShell:

```powershell
$env:DATABASE_URL = "YOUR_RENDER_EXTERNAL_DATABASE_URL"
python migrate_sqlite_to_postgres.py --sqlite .\agribridge.db
```

The script copies records in foreign-key order and preserves IDs. It is safe to rerun for the same primary keys. It does not modify the SQLite file. After migration, verify counts in pgAdmin before switching traffic.

## 4. Configure Render Web Service

In Render → AgriBridge Web Service → Environment, set:
- `DATABASE_URL` = PostgreSQL **Internal Database URL** (not the external URL)
- `SECRET_KEY` = a long random secret value

Build Command:

```text
pip install -r requirements.txt
```

Start Command:

```text
gunicorn app:app --bind 0.0.0.0:$PORT
```

Deploy after the environment variables are saved.

## 5. Verify

Open:
- `/api/health` — should report `database: PostgreSQL` and `status: ok`.
- `/api/listings` — should return the migrated listings.
- `/api/orders` — should return orders if any exist.

In pgAdmin, refresh `Schemas → public → Tables`. The app schema includes `users`, `farmers`, `buyers`, `vendors`, `crops`, `listings`, `locality_prices`, `orders`, `order_items`, `deliveries`, and `reviews`.

## Important notes
- This migration preserves the schema and workflows in the supplied project; it does not add an AI price-prediction model. Locality reference prices seeded by the prototype are labelled illustrative demo data, not verified live market prices.
- The PostgreSQL database shown in Render's dashboard is on a free plan with an expiry notice. Check Render's current plan/retention policy and upgrade or export data before the displayed expiry date if you need continued persistence.
- Rotate any database password previously exposed in chat. Use the newly generated credentials/URL in Render Environment settings.
