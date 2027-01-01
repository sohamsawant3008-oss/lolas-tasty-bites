import base64
import json
import os
import re
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request as URLRequest, urlopen

from flask import Flask, Response, jsonify, make_response, render_template, request, session

app = Flask(__name__, static_folder='static', template_folder='.')
if os.environ.get('FLASK_ENV') == 'production':
    missing_secrets = [name for name in ('SECRET_KEY', 'ADMIN_PASSWORD') if not os.environ.get(name)]
    if missing_secrets:
        raise RuntimeError(f"Missing required production environment variables: {', '.join(missing_secrets)}")

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=12)
app.config['MAX_CONTENT_LENGTH'] = 128 * 1024
DB_PATH = Path(os.environ.get('DATABASE_PATH', str(Path(__file__).with_name('orders.db'))))
PRODUCTS_FILE = Path(__file__).with_name('products.json')
CATALOG_FILE = Path(__file__).with_name('catalog.json')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
GITHUB_CONTENT_TOKEN = os.environ.get('GITHUB_CONTENT_TOKEN')
GITHUB_REPOSITORY = os.environ.get('GITHUB_REPOSITORY', 'sohamsawant3008-oss/lolas-tasty-bites')
GITHUB_BRANCH = os.environ.get('GITHUB_BRANCH', 'main')
SITE_URL = 'https://lolas-tasty-bites.onrender.com'


class GitHubPublishError(Exception):
   def __init__(self, message, status_code=502):
       super().__init__(message)
       self.status_code = status_code


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def load_products():
   with PRODUCTS_FILE.open(encoding='utf-8') as product_file:
       products = json.load(product_file)
   if not isinstance(products, list):
       raise ValueError('The products file must contain a list.')
   return products


def load_catalog():
   with CATALOG_FILE.open(encoding='utf-8') as catalog_file:
       catalog = json.load(catalog_file)
   if not isinstance(catalog, list):
       raise ValueError('The catalog file must contain a list.')
   return catalog


def _product_text(product, field, maximum_length, required=False):
   value = product.get(field)
   if not isinstance(value, str):
       raise ValueError(f'{field.replace("_", " ").capitalize()} must be text.')
   value = value.strip()
   if required and not value:
       raise ValueError(f'{field.replace("_", " ").capitalize()} is required.')
   if len(value) > maximum_length:
       raise ValueError(f'{field.replace("_", " ").capitalize()} is too long.')
   return value


def _valid_image_source(value):
   if value.startswith('/static/images/'):
       filename = value[len('/static/images/'):]
       return bool(re.fullmatch(r'[A-Za-z0-9._-]{1,180}', filename)) and filename not in {'.', '..'}
   try:
       parsed = urlsplit(value)
   except ValueError:
       return False
   return (
       parsed.scheme == 'https'
       and bool(parsed.hostname)
       and parsed.username is None
       and parsed.password is None
       and not parsed.path.lower().endswith('.svg')
   )


