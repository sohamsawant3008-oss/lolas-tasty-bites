import json
import os
import sqlite3
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, session

app = Flask(__name__, static_folder='static', template_folder='.')
if os.environ.get('FLASK_ENV') == 'production':
    missing_secrets = [name for name in ('SECRET_KEY', 'ADMIN_PASSWORD') if not os.environ.get(name)]
    if missing_secrets:
        raise RuntimeError(f"Missing required production environment variables: {', '.join(missing_secrets)}")

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'lolas-tasty-bites-secret-key-change-me')
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
app.config['SESSION_COOKIE_HTTPONLY'] = True
DB_PATH = Path(__file__).with_name('orders.db')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'lolas123')
SITE_URL = 'https://lolas-tasty-bites.onrender.com'


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            delivery_mode TEXT NOT NULL,
            address TEXT,
            note TEXT,
            payment TEXT NOT NULL,
            utr TEXT,
            total INTEGER NOT NULL,
            items TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            review TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


@app.route('/')
def index():
    return render_template('index.html', site_url=SITE_URL)


@app.route('/robots.txt')
def robots_txt():
    return Response(
        'User-agent: *\n'
        'Allow: /\n'
        'Disallow: /admin\n'
        f'Sitemap: {SITE_URL}/sitemap.xml\n',
        mimetype='text/plain',
    )


@app.route('/sitemap.xml')
def sitemap_xml():
    return Response(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'<url><loc>{SITE_URL}/</loc></url>'
        '</urlset>',
        mimetype='application/xml',
    )


@app.route('/llms.txt')
def llms_txt():
    return Response(
        f"""# Lola's Tasty Bites

> Handmade chocolates in Kandivali West, Mumbai. Customers can explore the collection and place orders online or on WhatsApp.

## Website
- [Homepage]({SITE_URL}/): Chocolate collection, menu, custom boxes, gift hampers, reviews, story, and contact details.

## Homepage sections
- [Our collection]({SITE_URL}/#shop)
- [Menu]({SITE_URL}/#menu)
- [Build your box]({SITE_URL}/#build-box)
- [Gift hampers]({SITE_URL}/#hampers)
- [Our story]({SITE_URL}/#story)
- [Reviews]({SITE_URL}/#reviews)
- [Contact]({SITE_URL}/#contact)

## Order and updates
- [Order on WhatsApp](https://wa.me/919082140282)
- [Instagram](https://www.instagram.com/lolas_tasty_bites)
""",
        mimetype='text/plain',
    )


@app.route('/google0a99251dc85b94ce.html')
def google_site_verification():
    return Response(
        'google-site-verification: google0a99251dc85b94ce.html',
        mimetype='text/html',
    )


@app.route('/health')
def health():
    return jsonify({'status': 'ok'}), 200


@app.route('/api/reviews', methods=['GET'])
def get_reviews():
    conn = get_db_connection()
    stats = conn.execute(
        'SELECT COUNT(*) AS count, AVG(rating) AS average_rating FROM reviews'
    ).fetchone()
    rows = conn.execute(
        'SELECT id, name, rating, review, created_at FROM reviews ORDER BY id DESC LIMIT 6'
    ).fetchall()
    conn.close()

    return jsonify({
        'count': stats['count'],
        'average_rating': round(stats['average_rating'] or 0, 1),
        'reviews': [dict(row) for row in rows],
    })


