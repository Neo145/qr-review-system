import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, \
    send_from_directory, current_app, abort
from models import db
from models.business import Business
from models.review import Review
from services.qr_service import generate_qr_code, regenerate_qr
from utils.helpers import validate_maps_url, sanitize_text

business_bp = Blueprint('business', __name__)


# ──────────────────────────────────────────────
# DASHBOARD
# ──────────────────────────────────────────────
@business_bp.route('/')
def dashboard():
    businesses = Business.query.filter_by(is_active=True).order_by(Business.created_at.desc()).all()
    total_reviews = Review.query.count()
    total_businesses = Business.query.count()

    # Global average rating
    all_reviews = Review.query.all()
    global_avg = round(sum(r.rating for r in all_reviews) / len(all_reviews), 1) if all_reviews else 0

    # Recent reviews (latest 5)
    recent_reviews = (Review.query
                      .join(Business)
                      .order_by(Review.created_at.desc())
                      .limit(5).all())

    return render_template(
        'dashboard.html',
        businesses=businesses,
        total_reviews=total_reviews,
        total_businesses=total_businesses,
        global_avg=global_avg,
        recent_reviews=recent_reviews,
    )


# ──────────────────────────────────────────────
# ADD BUSINESS
# ──────────────────────────────────────────────
@business_bp.route('/add-business', methods=['GET', 'POST'])
def add_business():
    if request.method == 'POST':
        name = sanitize_text(request.form.get('business_name', ''), 200)
        maps_link = sanitize_text(request.form.get('google_maps_link', ''), 500)
        btype = sanitize_text(request.form.get('business_type', ''), 100)
        description = sanitize_text(request.form.get('description', ''), 500)
        phone = sanitize_text(request.form.get('phone', ''), 30)
        website = sanitize_text(request.form.get('website', ''), 300)
        qr_color = request.form.get('qr_color', '#000000')

        # Validations
        if not name:
            flash('Business name is required.', 'danger')
            return redirect(url_for('business.add_business'))

        if not maps_link:
            flash('Google Maps link is required.', 'danger')
            return redirect(url_for('business.add_business'))

        if not validate_maps_url(maps_link):
            flash('Please enter a valid Google Maps URL (e.g. https://maps.google.com/...).', 'danger')
            return redirect(url_for('business.add_business'))

        # Save business first to get an ID
        business = Business(
            business_name=name,
            business_type=btype,
            google_maps_link=maps_link,
            description=description,
            phone=phone,
            website=website,
            qr_color=qr_color,
        )
        db.session.add(business)
        db.session.commit()

        # Generate QR code using the new ID
        base_url = current_app.config['BASE_URL']
        qr_dir = current_app.config['QR_CODE_DIR']
        review_url = f"{base_url}/review/{business.id}"

        qr_path = generate_qr_code(
            url=review_url,
            business_id=business.id,
            business_name=name,
            color=qr_color,
            qr_dir=qr_dir,
        )
        business.qr_code_path = qr_path
        db.session.commit()

        flash(f'✅ Business "{name}" added and QR code generated!', 'success')
        return redirect(url_for('business.business_detail', business_id=business.id))

    return render_template('add_business.html')


# ──────────────────────────────────────────────
# BUSINESS DETAIL / QR VIEW
# ──────────────────────────────────────────────
@business_bp.route('/business/<int:business_id>')
def business_detail(business_id):
    business = Business.query.get_or_404(business_id)
    reviews = (Review.query
               .filter_by(business_id=business_id)
               .order_by(Review.created_at.desc())
               .all())

    rating_dist = business.rating_distribution()
    total = business.total_reviews()
    avg = business.average_rating()

    # Percentages for the bar chart
    dist_pct = {s: round((rating_dist[s] / total) * 100) if total else 0 for s in range(1, 6)}

    base_url = current_app.config['BASE_URL']
    review_url = f"{base_url}/review/{business.id}"

    return render_template(
        'reviews.html',
        business=business,
        reviews=reviews,
        avg=avg,
        total=total,
        rating_dist=rating_dist,
        dist_pct=dist_pct,
        review_url=review_url,
    )


