from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
import sqlite3, math

app = Flask(__name__)
app.secret_key = 'change-this-demo-secret-before-deployment'
DB_PATH = Path(__file__).with_name('agribridge.db')


def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def init_db():
    with get_db() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('farmer','buyer','vendor')),
            phone TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS farmers (
            farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
            locality TEXT NOT NULL,
            latitude REAL, longitude REAL,
            self_delivery INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS buyers (
            buyer_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
            locality TEXT NOT NULL,
            latitude REAL, longitude REAL
        );
        CREATE TABLE IF NOT EXISTS vendors (
            vendor_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
            service_area TEXT NOT NULL,
            delivery_fee REAL NOT NULL DEFAULT 0 CHECK(delivery_fee >= 0),
            rating REAL NOT NULL DEFAULT 5 CHECK(rating BETWEEN 0 AND 5),
            capacity_kg REAL NOT NULL DEFAULT 100 CHECK(capacity_kg > 0),
            available INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS crops (
            crop_id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop_name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            default_unit TEXT NOT NULL DEFAULT 'kg'
        );
        CREATE TABLE IF NOT EXISTS listings (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER NOT NULL REFERENCES farmers(farmer_id),
            crop_id INTEGER NOT NULL REFERENCES crops(crop_id),
            quantity REAL NOT NULL CHECK(quantity > 0),
            unit TEXT NOT NULL DEFAULT 'kg',
            price REAL NOT NULL CHECK(price >= 0),
            locality TEXT NOT NULL,
            available_date TEXT,
            delivery_available INTEGER NOT NULL DEFAULT 0,
            latitude REAL, longitude REAL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS locality_prices (
            price_id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop_id INTEGER NOT NULL REFERENCES crops(crop_id),
            locality TEXT NOT NULL,
            reference_price REAL NOT NULL CHECK(reference_price >= 0),
            source TEXT NOT NULL DEFAULT 'Demo reference data',
            recorded_date TEXT DEFAULT CURRENT_DATE,
            UNIQUE(crop_id, locality, recorded_date)
        );
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            buyer_id INTEGER NOT NULL REFERENCES buyers(buyer_id),
            fulfilment_type TEXT NOT NULL CHECK(fulfilment_type IN ('pickup','delivery')),
            status TEXT NOT NULL DEFAULT 'Requested',
            total_amount REAL NOT NULL DEFAULT 0 CHECK(total_amount >= 0),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS order_items (
            order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
            product_id INTEGER NOT NULL REFERENCES listings(product_id),
            farmer_id INTEGER NOT NULL REFERENCES farmers(farmer_id),
            quantity REAL NOT NULL CHECK(quantity > 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            UNIQUE(order_id, product_id)
        );
        CREATE TABLE IF NOT EXISTS deliveries (
            delivery_id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
            vendor_id INTEGER REFERENCES vendors(vendor_id),
            delivery_fee REAL NOT NULL DEFAULT 0 CHECK(delivery_fee >= 0),
            status TEXT NOT NULL DEFAULT 'Searching' CHECK(status IN ('Searching','Assigned','Picked Up','Out for Delivery','Delivered','Cancelled')),
            assigned_at TEXT
        );
        CREATE TABLE IF NOT EXISTS reviews (
            review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            buyer_id INTEGER NOT NULL REFERENCES buyers(buyer_id),
            farmer_id INTEGER NOT NULL REFERENCES farmers(farmer_id),
            order_id INTEGER NOT NULL REFERENCES orders(order_id),
            rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(buyer_id, order_id, farmer_id)
        );
        ''')
        for crop in [('Tomato','kg'),('Onion','kg'),('Rice','kg'),('Banana','dozen'),('Potato','kg'),('Chilli','kg')]:
            db.execute('INSERT OR IGNORE INTO crops(crop_name,default_unit) VALUES(?,?)', crop)
        # Sample locality prices are explicitly marked as demonstration data.
        for crop_name, area, price in [('Tomato','Ponda',28),('Tomato','Panaji',30),('Tomato','Margao',27),('Onion','Ponda',32),('Onion','Panaji',35),('Rice','Ponda',45)]:
            crop = db.execute('SELECT crop_id FROM crops WHERE crop_name=?',(crop_name,)).fetchone()
            db.execute('INSERT OR IGNORE INTO locality_prices(crop_id,locality,reference_price,source) VALUES(?,?,?,?)',(crop['crop_id'],area,price,'Illustrative demo data - replace with verified market data'))


def login_required(role=None):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get('user_id'):
                flash('Please log in to continue.', 'error')
                return redirect(url_for('login'))
            if role and session.get('role') != role:
                flash('That page is not available for your account type.', 'error')
                return redirect(url_for('dashboard'))
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def haversine_km(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return None
    r = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return round(2*r*math.asin(math.sqrt(a)), 1)


@app.route('/')
def index():
    if session.get('user_id'):
        return redirect(url_for('dashboard'))
    with get_db() as db:
        listings = db.execute('''SELECT l.*, c.crop_name, f.farmer_id, u.full_name AS farmer_name
            FROM listings l JOIN crops c ON c.crop_id=l.crop_id JOIN farmers f ON f.farmer_id=l.farmer_id
            JOIN users u ON u.user_id=f.user_id ORDER BY l.product_id DESC LIMIT 6''').fetchall()
    return render_template('index.html', listings=listings)


@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name=request.form.get('full_name','').strip(); email=request.form.get('email','').strip().lower()
        password=request.form.get('password',''); role=request.form.get('role',''); phone=request.form.get('phone','').strip()
        locality=request.form.get('locality','').strip()
        if not name or not email or len(password)<8 or role not in ('farmer','buyer','vendor') or not locality:
            flash('Complete all required fields. Password must contain at least 8 characters.', 'error')
            return render_template('auth.html', mode='register')
        try:
            with get_db() as db:
                cur=db.execute('INSERT INTO users(full_name,email,password_hash,role,phone) VALUES(?,?,?,?,?)', (name,email,generate_password_hash(password),role,phone))
                uid=cur.lastrowid
                if role=='farmer':
                    db.execute('INSERT INTO farmers(user_id,locality) VALUES(?,?)',(uid,locality))
                elif role=='buyer':
                    db.execute('INSERT INTO buyers(user_id,locality) VALUES(?,?)',(uid,locality))
                else:
                    fee=request.form.get('delivery_fee','0')
                    capacity=request.form.get('capacity_kg','100')
                    try: fee=float(fee); capacity=float(capacity)
                    except ValueError: fee=-1; capacity=0
                    if fee<0 or capacity<=0:
                        raise ValueError('Enter a valid delivery fee and capacity.')
                    db.execute('INSERT INTO vendors(user_id,service_area,delivery_fee,capacity_kg) VALUES(?,?,?,?)',(uid,locality,fee,capacity))
            flash('Registration successful. Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('That email is already registered.', 'error')
        except ValueError as exc:
            flash(str(exc) or 'Please enter valid details.', 'error')
    return render_template('auth.html', mode='register')


@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password',''); role=request.form.get('role','')
        with get_db() as db:
            user=db.execute('SELECT * FROM users WHERE email=? AND role=?',(email,role)).fetchone()
        if user and check_password_hash(user['password_hash'],password):
            session.clear(); session['user_id']=user['user_id']; session['name']=user['full_name']; session['role']=user['role']
            return redirect(url_for('dashboard'))
        flash('Email, password or account type is incorrect.', 'error')
    return render_template('auth.html', mode='login')


@app.route('/logout')
def logout():
    session.clear(); flash('You have been logged out.', 'success'); return redirect(url_for('index'))


@app.route('/dashboard')
@login_required()
def dashboard():
    role=session['role']; uid=session['user_id']
    with get_db() as db:
        if role=='farmer':
            farmer=db.execute('SELECT * FROM farmers WHERE user_id=?',(uid,)).fetchone()
            listings=db.execute('''SELECT l.*,c.crop_name, (SELECT AVG(r.rating) FROM reviews r WHERE r.farmer_id=l.farmer_id) rating
                FROM listings l JOIN crops c ON c.crop_id=l.crop_id WHERE l.farmer_id=? ORDER BY l.product_id DESC''',(farmer['farmer_id'],)).fetchall()
            orders=db.execute('''SELECT o.order_id,o.status,o.fulfilment_type,o.created_at,oi.quantity,oi.unit_price,c.crop_name,bu.full_name buyer_name
                FROM order_items oi JOIN orders o ON o.order_id=oi.order_id JOIN listings l ON l.product_id=oi.product_id
                JOIN crops c ON c.crop_id=l.crop_id JOIN buyers b ON b.buyer_id=o.buyer_id JOIN users bu ON bu.user_id=b.user_id
                WHERE oi.farmer_id=? ORDER BY o.order_id DESC''',(farmer['farmer_id'],)).fetchall()
            return render_template('farmer.html', listings=listings, orders=orders, farmer=farmer)
        if role=='buyer':
            buyer=db.execute('SELECT * FROM buyers WHERE user_id=?',(uid,)).fetchone()
            q=request.args.get('q','').strip(); locality=request.args.get('locality','').strip()
            sql='''SELECT l.*,c.crop_name,f.farmer_id,u.full_name farmer_name,f.self_delivery,
                   COALESCE((SELECT AVG(r.rating) FROM reviews r WHERE r.farmer_id=f.farmer_id),0) rating,
                   (SELECT lp.reference_price FROM locality_prices lp WHERE lp.crop_id=l.crop_id AND lower(lp.locality)=lower(?) ORDER BY lp.recorded_date DESC LIMIT 1) reference_price
                   FROM listings l JOIN crops c ON c.crop_id=l.crop_id JOIN farmers f ON f.farmer_id=l.farmer_id JOIN users u ON u.user_id=f.user_id
                   WHERE l.quantity>0'''
            params=[locality or buyer['locality']]
            if q: sql+=' AND (c.crop_name LIKE ? OR l.locality LIKE ? OR u.full_name LIKE ?)'; params += [f'%{q}%']*3
            if locality: sql+=' AND l.locality LIKE ?'; params.append(f'%{locality}%')
            sql+=' ORDER BY l.price ASC'
            listings=db.execute(sql,params).fetchall()
            orders=db.execute('''SELECT o.*,oi.quantity,oi.unit_price,c.crop_name,u.full_name farmer_name,d.delivery_fee,d.status delivery_status
                FROM orders o JOIN order_items oi ON oi.order_id=o.order_id JOIN listings l ON l.product_id=oi.product_id
                JOIN crops c ON c.crop_id=l.crop_id JOIN farmers f ON f.farmer_id=oi.farmer_id JOIN users u ON u.user_id=f.user_id
                LEFT JOIN deliveries d ON d.order_id=o.order_id WHERE o.buyer_id=? ORDER BY o.order_id DESC''',(buyer['buyer_id'],)).fetchall()
            vendors=db.execute('''SELECT v.*,u.full_name FROM vendors v JOIN users u ON u.user_id=v.user_id WHERE v.available=1 ORDER BY v.delivery_fee ASC''').fetchall()
            return render_template('buyer.html', listings=listings, orders=orders, buyer=buyer, q=q, locality=locality, vendors=vendors)
        vendor=db.execute('SELECT * FROM vendors WHERE user_id=?',(uid,)).fetchone()
        deliveries=db.execute('''SELECT d.*,o.fulfilment_type,o.status order_status,buy.full_name buyer_name,buyr.locality buyer_locality,
            (SELECT group_concat(c.crop_name || ' x ' || oi.quantity, ', ') FROM order_items oi JOIN listings l ON l.product_id=oi.product_id JOIN crops c ON c.crop_id=l.crop_id WHERE oi.order_id=o.order_id) items
            FROM deliveries d JOIN orders o ON o.order_id=d.order_id JOIN buyers buyr ON buyr.buyer_id=o.buyer_id JOIN users buy ON buy.user_id=buyr.user_id
            WHERE d.vendor_id=? ORDER BY d.delivery_id DESC''',(vendor['vendor_id'],)).fetchall()
        available=db.execute('''SELECT v.vendor_id,v.service_area,v.delivery_fee,v.rating,v.capacity_kg,u.full_name FROM vendors v JOIN users u ON u.user_id=v.user_id WHERE v.available=1 ORDER BY v.delivery_fee ASC''').fetchall()
        return render_template('vendor.html', vendor=vendor, deliveries=deliveries, available=available)


@app.route('/listing/add', methods=['POST'])
@login_required('farmer')
def add_listing():
    try:
        crop_name=request.form.get('crop_name','').strip().title(); quantity=float(request.form.get('quantity','0')); price=float(request.form.get('price','-1'))
        unit=request.form.get('unit','kg').strip(); locality=request.form.get('locality','').strip(); date=request.form.get('available_date','').strip()
        delivery=1 if request.form.get('delivery_available')=='on' else 0
        if not crop_name or quantity<=0 or price<0 or not locality or not unit: raise ValueError
        with get_db() as db:
            crop=db.execute('SELECT crop_id FROM crops WHERE crop_name=?',(crop_name,)).fetchone()
            if not crop:
                crop_id=db.execute('INSERT INTO crops(crop_name,default_unit) VALUES(?,?)',(crop_name,unit)).lastrowid
            else: crop_id=crop['crop_id']
            farmer=db.execute('SELECT farmer_id FROM farmers WHERE user_id=?',(session['user_id'],)).fetchone()
            db.execute('INSERT INTO listings(farmer_id,crop_id,quantity,unit,price,locality,available_date,delivery_available) VALUES(?,?,?,?,?,?,?,?)',(farmer['farmer_id'],crop_id,quantity,unit,price,locality,date or None,delivery))
        flash('Product listing added successfully.', 'success')
    except (ValueError, TypeError): flash('Enter a crop, positive quantity, valid price and locality.', 'error')
    return redirect(url_for('dashboard'))


@app.route('/order/<int:product_id>', methods=['POST'])
@login_required('buyer')
def place_order(product_id):
    try:
        quantity=float(request.form.get('quantity','0')); fulfilment=request.form.get('fulfilment_type','pickup'); vendor_id=request.form.get('vendor_id','')
        if quantity<=0 or fulfilment not in ('pickup','delivery'): raise ValueError
        with get_db() as db:
            listing=db.execute('SELECT * FROM listings WHERE product_id=?',(product_id,)).fetchone()
            buyer=db.execute('SELECT buyer_id FROM buyers WHERE user_id=?',(session['user_id'],)).fetchone()
            if not listing or quantity>listing['quantity']: raise ValueError
            if fulfilment=='delivery' and not listing['delivery_available']:
                # A third-party vendor can deliver even if farmer self-delivery is off.
                pass
            vendor=None
            fee=0.0
            if fulfilment=='delivery':
                if not vendor_id: raise ValueError('Choose a delivery vendor.')
                vendor=db.execute('SELECT * FROM vendors WHERE vendor_id=? AND available=1',(int(vendor_id),)).fetchone()
                if not vendor or vendor['capacity_kg']<quantity: raise ValueError('Selected vendor is unavailable or does not have enough capacity.')
                fee=vendor['delivery_fee']
            total=quantity*listing['price']+fee
            order_id=db.execute('INSERT INTO orders(buyer_id,fulfilment_type,status,total_amount) VALUES(?,?,?,?)',(buyer['buyer_id'],fulfilment,'Requested',total)).lastrowid
            db.execute('INSERT INTO order_items(order_id,product_id,farmer_id,quantity,unit_price) VALUES(?,?,?,?,?)',(order_id,product_id,listing['farmer_id'],quantity,listing['price']))
            if fulfilment=='delivery':
                db.execute('INSERT INTO deliveries(order_id,vendor_id,delivery_fee,status,assigned_at) VALUES(?,?,?,? ,CURRENT_TIMESTAMP)',(order_id,vendor['vendor_id'],fee,'Assigned'))
            db.execute('UPDATE listings SET quantity=quantity-? WHERE product_id=?',(quantity,product_id))
        flash(f'Order #{order_id} placed. Total including delivery: ₹{total:.2f}.', 'success')
    except (ValueError, TypeError, sqlite3.IntegrityError) as exc:
        flash(str(exc) if str(exc) and not isinstance(exc, (ValueError,TypeError)) else 'Please check quantity and delivery selection.', 'error')
    return redirect(url_for('dashboard'))


@app.route('/order/<int:order_id>/status', methods=['POST'])
@login_required('farmer')
def update_order_status(order_id):
    status=request.form.get('status','')
    if status not in ('Confirmed','Rejected','Completed'):
        flash('Invalid order status.', 'error'); return redirect(url_for('dashboard'))
    with get_db() as db:
        farmer=db.execute('SELECT farmer_id FROM farmers WHERE user_id=?',(session['user_id'],)).fetchone()
        owns=db.execute('SELECT 1 FROM order_items WHERE order_id=? AND farmer_id=?',(order_id,farmer['farmer_id'])).fetchone()
        if not owns: flash('Order not found for your products.', 'error')
        else:
            db.execute('UPDATE orders SET status=? WHERE order_id=?',(status,order_id))
            flash(f'Order #{order_id} updated to {status}.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/vendor/availability', methods=['POST'])
@login_required('vendor')
def vendor_availability():
    try:
        fee=float(request.form.get('delivery_fee','0')); capacity=float(request.form.get('capacity_kg','0'))
        if fee<0 or capacity<=0: raise ValueError
        available=1 if request.form.get('available')=='on' else 0
        with get_db() as db:
            db.execute('UPDATE vendors SET delivery_fee=?,capacity_kg=?,available=? WHERE user_id=?',(fee,capacity,available,session['user_id']))
        flash('Delivery preferences updated.', 'success')
    except ValueError: flash('Enter a valid fee and positive capacity.', 'error')
    return redirect(url_for('dashboard'))


@app.route('/delivery/<int:delivery_id>/status', methods=['POST'])
@login_required('vendor')
def update_delivery_status(delivery_id):
    status=request.form.get('status','')
    if status not in ('Picked Up','Out for Delivery','Delivered','Cancelled'):
        flash('Invalid delivery status.', 'error'); return redirect(url_for('dashboard'))
    with get_db() as db:
        vendor=db.execute('SELECT vendor_id FROM vendors WHERE user_id=?',(session['user_id'],)).fetchone()
        cur=db.execute('UPDATE deliveries SET status=? WHERE delivery_id=? AND vendor_id=?',(status,delivery_id,vendor['vendor_id']))
        if cur.rowcount: flash('Delivery status updated.', 'success')
        else: flash('Delivery assignment not found.', 'error')
    return redirect(url_for('dashboard'))


@app.route('/api/health')
def health():
    with get_db() as db:
        db.execute('SELECT 1').fetchone()
    return jsonify({'application':'AgriBridge','database':'SQLite','status':'ok','schema_version':2})


@app.route('/api/listings')
def api_listings():
    with get_db() as db:
        rows=db.execute('''SELECT l.product_id,c.crop_name,l.quantity,l.unit,l.price,l.locality,l.delivery_available,
          f.farmer_id,u.full_name farmer_name FROM listings l JOIN crops c ON c.crop_id=l.crop_id
          JOIN farmers f ON f.farmer_id=l.farmer_id JOIN users u ON u.user_id=f.user_id ORDER BY l.product_id DESC''').fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/api/orders')
def api_orders():
    with get_db() as db:
        rows=db.execute('''SELECT o.order_id,o.status,o.fulfilment_type,o.total_amount,o.created_at,
          b.buyer_id,bu.full_name buyer_name,oi.product_id,c.crop_name,oi.farmer_id,fu.full_name farmer_name,oi.quantity,oi.unit_price
          FROM orders o JOIN buyers b ON b.buyer_id=o.buyer_id JOIN users bu ON bu.user_id=b.user_id
          JOIN order_items oi ON oi.order_id=o.order_id JOIN listings l ON l.product_id=oi.product_id JOIN crops c ON c.crop_id=l.crop_id
          JOIN farmers f ON f.farmer_id=oi.farmer_id JOIN users fu ON fu.user_id=f.user_id ORDER BY o.order_id DESC''').fetchall()
    return jsonify([dict(r) for r in rows])


with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(debug=True)