@app.route('/api/reviews', methods=['POST'])
def create_review():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Submit the review as a JSON object.'}), 400

    name = data.get('name')
    review = data.get('review')
    rating = data.get('rating')
    if not isinstance(name, str) or not isinstance(review, str):
        return jsonify({'error': 'Name and review text are required.'}), 400

    name = name.strip()
    review = review.strip()
    if not name or len(name) > 60:
        return jsonify({'error': 'Name must be between 1 and 60 characters.'}), 400
    if not review or len(review) > 500:
        return jsonify({'error': 'Review must be between 1 and 500 characters.'}), 400
    if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
        return jsonify({'error': 'Rating must be a whole number from 1 to 5.'}), 400

    conn = get_db_connection()
    cursor = conn.execute(
        'INSERT INTO reviews (name, rating, review) VALUES (?, ?, ?)',
        (name, rating, review),
    )
    row = conn.execute(
        'SELECT id, name, rating, review, created_at FROM reviews WHERE id = ?',
        (cursor.lastrowid,),
    ).fetchone()
    stats = conn.execute(
        'SELECT COUNT(*) AS count, AVG(rating) AS average_rating FROM reviews'
    ).fetchone()
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'review': dict(row),
        'summary': {
            'count': stats['count'],
            'average_rating': round(stats['average_rating'] or 0, 1),
        },
    }), 201


@app.route('/admin')
def admin():
    if not session.get('admin_logged_in'):
        return render_template('admin.html', logged_in=False)
    return render_template('admin.html', logged_in=True)


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    payload = request.get_json(silent=True) or {}
    password = str(payload.get('password', '')).strip()

    if password != ADMIN_PASSWORD:
        return jsonify({'error': 'Unauthorized'}), 401

    session['admin_logged_in'] = True
    return jsonify({'success': True})


@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.pop('admin_logged_in', None)
    return jsonify({'success': True})


@app.route('/api/orders', methods=['POST'])
def create_order():
    data = request.get_json(silent=True) or {}

    required_fields = ['name', 'phone', 'items', 'total', 'payment']
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        return jsonify({'error': f'Missing required fields: {", ".join(missing)}'}), 400

    name = str(data.get('name', '')).strip()
    phone = str(data.get('phone', '')).strip()
    delivery_mode = str(data.get('delivery_mode', 'Pickup')).strip() or 'Pickup'
    address = str(data.get('address', '')).strip()
    note = str(data.get('note', '')).strip()
    payment = str(data.get('payment', '')).strip()
    utr = str(data.get('utr', '')).strip()

    try:
        total = int(data.get('total'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Total must be a number.'}), 400

    items_json = json.dumps(data.get('items', []))

    conn = get_db_connection()
    cursor = conn.execute(
        """
        INSERT INTO orders (name, phone, delivery_mode, address, note, payment, utr, total, items)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (name, phone, delivery_mode, address, note, payment, utr or None, total, items_json),
    )
    conn.commit()
    order_id = cursor.lastrowid
    conn.close()

    return jsonify({
        'success': True,
        'message': 'Order saved successfully.',
        'order_id': order_id,
    }), 201


@app.route('/api/orders', methods=['GET'])
def get_orders():
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    conn = get_db_connection()
    rows = conn.execute(
        'SELECT * FROM orders ORDER BY id DESC'
    ).fetchall()
    conn.close()

    orders = []
    for row in rows:
        orders.append({
            'id': row['id'],
            'name': row['name'],
            'phone': row['phone'],
            'delivery_mode': row['delivery_mode'],
            'address': row['address'],
            'note': row['note'],
            'payment': row['payment'],
            'utr': row['utr'],
            'total': row['total'],
            'items': json.loads(row['items'] or '[]'),
            'status': row['status'],
            'created_at': row['created_at'],
        })

    return jsonify(orders)


@app.route('/api/admin/orders/<int:order_id>/status', methods=['POST'])
def update_order_status(order_id):
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    payload = request.get_json(silent=True) or {}
    new_status = payload.get('status', '').strip()

    if new_status not in {'Pending', 'Confirmed', 'Packed', 'Out for Delivery', 'Delivered'}:
        return jsonify({'error': 'Invalid status value'}), 400

    conn = get_db_connection()
    conn.execute(
        'UPDATE orders SET status = ? WHERE id = ?',
        (new_status, order_id)
    )
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'status': new_status})


init_db()


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host='0.0.0.0', port=port, debug=debug)