def validate_products(payload):
   if not isinstance(payload, list):
       raise ValueError('Products must be sent as a list.')

   current_products = load_products()
   expected_ids = [product['id'] for product in current_products]
   if len(payload) != len(expected_ids):
       raise ValueError('The featured product list cannot add or remove products.')

   normalized = []
   seen_ids = set()
   for product in payload:
       if not isinstance(product, dict):
           raise ValueError('Each product must be an object.')

       product_id = product.get('id')
       if not isinstance(product_id, str) or product_id not in expected_ids or product_id in seen_ids:
           raise ValueError('A product identifier is invalid or duplicated.')
       seen_ids.add(product_id)

       category = _product_text(product, 'category', 60, required=True)
       name = _product_text(product, 'name', 80, required=True)
       description = _product_text(product, 'description', 300)
       image = _product_text(product, 'image', 500, required=True)
       if not _valid_image_source(image):
           raise ValueError('Use a /static/images/ path or a secure HTTPS image URL.')
       alt = _product_text(product, 'alt', 200, required=True)
       price_unit = _product_text(product, 'price_unit', 40)
       price_label = _product_text(product, 'price_label', 60)
       order_item = _product_text(product, 'order_item', 100)
       button_label = _product_text(product, 'button_label', 40, required=True)
       action_url = _product_text(product, 'action_url', 500)
       action = product.get('action')
       price = product.get('price')
       visible = product.get('visible')

       if action not in {'cart', 'link'}:
           raise ValueError('Choose Add to Cart or WhatsApp as the product action.')
       if not isinstance(visible, bool):
           raise ValueError('Product visibility must be selected.')
       if action == 'cart':
           if isinstance(price, bool) or not isinstance(price, int) or not 1 <= price <= 1000000:
               raise ValueError('Cart products need a whole-number price from ₹1 to ₹1,000,000.')
           if not order_item or action_url:
               raise ValueError('Cart products need an order name and no external action URL.')
       else:
           if price is not None or not price_label or order_item:
               raise ValueError('WhatsApp products need display text instead of a cart price.')
           try:
               parsed_action_url = urlsplit(action_url)
           except ValueError:
               parsed_action_url = None
           if (
               parsed_action_url is None
               or parsed_action_url.scheme != 'https'
               or parsed_action_url.hostname != 'wa.me'
               or parsed_action_url.username is not None
               or parsed_action_url.password is not None
           ):
               raise ValueError('WhatsApp product links must use https://wa.me/.')

       normalized.append({
           'id': product_id,
           'category': category,
           'name': name,
           'description': description,
           'image': image,
           'alt': alt,
           'price': price,
           'price_unit': price_unit,
           'price_label': price_label,
           'order_item': order_item,
           'action': action,
           'button_label': button_label,
           'action_url': action_url,
           'visible': visible,
       })

   if seen_ids != set(expected_ids):
       raise ValueError('The featured product list is incomplete.')
   by_id = {product['id']: product for product in normalized}
   return [by_id[product_id] for product_id in expected_ids]


def validate_catalog(payload):
   if not isinstance(payload, list):
       raise ValueError('Catalog must be sent as a list.')
   normalized = []
   seen_categories = set()
   seen_items = set()
   for category in payload:
       if not isinstance(category, dict):
           raise ValueError('Each catalog category must be an object.')
       category_id = category.get('id')
       category_name = category.get('name')
       items = category.get('items')
       if (
           not isinstance(category_id, str)
           or not category_id
           or category_id in seen_categories
           or not isinstance(category_name, str)
           or not category_name.strip()
           or not isinstance(items, list)
       ):
           raise ValueError('A catalog category is invalid or duplicated.')
       seen_categories.add(category_id)
       normalized_items = []
       for item in items:
           if not isinstance(item, dict):
               raise ValueError('Each catalog item must be an object.')
           item_id = item.get('id')
           item_name = item.get('name')
           if (
               not isinstance(item_id, str)
               or not item_id
               or item_id in seen_items
               or not isinstance(item_name, str)
               or not item_name.strip()
           ):
               raise ValueError('A catalog item is invalid or duplicated.')
           seen_items.add(item_id)
           normalized_item = {
               'id': item_id,
               'name': item_name.strip(),
           }
           if 'half_price' in item or 'kg_price' in item:
               for field in ('half_price', 'kg_price'):
                   value = item.get(field)
                   if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 1000000:
                       raise ValueError(f'{item_name}: {field.replace("_", " ")} must be a whole number.')
                   normalized_item[field] = value
           else:
               price = item.get('price')
               if isinstance(price, bool) or not isinstance(price, int) or not 1 <= price <= 1000000:
                   raise ValueError(f'{item_name}: price must be a whole number.')
               normalized_item['price'] = price
               unit = item.get('unit', '')
               if not isinstance(unit, str) or len(unit) > 40:
                   raise ValueError(f'{item_name}: unit is invalid.')
               normalized_item['unit'] = unit.strip()
           normalized_items.append(normalized_item)
       normalized.append({
           'id': category_id,
           'name': category_name.strip(),
           'items': normalized_items,
       })
   return normalized


