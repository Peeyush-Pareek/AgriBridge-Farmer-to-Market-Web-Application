# AgriBridge — upgraded prototype

A Flask + SQLite academic prototype for a farmer-to-market marketplace with separate Farmer, Buyer and Delivery Vendor roles.

## Included in this build
- Role-based registration and login; password hashes are stored instead of plain-text passwords.
- Separate Farmer, Buyer and Vendor dashboards.
- Normalized relational schema with primary/foreign keys: `users`, `farmers`, `buyers`, `vendors`, `crops`, `listings`, `orders`, `order_items`, `locality_prices`, `deliveries`, `reviews`.
- Unique product, farmer, buyer, vendor and order IDs.
- Buyer order items keep `farmer_id` and the `unit_price` at the time of ordering, so past orders remain traceable if listing prices later change.
- Farmer listing management and buyer order accept/reject.
- Locality reference prices (clearly labelled illustrative demo data).
- Supplier search by crop/locality, farmer rating display (rating starts as “New”), pickup/delivery choice, vendor fee/capacity comparison and delivery status updates.
- JSON endpoints: `/api/health`, `/api/listings`, `/api/orders`.

## Run on Windows (VS Code terminal)
1. Extract this ZIP to a new folder, e.g. `C:\Users\<your-user>\Downloads\AgriBridge_V2`.
2. Open that folder in VS Code and select **Terminal → New Terminal**.
3. Run:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python app.py
   ```
   If PowerShell blocks activation, run `py -m pip install -r requirements.txt` and `py app.py` without activating the environment.
4. Open `http://127.0.0.1:5000`.
5. Register one account for each role. Use a different email address for each account and a password of at least 8 characters.

The SQLite database `agribridge.db` is created automatically in the same folder on first run. Stop the server with Ctrl+C.

## Suggested demo flow
1. Register a farmer account and add tomatoes (or another crop).
2. Register a vendor account and set its service area, delivery fee and capacity.
3. Register a buyer account, search for the crop and place a pickup order.
4. Place another order using delivery and choose a vendor.
5. Log back in as the farmer to accept/reject the buyer request; log in as the vendor to update delivery status.
6. Visit `/api/listings`, `/api/orders` and `/api/health` to demonstrate the JSON API.

## Notes and limitations
- This is a review/demo prototype, not production-ready software. Change `app.secret_key` and use HTTPS before deployment.
- Locality reference prices are **illustrative demo data**, not live market prices. Replace them with a reliable, dated market-price source before making real recommendations.
- Vendor distance/routing currently uses locality labels rather than a live road-routing API; vendor service-area matching is not yet geospatial.
- Ratings are displayed from the `reviews` table; the UI does not yet include a completed-order review form.
- There is no payment gateway, SMS/email notification, identity verification or live GPS tracking.
- The original prototype ZIP did not contain its previous `agribridge.db`; this build creates a new normalized database. Do not copy an old SQLite database into this folder without a deliberate migration.
