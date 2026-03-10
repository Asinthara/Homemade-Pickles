from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
import json, uuid
from functools import wraps

app = Flask(__name__)
app.secret_key = 'your_very_secret_key_12345'  # Change for production!

# ================== DATABASE FUNCTIONS ==================
def init_db():
    """Initialize SQLite database with users and orders tables"""
    conn = sqlite3.connect('homemade.db')
    cursor = conn.cursor()
    
    # Create users table with additional fields
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT,
            full_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Add new columns if they don't exist (for existing databases)
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN phone TEXT')
    except:
        pass
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN full_name TEXT')
    except:
        pass
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN address TEXT')
    except:
        pass
    
    # Create addresses table for multiple addresses
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            label TEXT NOT NULL,
            address TEXT NOT NULL,
            phone TEXT NOT NULL,
            is_default INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (username) REFERENCES users(username)
        )
    ''')
    
    # Create help queries table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS help_queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create orders table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            username TEXT NOT NULL,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            phone TEXT NOT NULL,
            items TEXT NOT NULL,
            total_amount TEXT NOT NULL,
            discount_applied TEXT DEFAULT '0',
            final_amount TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            coupon_code TEXT,
            timestamp TEXT NOT NULL
        )
    ''')
    
    # Add new columns to orders if they don't exist (for existing databases)
    try:
        cursor.execute('ALTER TABLE orders ADD COLUMN discount_applied TEXT DEFAULT "0"')
    except:
        pass
    try:
        cursor.execute('ALTER TABLE orders ADD COLUMN final_amount TEXT')
    except:
        pass
    try:
        cursor.execute('ALTER TABLE orders ADD COLUMN coupon_code TEXT')
    except:
        pass
    
    # Create coupons table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS coupons (
            code TEXT PRIMARY KEY,
            discount_percent INTEGER NOT NULL,
            min_order_amount INTEGER NOT NULL,
            valid_until TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    ''')
    
    # Insert sample coupons
    cursor.execute('''
        INSERT OR IGNORE INTO coupons (code, discount_percent, min_order_amount, valid_until, is_active) 
        VALUES 
        ('WELCOME10', 10, 300, '2026-12-31', 1),
        ('SAVE20', 20, 500, '2026-12-31', 1),
        ('HONEY50', 50, 1000, '2026-12-31', 1)
    ''')
    
    # Create a default test user if not exists
    try:
        hashed_pw = generate_password_hash('test123')
        cursor.execute('INSERT OR IGNORE INTO users (username, email, password) VALUES (?, ?, ?)', 
                      ('testuser', 'test@example.com', hashed_pw))
    except:
        pass
    
    conn.commit()
    conn.close()

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect('homemade.db')
    conn.row_factory = sqlite3.Row
    return conn

# Initialize database on startup
init_db()

# ================== TEMPORARY DATA STORES ==================
products = {
    'non_veg_pickles': [
        {'id': 1, 'name': 'Chicken Pickle', 'weights': {'250': 600, '500': 1200, '1000': 1800}},
        {'id': 2, 'name': 'Fish Pickle', 'weights': {'250': 200, '500': 400, '1000': 800}},
        {'id': 3, 'name': 'Gongura Mutton', 'weights': {'250': 400, '500': 800, '1000': 1600}},
        {'id': 4, 'name': 'Mutton Pickle', 'weights': {'250': 400, '500': 800, '1000': 1600}},
        {'id': 5, 'name': 'Gongura Prawns', 'weights': {'250': 600, '500': 1200, '1000': 1800}},
        {'id': 6, 'name': 'Chicken Pickle (Gongura)', 'weights': {'250': 350, '500': 700, '1000': 1050}}
    ],
    'veg_pickles': [
        {'id': 7, 'name': 'Traditional Mango Pickle', 'weights': {'250': 150, '500': 280, '1000': 500}},
        {'id': 8, 'name': 'Zesty Lemon Pickle', 'weights': {'250': 120, '500': 220, '1000': 400}},
        {'id': 9, 'name': 'Tomato Pickle', 'weights': {'250': 130, '500': 240, '1000': 450}},
        {'id': 10, 'name': 'Kakarakaya Pickle', 'weights': {'250': 130, '500': 240, '1000': 450}},
        {'id': 11, 'name': 'Chintakaya Pickle', 'weights': {'250': 130, '500': 240, '1000': 450}},
        {'id': 12, 'name': 'Spicy Pandu Mirchi', 'weights': {'250': 130, '500': 240, '1000': 450}}
    ],
    'snacks': [
        {'id': 7, 'name': 'Banana Chips', 'weights': {'250': 300, '500': 600, '1000': 800}},
        {'id': 8, 'name': 'Crispy Aam-Papad', 'weights': {'250': 150, '500': 300, '1000': 600}},
        {'id': 9, 'name': 'Crispy Chekka Pakodi', 'weights': {'250': 50, '500': 100, '1000': 200}},
        {'id': 10, 'name': 'Boondhi Acchu', 'weights': {'250': 300, '500': 600, '1000': 900}},
        {'id': 11, 'name': 'Chekkalu', 'weights': {'250': 350, '500': 700, '1000': 1000}},
        {'id': 12, 'name': 'Ragi Laddu', 'weights': {'250': 350, '500': 700, '1000': 1000}},
        {'id': 13, 'name': 'Dry Fruit Laddu', 'weights': {'250': 500, '500': 1000, '1000': 1500}},
        {'id': 14, 'name': 'Kara Boondi', 'weights': {'250': 250, '500': 500, '1000': 750}},
        {'id': 15, 'name': 'Gavvalu', 'weights': {'250': 250, '500': 500, '1000': 750}},
        {'id': 16, 'name': 'Kaju Chikki', 'weights': {'250': 250, '500': 500, '1000': 750}},
        {'id': 17, 'name': 'PeaNut Chikki', 'weights': {'250': 250, '500': 500, '1000': 750}},
        {'id': 18, 'name': 'Rava Laddu', 'weights': {'250': 250, '500': 500, '1000': 750}}
    ]
}

# ================== HELPER FUNCTIONS ==================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ================== AUTHENTICATION ROUTES ==================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()
            conn.close()
            
            if user is None:
                return render_template('login.html', error='User not found')

            if check_password_hash(user['password'], password):
                session['logged_in'] = True
                session['username'] = username
                session.setdefault('cart', [])
                return redirect(url_for('home'))

            return render_template('login.html', error='Invalid password')

        except Exception as e:
            app.logger.error(f"Database error: {str(e)}")
            return render_template('login.html', error='Login failed. Try again later')

    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
            existing_user = cursor.fetchone()
            
            if existing_user:
                conn.close()
                return render_template('signup.html', error='Username already exists')

            hashed_password = generate_password_hash(password)

            cursor.execute(
                'INSERT INTO users (username, email, password) VALUES (?, ?, ?)',
                (username, email, hashed_password)
            )
            conn.commit()
            conn.close()

            return redirect(url_for('login'))

        except Exception as e:
            app.logger.error(f"Signup error: {str(e)}")
            return render_template('signup.html', error='Registration failed. Please try again.')

    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ================== USER PROFILE ROUTES ==================
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    username = session.get('username')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get saved addresses
    cursor.execute('SELECT * FROM addresses WHERE username = ? ORDER BY is_default DESC, id DESC', (username,))
    addresses = cursor.fetchall()
    
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        
        # Update user info
        cursor.execute(
            'UPDATE users SET full_name = ?, email = ?, phone = ? WHERE username = ?',
            (full_name, email, phone, username)
        )
        
        # Handle adding new address
        new_address = request.form.get('new_address', '').strip()
        new_label = request.form.get('new_label', '').strip()
        new_phone = request.form.get('new_phone', '').strip()
        
        if new_address and new_label:
            # If this is the first address, make it default
            is_default = 1 if not addresses else 0
            cursor.execute(
                'INSERT INTO addresses (username, label, address, phone, is_default) VALUES (?, ?, ?, ?, ?)',
                (username, new_label, new_address, new_phone, is_default)
            )
        
        conn.commit()
        
        # Fetch updated user data
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        
        # Refresh addresses
        cursor.execute('SELECT * FROM addresses WHERE username = ? ORDER BY is_default DESC, id DESC', (username,))
        addresses = cursor.fetchall()
        
        conn.close()
        
        return render_template('profile.html', success='Profile updated successfully!', 
                             username=user['username'], 
                             email=user['email'] or '',
                             full_name=user['full_name'] or '',
                             phone=user['phone'] or '',
                             addresses=addresses)
    
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    
    return render_template('profile.html', 
                         username=user['username'], 
                         email=user['email'] or '',
                         full_name=user['full_name'] or '',
                         phone=user['phone'] or '',
                         address=user['address'] or '',
                         addresses=addresses)

@app.route('/delete_address/<int:address_id>')
@login_required
def delete_address(address_id):
    username = session.get('username')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM addresses WHERE id = ? AND username = ?', (address_id, username))
    conn.commit()
    conn.close()
    return redirect(url_for('profile'))

@app.route('/set_default_address/<int:address_id>')
@login_required
def set_default_address(address_id):
    username = session.get('username')
    conn = get_db_connection()
    cursor = conn.cursor()
    # Remove default from all addresses
    cursor.execute('UPDATE addresses SET is_default = 0 WHERE username = ?', (username,))
    # Set new default
    cursor.execute('UPDATE addresses SET is_default = 1 WHERE id = ? AND username = ?', (address_id, username))
    conn.commit()
    conn.close()
    return redirect(url_for('profile'))

# ================== MY ORDERS ROUTE ==================
@app.route('/my_orders')
@login_required
def my_orders():
    username = session.get('username')
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM orders WHERE username = ? ORDER BY timestamp DESC', (username,))
    rows = cursor.fetchall()
    conn.close()
    
    # Convert rows to list with parsed items
    order_list = []
    for row in rows:
        order_dict = {}
        for key in row.keys():
            order_dict[key] = row[key]
        
        items_str = order_dict.get('items', '[]')
        if isinstance(items_str, str):
            try:
                order_dict['order_items'] = json.loads(items_str)
            except:
                order_dict['order_items'] = []
        else:
            order_dict['order_items'] = []
        
        if 'items' in order_dict:
            del order_dict['items']
        
        order_dict['discount_applied'] = str(order_dict.get('discount_applied') or '0')
        order_dict['final_amount'] = str(order_dict.get('final_amount') or order_dict.get('total_amount', '0'))
        order_dict['coupon_code'] = str(order_dict.get('coupon_code') or '')
        order_dict['timestamp'] = str(order_dict.get('timestamp') or '')
        
        order_list.append(order_dict)
    
    return render_template('my_orders.html', orders=order_list)

# ================== COUPON ROUTES ==================
@app.route('/apply_coupon', methods=['POST'])
@login_required
def apply_coupon():
    data = request.get_json()
    coupon_code = data.get('coupon_code', '').strip().upper()
    total_amount = float(data.get('total_amount', 0))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM coupons 
        WHERE code = ? AND is_active = 1 AND valid_until >= date('now')
    ''', (coupon_code,))
    coupon = cursor.fetchone()
    conn.close()
    
    if not coupon:
        return jsonify({'success': False, 'message': 'Invalid or expired coupon'})
    
    if total_amount < coupon['min_order_amount']:
        return jsonify({
            'success': False, 
            'message': f'Minimum order amount ₹{coupon["min_order_amount"]} required for this coupon'
        })
    
    discount = (total_amount * coupon['discount_percent']) / 100
    final_amount = total_amount - discount
    
    return jsonify({
        'success': True,
        'message': f'Coupon applied! You save ₹{discount:.2f}',
        'discount': discount,
        'final_amount': final_amount,
        'coupon_code': coupon_code,
        'discount_percent': coupon['discount_percent']
    })