def _github_request(method, url, payload=None):
   if not GITHUB_CONTENT_TOKEN:
       raise GitHubPublishError(
           'Publishing is not configured yet. Add GITHUB_CONTENT_TOKEN to the Render environment.',
           status_code=503,
       )

   headers = {
       'Accept': 'application/vnd.github+json',
       'Authorization': f'Bearer {GITHUB_CONTENT_TOKEN}',
       'X-GitHub-Api-Version': '2022-11-28',
       'User-Agent': 'Lolas-Tasty-Bites-Admin',
   }
   body = json.dumps(payload).encode('utf-8') if payload is not None else None
   github_request = URLRequest(url, data=body, headers=headers, method=method)
   try:
       with urlopen(github_request, timeout=15) as response:
           return json.loads(response.read().decode('utf-8'))
   except HTTPError as error:
       if error.code in {401, 403}:
           raise GitHubPublishError(
               'GitHub rejected the token. Check that it is active and has repository Contents read/write permission.',
               status_code=502,
           ) from error
       if error.code in {409, 422}:
           raise GitHubPublishError(
               'The repository changed while saving. Reload the dashboard and try again.',
               status_code=409,
           ) from error
       if error.code == 404:
           raise GitHubPublishError('The products file was not found on the configured GitHub branch.', status_code=404) from error
       app.logger.error('GitHub content update failed with HTTP %s.', error.code)
       raise GitHubPublishError('GitHub could not save these changes. Please try again.') from error
   except (URLError, TimeoutError) as error:
       app.logger.error('GitHub content update could not connect: %s', error)
       raise GitHubPublishError('Could not reach GitHub to save changes. Please try again.') from error


