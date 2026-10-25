from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "agribridge-review-demo-key"
DB_PATH = Path(__file__).with_name("agribridge.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_name TEXT NOT NULL,
                crop TEXT NOT NULL,
                quantity REAL NOT NULL CHECK(quantity > 0),
                unit TEXT NOT NULL DEFAULT 'kg',
                price REAL NOT NULL CHECK(price >= 0),
                location TEXT NOT NULL,
                available_date TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL,
                buyer_name TEXT NOT NULL,
                quantity REAL NOT NULL CHECK(quantity > 0),
                status TEXT NOT NULL DEFAULT 'Requested',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(listing_id) REFERENCES listings(id)
            )
        """)
        count = db.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        if count == 0:
            db.executemany("""
                INSERT INTO listings
                (farmer_name, crop, quantity, unit, price, location, available_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                ("Ramesh Naik", "Tomato", 500, "kg", 28, "Ponda, Goa", "2026-10-25"),
                ("Savita Patil", "Onion", 300, "kg", 32, "Pune, Maharashtra", "2026-10-24"),
                ("Mahesh Gaude", "Rice", 200, "kg", 45, "Mapusa, Goa", "2026-10-26"),
                ("Anita Kamat", "Banana", 150, "dozen", 55, "Margao, Goa", "2026-10-24"),
            ])

@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    crop_filter = request.args.get("crop", "").strip()
    query = "SELECT * FROM listings WHERE 1=1"
    params = []
    if search:
        query += " AND (crop LIKE ? OR location LIKE ? OR farmer_name LIKE ?)"
        params += [f"%{search}%"] * 3
    if crop_filter:
        query += " AND crop = ?"
        params.append(crop_filter)
    query += " ORDER BY created_at DESC, id DESC"
    with get_db() as db:
        listings = db.execute(query, params).fetchall()
        crops = [r["crop"] for r in db.execute("SELECT DISTINCT crop FROM listings ORDER BY crop").fetchall()]
        stats = {
            "listings": db.execute("SELECT COUNT(*) FROM listings").fetchone()[0],
            "farmers": db.execute("SELECT COUNT(DISTINCT farmer_name) FROM listings").fetchone()[0],
            "value": db.execute("SELECT COALESCE(SUM(quantity * price),0) FROM listings").fetchone()[0],
            "orders": db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        }
        recent_orders = db.execute("""
            SELECT o.id, o.buyer_name, o.quantity, o.status, l.crop, l.unit
            FROM orders o JOIN listings l ON l.id=o.listing_id
            ORDER BY o.id DESC LIMIT 5
        """).fetchall()
    return render_template("index.html", listings=listings, crops=crops, stats=stats,
                           recent_orders=recent_orders, q=search, crop_filter=crop_filter)

@app.route("/add", methods=["POST"])
def add_listing():
    data = {
        "farmer_name": request.form.get("farmer_name", "").strip(),
        "crop": request.form.get("crop", "").strip(),
        "quantity": request.form.get("quantity", "").strip(),
        "unit": request.form.get("unit", "kg").strip(),
        "price": request.form.get("price", "").strip(),
        "location": request.form.get("location", "").strip(),
        "available_date": request.form.get("available_date", "").strip()
    }
    try:
        quantity = float(data["quantity"])
        price = float(data["price"])
        if not data["farmer_name"] or not data["crop"] or not data["location"] or quantity <= 0 or price < 0:
            raise ValueError()
    except ValueError:
        flash("Please enter valid details. Quantity must be above zero and price cannot be negative.", "error")
        return redirect(url_for("index"))
    with get_db() as db:
        db.execute("""
            INSERT INTO listings (farmer_name, crop, quantity, unit, price, location, available_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (data["farmer_name"], data["crop"], quantity, data["unit"], price,
              data["location"], data["available_date"]))
    flash("Produce listing added successfully.", "success")
    return redirect(url_for("index"))

@app.route("/order/<int:listing_id>", methods=["POST"])
def create_order(listing_id):
    buyer_name = request.form.get("buyer_name", "").strip()
    try:
        quantity = float(request.form.get("quantity", ""))
        if not buyer_name or quantity <= 0:
            raise ValueError()
    except ValueError:
        flash("Enter your name and a valid order quantity.", "error")
        return redirect(url_for("index"))
    with get_db() as db:
        listing = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
        if listing is None:
            flash("That listing could not be found.", "error")
            return redirect(url_for("index"))
        if quantity > listing["quantity"]:
            flash(f"Only {listing['quantity']:g} {listing['unit']} are listed as available.", "error")
            return redirect(url_for("index"))
        db.execute("INSERT INTO orders (listing_id, buyer_name, quantity) VALUES (?, ?, ?)",
                   (listing_id, buyer_name, quantity))
    flash("Order request submitted. The farmer can confirm it with you.", "success")
    return redirect(url_for("index"))

@app.route("/api/listings")
def api_listings():
    with get_db() as db:
        rows = db.execute("SELECT * FROM listings ORDER BY id DESC").fetchall()
    return jsonify([dict(row) for row in rows])

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "application": "AgriBridge", "database": "SQLite"})

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