# ──────────────────────────────────────────────
# EDIT BUSINESS
# ──────────────────────────────────────────────
@business_bp.route('/business/<int:business_id>/edit', methods=['GET', 'POST'])
def edit_business(business_id):
    business = Business.query.get_or_404(business_id)

    if request.method == 'POST':
        name = sanitize_text(request.form.get('business_name', ''), 200)
        maps_link = sanitize_text(request.form.get('google_maps_link', ''), 500)
        btype = sanitize_text(request.form.get('business_type', ''), 100)
        description = sanitize_text(request.form.get('description', ''), 500)
        phone = sanitize_text(request.form.get('phone', ''), 30)
        website = sanitize_text(request.form.get('website', ''), 300)
        qr_color = request.form.get('qr_color', '#000000')

        if not name or not maps_link:
            flash('Name and Maps link are required.', 'danger')
            return redirect(url_for('business.edit_business', business_id=business_id))

        if not validate_maps_url(maps_link):
            flash('Please enter a valid Google Maps URL.', 'danger')
            return redirect(url_for('business.edit_business', business_id=business_id))

        business.business_name = name
        business.google_maps_link = maps_link
        business.business_type = btype
        business.description = description
        business.phone = phone
        business.website = website
        business.qr_color = qr_color

        # Regenerate QR if color changed
        qr_dir = current_app.config['QR_CODE_DIR']
        base_url = current_app.config['BASE_URL']
        qr_path = regenerate_qr(business, base_url, qr_dir)
        business.qr_code_path = qr_path

        db.session.commit()
        flash('✅ Business updated successfully!', 'success')
        return redirect(url_for('business.business_detail', business_id=business_id))

    return render_template('add_business.html', business=business, editing=True)


# ──────────────────────────────────────────────
# DELETE BUSINESS
# ──────────────────────────────────────────────
@business_bp.route('/business/<int:business_id>/delete', methods=['POST'])
def delete_business(business_id):
    business = Business.query.get_or_404(business_id)
    name = business.business_name

    # Remove QR file from disk
    if business.qr_code_path:
        full_path = os.path.join(current_app.static_folder, business.qr_code_path)
        if os.path.exists(full_path):
            os.remove(full_path)

    db.session.delete(business)
    db.session.commit()
    flash(f'🗑️ Business "{name}" and all its reviews have been deleted.', 'info')
    return redirect(url_for('business.dashboard'))


# ──────────────────────────────────────────────
# DOWNLOAD QR CODE
# ──────────────────────────────────────────────
@business_bp.route('/business/<int:business_id>/download-qr')
def download_qr(business_id):
    business = Business.query.get_or_404(business_id)
    if not business.qr_code_path:
        abort(404)

    qr_dir = current_app.config['QR_CODE_DIR']
    filename = os.path.basename(business.qr_code_path)
    safe_name = f"{business.business_name.replace(' ', '_')}_QR.png"

    return send_from_directory(
        qr_dir,
        filename,
        as_attachment=True,
        download_name=safe_name,
    )


# ──────────────────────────────────────────────
# REGENERATE QR CODE
# ──────────────────────────────────────────────
@business_bp.route('/business/<int:business_id>/regenerate-qr', methods=['POST'])
def regen_qr(business_id):
    business = Business.query.get_or_404(business_id)
    qr_dir = current_app.config['QR_CODE_DIR']
    base_url = current_app.config['BASE_URL']
    qr_path = regenerate_qr(business, base_url, qr_dir)
    business.qr_code_path = qr_path
    db.session.commit()
    flash('✅ QR code regenerated successfully!', 'success')
    return redirect(url_for('business.business_detail', business_id=business_id))