# ================== CONTACT ROUTES ==================
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()
        
        if name and email and subject and message:
            # In a real application, you would save this to a database or send an email
            # For now, we'll just show a success message
            return render_template('contact_us.html', success=True)
    
    return render_template('contact_us.html')

# ================== HELP CENTER ROUTES ==================
@app.route('/help', methods=['GET', 'POST'])
@login_required
def help_center():
    username = session.get('username')
    
    if request.method == 'POST':
        subject = request.form.get('subject', '').strip()
        message = request.form.get('message', '').strip()
        
        if subject and message:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO help_queries (username, subject, message) VALUES (?, ?, ?)',
                (username, subject, message)
            )
            conn.commit()
            conn.close()
            return render_template('help.html', success='Your query has been submitted. We will get back to you soon!')
    
    return render_template('help.html')

# ================== PRODUCT PAGE ROUTES ==================
@app.route('/home')
@login_required
def home():
    return render_template('home.html')

@app.route('/non_veg_pickles')
@login_required
def non_veg_pickles():
    return render_template('non_veg_pickles.html', products=products['non_veg_pickles'])

@app.route('/veg_pickles')
@login_required
def veg_pickles():
    return render_template('veg_pickles.html', products=products['veg_pickles'])

@app.route('/snacks')
@login_required
def snacks():
    return render_template('snacks.html', products=products['snacks'])