def publish_products(products):
   if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', GITHUB_REPOSITORY):
       raise GitHubPublishError('The GitHub repository setting is invalid.', status_code=500)
   if not re.fullmatch(r'[A-Za-z0-9_.-]+', GITHUB_BRANCH):
       raise GitHubPublishError('The GitHub branch setting is invalid.', status_code=500)

   api_url = f'https://api.github.com/repos/{GITHUB_REPOSITORY}/contents/products.json'
   file_url = f'{api_url}?ref={quote(GITHUB_BRANCH)}'
   try:
       current_file = _github_request('GET', file_url)
   except GitHubPublishError as error:
       if error.status_code == 404:
           raise GitHubPublishError(
               'Could not load the current products file from GitHub. Check repository and token access.',
               status_code=502,
           ) from error
       raise

   if not isinstance(current_file, dict):
       raise GitHubPublishError('GitHub returned an invalid products file response.')
   sha = current_file.get('sha')
   if not isinstance(sha, str):
       raise GitHubPublishError('GitHub did not return the current products file version.')

   encoded_content = base64.b64encode(
       (json.dumps(products, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
   ).decode('ascii')
   result = _github_request('PUT', api_url, {
       'message': 'Update featured products from admin dashboard',
       'content': encoded_content,
       'sha': sha,
       'branch': GITHUB_BRANCH,
   })
   commit = result.get('commit')
   return commit.get('html_url') if isinstance(commit, dict) else None


def publish_catalog(catalog):
   if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', GITHUB_REPOSITORY):
       raise GitHubPublishError('The GitHub repository setting is invalid.', status_code=500)
   if not re.fullmatch(r'[A-Za-z0-9_.-]+', GITHUB_BRANCH):
       raise GitHubPublishError('The GitHub branch setting is invalid.', status_code=500)
   api_url = f'https://api.github.com/repos/{GITHUB_REPOSITORY}/contents/catalog.json'
   file_url = f'{api_url}?ref={quote(GITHUB_BRANCH)}'
   try:
       current_file = _github_request('GET', file_url)
   except GitHubPublishError as error:
       if error.status_code == 404:
           raise GitHubPublishError(
               'Could not load the current catalog file from GitHub. Check repository and token access.',
               status_code=502,
           ) from error
       raise
   sha = current_file.get('sha') if isinstance(current_file, dict) else None
   if not isinstance(sha, str):
       raise GitHubPublishError('GitHub did not return the current catalog file version.')
   encoded_content = base64.b64encode(
       (json.dumps(catalog, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
   ).decode('ascii')
   result = _github_request('PUT', api_url, {
       'message': 'Update chocolate catalog prices from admin dashboard',
       'content': encoded_content,
       'sha': sha,
       'branch': GITHUB_BRANCH,
   })
   commit = result.get('commit')
   return commit.get('html_url') if isinstance(commit, dict) else None


def admin_required(view_function):
   @wraps(view_function)
   def wrapped(*args, **kwargs):
       if not session.get('admin_logged_in'):
           return jsonify({'error': 'Unauthorized'}), 401
       if request.method not in {'GET', 'HEAD', 'OPTIONS'}:
           expected_token = session.get('csrf_token')
           supplied_token = request.headers.get('X-CSRF-Token', '')
           if (
               not isinstance(expected_token, str)
               or not supplied_token
               or not secrets.compare_digest(expected_token, supplied_token)
           ):
               return jsonify({'error': 'The security token is missing or expired. Sign in again.'}), 403
       return view_function(*args, **kwargs)
   return wrapped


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
    return render_template(
        'index.html',
        site_url=SITE_URL,
        products=load_products(),
        catalog=load_catalog(),
    )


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
    response = make_response(render_template('admin.html'))
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    if not request.is_json:
        return jsonify({'error': 'Submit the password as JSON.'}), 400
    payload = request.get_json()
    if not isinstance(payload, dict) or not isinstance(payload.get('password'), str):
        return jsonify({'error': 'Enter the admin password.'}), 400
    password = payload['password']

    if not ADMIN_PASSWORD:
        return jsonify({'error': 'Admin login is not configured.'}), 503
    if not secrets.compare_digest(password, ADMIN_PASSWORD):
        return jsonify({'error': 'Unauthorized'}), 401

    session.clear()
    session['admin_logged_in'] = True
    session['csrf_token'] = secrets.token_urlsafe(32)
    session.permanent = True
    return jsonify({'success': True, 'csrf_token': session['csrf_token']})


@app.route('/api/admin/session')
def admin_session():
    if not session.get('admin_logged_in'):
        return jsonify({'logged_in': False})
    return jsonify({
        'logged_in': True,
        'csrf_token': session.get('csrf_token'),
    })


@app.route('/api/admin/logout', methods=['POST'])
@admin_required
def admin_logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/admin/products', methods=['GET', 'PUT'])
@admin_required
def admin_products():
    if request.method == 'GET':
        return jsonify(load_products())
    if not request.is_json:
        return jsonify({'error': 'Submit product changes as JSON.'}), 400
    try:
        products = validate_products(request.get_json())
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    try:
        commit_url = publish_products(products)
    except GitHubPublishError as error:
        return jsonify({'error': str(error)}), error.status_code

    result = {
        'success': True,
        'message': 'Changes were saved to GitHub. Render will publish them after deployment.',
    }
    if commit_url:
        result['commit_url'] = commit_url
    return jsonify(result), 202


@app.route('/api/admin/catalog', methods=['GET', 'PUT'])
@admin_required
def admin_catalog():
     if request.method == 'GET':
         return jsonify(load_catalog())
     if not request.is_json:
         return jsonify({'error': 'Submit catalog changes as JSON.'}), 400
     try:
         catalog = validate_catalog(request.get_json())
     except ValueError as error:
         return jsonify({'error': str(error)}), 400
     try:
         commit_url = publish_catalog(catalog)
     except GitHubPublishError as error:
         return jsonify({'error': str(error)}), error.status_code
     result = {
         'success': True,
         'message': 'Catalog prices were saved to GitHub. Render will publish them after deployment.',
     }
     if commit_url:
         result['commit_url'] = commit_url
     return jsonify(result), 202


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
@admin_required
def get_orders():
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
@admin_required
def update_order_status(order_id):
    if not request.is_json:
        return jsonify({'error': 'Submit the order status as JSON.'}), 400
    payload = request.get_json()
    if not isinstance(payload, dict) or not isinstance(payload.get('status'), str):
        return jsonify({'error': 'Choose an order status.'}), 400
    new_status = payload['status'].strip()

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
