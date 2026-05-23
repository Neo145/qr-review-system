"""
QR Review & Rating System
Flask + sqlite3 + Pillow (QR generated client-side via qrcode.js)
"""

import os
import sqlite3
import secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, g, abort, jsonify, send_file)

# ── App Setup ──────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['BASE_URL'] = os.environ.get('BASE_URL', 'http://localhost:8080').rstrip('/')
app.config['DATABASE'] = os.path.join(app.root_path, 'reviews.db')
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024


# ── Database helpers ───────────────────────────────────────
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS businesses (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT    NOT NULL,
            business_type TEXT,
            google_maps_link TEXT NOT NULL,
            description   TEXT,
            phone         TEXT,
            website       TEXT,
            qr_color      TEXT DEFAULT '#000000',
            is_active     INTEGER DEFAULT 1,
            created_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            business_id   INTEGER NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
            customer_name TEXT DEFAULT 'Anonymous',
            rating        INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            review_text   TEXT,
            ip_address    TEXT,
            created_at    TEXT DEFAULT (datetime('now'))
        );
    """)
    db.commit()


# Init DB on first request (Flask 2+)
with app.app_context():
    init_db()


# ── Helpers ────────────────────────────────────────────────
def validate_maps_url(url):
    import re
    patterns = [
        r'https?://(www\.)?maps\.google\.',
        r'https?://(www\.)?google\.[a-z]+/maps',
        r'https?://goo\.gl/',
        r'https?://maps\.app\.goo\.gl/',
    ]
    return any(re.match(p, url or '') for p in patterns)


def sanitize(text, max_len=500):
    return (text or '').strip()[:max_len]


def get_client_ip():
    xff = request.headers.get('X-Forwarded-For')
    if xff:
        return xff.split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'


def business_stats(business_id):
    db = get_db()
    rows = db.execute(
        "SELECT rating FROM reviews WHERE business_id=?", (business_id,)
    ).fetchall()
    if not rows:
        return 0.0, 0, {1:0,2:0,3:0,4:0,5:0}
    total = len(rows)
    avg = round(sum(r['rating'] for r in rows) / total, 1)
    dist = {1:0,2:0,3:0,4:0,5:0}
    for r in rows:
        dist[r['rating']] += 1
    return avg, total, dist


# ── CSRF (simple token-based) ──────────────────────────────
def generate_csrf():
    """Generate (or retrieve) the CSRF token for the current session."""
    from flask import session
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
        session.modified = True
    return session['_csrf_token']


@app.context_processor
def inject_csrf():
    # Makes csrf_token() callable in every template
    return dict(csrf_token=generate_csrf)


def csrf_protect(f):
    """Decorator: validates CSRF token on every POST request."""
    @wraps(f)
    def decorated(*args, **kwargs):
        from flask import session
        if request.method == 'POST':
            token = request.form.get('csrf_token', '').strip()
            session_token = session.get('_csrf_token', '')
            # Allow if both tokens present and match
            if not token or not session_token or token != session_token:
                # Regenerate so next page load works
                session['_csrf_token'] = secrets.token_hex(32)
                flash('Session expired. Please try again.', 'warning')
                return redirect(request.referrer or url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated


# ═══════════════════════════════════════════════════════════
#  DASHBOARD
# ═══════════════════════════════════════════════════════════
@app.route('/')
def dashboard():
    db = get_db()
    businesses = db.execute(
        "SELECT * FROM businesses WHERE is_active=1 ORDER BY created_at DESC"
    ).fetchall()

    total_biz = db.execute("SELECT COUNT(*) FROM businesses").fetchone()[0]
    total_rev = db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]

    avg_row = db.execute("SELECT AVG(rating) FROM reviews").fetchone()[0]
    global_avg = round(avg_row, 1) if avg_row else 0.0

    recent = db.execute("""
        SELECT r.*, b.business_name FROM reviews r
        JOIN businesses b ON b.id = r.business_id
        ORDER BY r.created_at DESC LIMIT 6
    """).fetchall()

    # Attach stats to each business
    biz_list = []
    for b in businesses:
        avg, total, _ = business_stats(b['id'])
        biz_list.append({'b': b, 'avg': avg, 'total': total})

    return render_template('dashboard.html',
        biz_list=biz_list,
        total_businesses=total_biz,
        total_reviews=total_rev,
        global_avg=global_avg,
        recent_reviews=recent,
        base_url=app.config['BASE_URL'],
    )


# ═══════════════════════════════════════════════════════════
#  ADD BUSINESS
# ═══════════════════════════════════════════════════════════
@app.route('/add-business', methods=['GET', 'POST'])
@csrf_protect
def add_business():
    editing = False
    business = None

    if request.method == 'POST':
        name       = sanitize(request.form.get('business_name'), 200)
        maps_link  = sanitize(request.form.get('google_maps_link'), 500)
        btype      = sanitize(request.form.get('business_type'), 100)
        desc       = sanitize(request.form.get('description'), 500)
        phone      = sanitize(request.form.get('phone'), 30)
        website    = sanitize(request.form.get('website'), 300)
        qr_color   = sanitize(request.form.get('qr_color', '#000000'), 10)

        if not name:
            flash('Business name is required.', 'danger')
            return redirect(url_for('add_business'))
        if not maps_link:
            flash('Google Maps link is required.', 'danger')
            return redirect(url_for('add_business'))
        if not validate_maps_url(maps_link):
            flash('Please enter a valid Google Maps URL (maps.google.com or goo.gl link).', 'danger')
            return redirect(url_for('add_business'))

        db = get_db()
        db.execute("""
            INSERT INTO businesses (business_name, business_type, google_maps_link,
                description, phone, website, qr_color)
            VALUES (?,?,?,?,?,?,?)
        """, (name, btype, maps_link, desc, phone, website, qr_color))
        db.commit()
        new_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

        flash(f'✅ "{name}" added successfully! Your QR code is ready.', 'success')
        return redirect(url_for('business_detail', business_id=new_id))

    return render_template('add_business.html', editing=editing, business=business)


# ═══════════════════════════════════════════════════════════
#  EDIT BUSINESS
# ═══════════════════════════════════════════════════════════
@app.route('/business/<int:business_id>/edit', methods=['GET', 'POST'])
@csrf_protect
def edit_business(business_id):
    db = get_db()
    business = db.execute("SELECT * FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not business:
        abort(404)

    if request.method == 'POST':
        name      = sanitize(request.form.get('business_name'), 200)
        maps_link = sanitize(request.form.get('google_maps_link'), 500)
        btype     = sanitize(request.form.get('business_type'), 100)
        desc      = sanitize(request.form.get('description'), 500)
        phone     = sanitize(request.form.get('phone'), 30)
        website   = sanitize(request.form.get('website'), 300)
        qr_color  = sanitize(request.form.get('qr_color', '#000000'), 10)

        if not name or not maps_link:
            flash('Name and Maps link are required.', 'danger')
            return redirect(url_for('edit_business', business_id=business_id))
        if not validate_maps_url(maps_link):
            flash('Please enter a valid Google Maps URL.', 'danger')
            return redirect(url_for('edit_business', business_id=business_id))

        db.execute("""
            UPDATE businesses SET business_name=?, business_type=?, google_maps_link=?,
            description=?, phone=?, website=?, qr_color=?
            WHERE id=?
        """, (name, btype, maps_link, desc, phone, website, qr_color, business_id))
        db.commit()
        flash('✅ Business updated successfully!', 'success')
        return redirect(url_for('business_detail', business_id=business_id))

    return render_template('add_business.html', editing=True, business=business)


# ═══════════════════════════════════════════════════════════
#  DELETE BUSINESS
# ═══════════════════════════════════════════════════════════
@app.route('/business/<int:business_id>/delete', methods=['POST'])
@csrf_protect
def delete_business(business_id):
    db = get_db()
    row = db.execute("SELECT business_name FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not row:
        abort(404)
    name = row['business_name']
    db.execute("DELETE FROM businesses WHERE id=?", (business_id,))
    db.commit()
    flash(f'🗑️ "{name}" and all its reviews have been deleted.', 'info')
    return redirect(url_for('dashboard'))


# ═══════════════════════════════════════════════════════════
#  BUSINESS DETAIL / ANALYTICS
# ═══════════════════════════════════════════════════════════
@app.route('/business/<int:business_id>')
def business_detail(business_id):
    db = get_db()
    business = db.execute("SELECT * FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not business:
        abort(404)

    reviews = db.execute("""
        SELECT * FROM reviews WHERE business_id=? ORDER BY created_at DESC
    """, (business_id,)).fetchall()

    avg, total, dist = business_stats(business_id)
    dist_pct = {s: round((dist[s]/total)*100) if total else 0 for s in range(1,6)}
    review_url = f"{app.config['BASE_URL']}/review/{business_id}"

    return render_template('reviews.html',
        business=business,
        reviews=reviews,
        avg=avg,
        total=total,
        rating_dist=dist,
        dist_pct=dist_pct,
        review_url=review_url,
    )


# ═══════════════════════════════════════════════════════════
#  PUBLIC REVIEW PAGE  (customer-facing)
# ═══════════════════════════════════════════════════════════
@app.route('/review/<int:business_id>', methods=['GET'])
def public_review(business_id):
    db = get_db()
    business = db.execute(
        "SELECT * FROM businesses WHERE id=? AND is_active=1", (business_id,)
    ).fetchone()
    if not business:
        abort(404)

    recent = db.execute("""
        SELECT * FROM reviews WHERE business_id=?
        ORDER BY created_at DESC LIMIT 5
    """, (business_id,)).fetchall()

    avg, total, _ = business_stats(business_id)
    return render_template('public_review.html',
        business=business, recent_reviews=recent, avg=avg, total=total)


# ═══════════════════════════════════════════════════════════
#  SUBMIT REVIEW
# ═══════════════════════════════════════════════════════════
@app.route('/review/<int:business_id>/submit', methods=['POST'])
@csrf_protect
def submit_review(business_id):
    db = get_db()
    business = db.execute(
        "SELECT * FROM businesses WHERE id=? AND is_active=1", (business_id,)
    ).fetchone()
    if not business:
        abort(404)

    try:
        rating = int(request.form.get('rating', 0))
    except (ValueError, TypeError):
        rating = 0

    if rating < 1 or rating > 5:
        flash('Please select a star rating.', 'danger')
        return redirect(url_for('public_review', business_id=business_id))

    customer_name = sanitize(request.form.get('customer_name', 'Anonymous'), 150) or 'Anonymous'
    review_text   = sanitize(request.form.get('review_text', ''), 1000)
    client_ip     = get_client_ip()

    # Duplicate prevention: same IP + same business within 24 hours
    cutoff = (datetime.utcnow() - timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
    existing = db.execute("""
        SELECT id FROM reviews
        WHERE business_id=? AND ip_address=? AND created_at >= ?
    """, (business_id, client_ip, cutoff)).fetchone()

    if existing:
        flash('⚠️ You have already submitted a review for this business in the last 24 hours.', 'warning')
        return redirect(url_for('public_review', business_id=business_id))

    db.execute("""
        INSERT INTO reviews (business_id, customer_name, rating, review_text, ip_address)
        VALUES (?,?,?,?,?)
    """, (business_id, customer_name, rating, review_text, client_ip))
    db.commit()

    flash('🎉 Thank you for your review!', 'success')
    return redirect(url_for('thank_you', business_id=business_id))


# ═══════════════════════════════════════════════════════════
#  THANK YOU PAGE
# ═══════════════════════════════════════════════════════════
@app.route('/review/<int:business_id>/thanks')
def thank_you(business_id):
    db = get_db()
    business = db.execute("SELECT * FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not business:
        abort(404)
    return render_template('thank_you.html', business=business)


# ═══════════════════════════════════════════════════════════
#  DELETE REVIEW (admin)
# ═══════════════════════════════════════════════════════════
@app.route('/review-delete/<int:review_id>', methods=['POST'])
@csrf_protect
def delete_review(review_id):
    db = get_db()
    row = db.execute("SELECT business_id FROM reviews WHERE id=?", (review_id,)).fetchone()
    if not row:
        abort(404)
    business_id = row['business_id']
    db.execute("DELETE FROM reviews WHERE id=?", (review_id,))
    db.commit()
    flash('🗑️ Review deleted.', 'info')
    return redirect(url_for('business_detail', business_id=business_id))


# ═══════════════════════════════════════════════════════════
#  API: Analytics JSON
# ═══════════════════════════════════════════════════════════
@app.route('/api/analytics/<int:business_id>')
def analytics_json(business_id):
    db = get_db()
    business = db.execute("SELECT * FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not business:
        abort(404)
    avg, total, dist = business_stats(business_id)
    return jsonify({
        'business': business['business_name'],
        'average': avg,
        'total': total,
        'distribution': dist,
    })


# ═══════════════════════════════════════════════════════════
#  DOWNLOAD QR as PNG (server-generated via PIL)
# ═══════════════════════════════════════════════════════════
@app.route('/business/<int:business_id>/download-qr')
def download_qr(business_id):
    """Generate QR PNG server-side using PIL + a simple QR matrix."""
    db = get_db()
    business = db.execute("SELECT * FROM businesses WHERE id=?", (business_id,)).fetchone()
    if not business:
        abort(404)

    review_url = f"{app.config['BASE_URL']}/review/{business_id}"
    color_hex  = business['qr_color'] or '#000000'
    name       = business['business_name']

    img = _generate_qr_image(review_url, name, color_hex)

    import io
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    safe_name = ''.join(c if c.isalnum() or c in '-_' else '_' for c in name)
    return send_file(buf, mimetype='image/png',
                     as_attachment=True,
                     download_name=f"{safe_name}_QR.png")


def _generate_qr_image(url: str, business_name: str, color_hex: str = '#000000'):
    """
    Generate a real scannable QR code PNG.
    Uses the qrcode library if available, otherwise falls back to PIL placeholder.
    Run: pip install qrcode[pil]
    """
    from PIL import Image, ImageDraw, ImageFont

    # Parse hex color to RGB
    try:
        h = color_hex.lstrip('#')
        fill = tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        fill = (0, 0, 0)

    try:
        # ── Real QR code via qrcode library ──────────────────
        import qrcode

        qr = qrcode.QRCode(
            version=None,                          # auto-size
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)

        qr_img = qr.make_image(fill_color=fill, back_color=(255, 255, 255))
        qr_img = qr_img.convert('RGB')

        # Add label strip below QR
        qw, qh = qr_img.size
        label_h = 48
        final = Image.new('RGB', (qw, qh + label_h), (255, 255, 255))
        final.paste(qr_img, (0, 0))

        draw = ImageDraw.Draw(final)
        label = f"⭐ Scan to review: {business_name[:32]}"
        try:
            font = ImageFont.truetype("arial.ttf", 14)
        except Exception:
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
            except Exception:
                font = ImageFont.load_default()

        try:
            bbox = draw.textbbox((0, 0), label, font=font)
            tw = bbox[2] - bbox[0]
        except Exception:
            tw = len(label) * 8

        x = max(10, (qw - tw) // 2)
        draw.text((x, qh + 10), label, fill=(60, 60, 60), font=font)
        return final

    except ImportError:
        # ── Fallback: plain PIL placeholder with URL text ────
        img = Image.new('RGB', (300, 340), (255, 255, 255))
        draw = ImageDraw.Draw(img)

        # Draw border frame
        draw.rectangle([15, 15, 285, 285], outline=fill, width=6)
        draw.rectangle([30, 30, 270, 270], outline=fill, width=2)

        # QR icon text
        try:
            font_big = ImageFont.truetype("arial.ttf", 48)
            font_sm  = ImageFont.truetype("arial.ttf", 11)
        except Exception:
            font_big = ImageFont.load_default()
            font_sm  = ImageFont.load_default()

        draw.text((110, 100), "QR", fill=fill, font=font_big)
        draw.text((20, 295), f"pip install qrcode[pil]  then restart", fill=(150, 150, 150), font=font_sm)
        draw.text((20, 312), business_name[:36], fill=(80, 80, 80), font=font_sm)
        return img


# ── Favicon (stops 404 noise in logs) ──────────────────────
@app.route('/favicon.ico')
def favicon():
    """Return a simple inline SVG favicon as ICO."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
           '<rect width="32" height="32" rx="6" fill="#FF5A1F"/>'
           '<text x="5" y="24" font-size="22" fill="white">Q</text>'
           '</svg>')
    from flask import Response
    return Response(svg, mimetype='image/svg+xml')


# ── Jinja2 filters ─────────────────────────────────────────
@app.template_filter('format_date')
def format_date(dt_str):
    if not dt_str:
        return ''
    try:
        dt = datetime.strptime(str(dt_str)[:19], '%Y-%m-%d %H:%M:%S')
        return dt.strftime('%b %d, %Y')
    except Exception:
        return str(dt_str)[:10]


@app.template_filter('tojson')
def tojson_filter(val):
    import json
    return json.dumps(val)


# ── Entry point ─────────────────────────────────────────────
if __name__ == "__main__":
    import sys, os

    # Exclude Anaconda/venv site-packages from the watchdog reloader so it
    # does not endlessly restart whenever pydantic/sqlalchemy bytecode changes.
    excluded = []
    for p in sys.path:
        if "site-packages" in p or "dist-packages" in p:
            excluded.append(p)

    app.run(
        host="0.0.0.0",
        port=8080,
        debug=True,
        use_reloader=True,
        reloader_type="stat",
        exclude_patterns=excluded,
    )