# ================== CART FUNCTIONALITY ==================
@app.route('/cart')
@login_required
def cart():
    return render_template('cart.html')

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    username = session.get('username')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get user info and addresses for checkout
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    cursor.execute('SELECT * FROM addresses WHERE username = ? ORDER BY is_default DESC', (username,))
    addresses = cursor.fetchall()
    conn.close()
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        address = request.form.get('address', '').strip()
        phone = request.form.get('phone', '').strip()
        payment_method = request.form.get('payment', '').strip()
        
        if not all([name, address, phone, payment_method]):
            return render_template('checkout.html', error="All fields are required.", user=user, addresses=addresses)

        if not phone.isdigit() or len(phone) != 10:
            return render_template('checkout.html', error="Phone number must be exactly 10 digits.", user=user, addresses=addresses)

        cart_data = request.form.get('cart_data', '[]')
        total_amount = request.form.get('total_amount', '0')
        discount_applied = request.form.get('discount_applied', '0')
        final_amount = request.form.get('final_amount', '0')
        coupon_code = request.form.get('coupon_code', '')

        try:
            cart_items = json.loads(cart_data)
            total_amount = float(total_amount)
            discount_applied = float(discount_applied)
            final_amount = float(final_amount)
        except (json.JSONDecodeError, ValueError):
            return render_template('checkout.html', error="Invalid cart data format.", user=user, addresses=addresses)

        if not cart_items:
            return render_template('checkout.html', error="Your cart is empty.", user=user, addresses=addresses)

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            order_id = str(uuid.uuid4())
            timestamp = datetime.now().isoformat()
            
            cursor.execute(
                '''INSERT INTO orders (order_id, username, name, address, phone, items, total_amount, discount_applied, final_amount, payment_method, coupon_code, timestamp) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (order_id, username, name, address, phone, json.dumps(cart_items), str(total_amount), str(discount_applied), str(final_amount), payment_method, coupon_code, timestamp)
            )
            conn.commit()
            conn.close()
            
        except Exception as db_error:
            print(f"Database Error: {db_error}")
            return render_template('checkout.html', error="Failed to save order. Please try again later.", user=user, addresses=addresses)

        return redirect(url_for('sucess', order_id=order_id))

    return render_template('checkout.html', user=user, addresses=addresses)

@app.route('/get_address/<int:address_id>')
@login_required
def get_address(address_id):
    username = session.get('username')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM addresses WHERE id = ? AND username = ?', (address_id, username))
    address = cursor.fetchone()
    conn.close()
    
    if address:
        return jsonify({
            'success': True,
            'address': dict(address)
        })
    return jsonify({'success': False})

@app.route('/sucess')
@login_required
def sucess():
    order_id = request.args.get('order_id')
    order = None
    
    if order_id:
        conn = get_db_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM orders WHERE order_id = ?', (order_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            order = dict(row)
            order['order_items'] = json.loads(order.get('items', '[]'))
    
    return render_template('sucess.html', order=order)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
