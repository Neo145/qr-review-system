from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from models import db
from models.business import Business
from models.review import Review
from utils.helpers import sanitize_text, get_client_ip

review_bp = Blueprint('review', __name__)


# ──────────────────────────────────────────────
# PUBLIC REVIEW PAGE  (customers land here)
# ──────────────────────────────────────────────
@review_bp.route('/review/<int:business_id>', methods=['GET'])
def public_review(business_id):
    business = Business.query.filter_by(id=business_id, is_active=True).first_or_404()
    recent = (Review.query
              .filter_by(business_id=business_id)
              .order_by(Review.created_at.desc())
              .limit(5).all())

    avg = business.average_rating()
    total = business.total_reviews()

    return render_template(
        'public_review.html',
        business=business,
        recent_reviews=recent,
        avg=avg,
        total=total,
    )


# ──────────────────────────────────────────────
# SUBMIT REVIEW
# ──────────────────────────────────────────────
@review_bp.route('/review/<int:business_id>/submit', methods=['POST'])
def submit_review(business_id):
    business = Business.query.filter_by(id=business_id, is_active=True).first_or_404()

    # --- Validate rating ---
    try:
        rating = int(request.form.get('rating', 0))
    except (ValueError, TypeError):
        rating = 0

    if rating < 1 or rating > 5:
        flash('Please select a star rating between 1 and 5.', 'danger')
        return redirect(url_for('review.public_review', business_id=business_id))

    # --- Sanitize inputs ---
    customer_name = sanitize_text(request.form.get('customer_name', 'Anonymous'), 150) or 'Anonymous'
    review_text = sanitize_text(request.form.get('review_text', ''), 1000)
    client_ip = get_client_ip(request)

    # --- Duplicate prevention: same IP, same business within 24h ---
    from datetime import datetime, timedelta
    one_day_ago = datetime.utcnow() - timedelta(hours=24)
    existing = (Review.query
                .filter_by(business_id=business_id, ip_address=client_ip)
                .filter(Review.created_at >= one_day_ago)
                .first())

    if existing:
        flash('⚠️ You have already submitted a review for this business in the last 24 hours.', 'warning')
        return redirect(url_for('review.public_review', business_id=business_id))

    # --- Save review ---
    review = Review(
        business_id=business_id,
        customer_name=customer_name,
        rating=rating,
        review_text=review_text,
        ip_address=client_ip,
    )
    db.session.add(review)
    db.session.commit()

    flash('🎉 Thank you for your review!', 'success')
    return redirect(url_for('review.thank_you', business_id=business_id))


# ──────────────────────────────────────────────
# THANK YOU PAGE
# ──────────────────────────────────────────────
@review_bp.route('/review/<int:business_id>/thanks')
def thank_you(business_id):
    business = Business.query.get_or_404(business_id)
    return render_template('thank_you.html', business=business)


# ──────────────────────────────────────────────
# DELETE SINGLE REVIEW  (admin)
# ──────────────────────────────────────────────
@review_bp.route('/review/<int:review_id>/delete', methods=['POST'])
def delete_review(review_id):
    review = Review.query.get_or_404(review_id)
    business_id = review.business_id
    db.session.delete(review)
    db.session.commit()
    flash('🗑️ Review deleted.', 'info')
    return redirect(url_for('business.business_detail', business_id=business_id))


# ──────────────────────────────────────────────
# API: Analytics JSON endpoint
# ──────────────────────────────────────────────
@review_bp.route('/api/analytics/<int:business_id>')
def analytics_json(business_id):
    """Return rating distribution as JSON — used by Chart.js on the detail page."""
    business = Business.query.get_or_404(business_id)
    dist = business.rating_distribution()
    return jsonify({
        'business': business.business_name,
        'average': business.average_rating(),
        'total': business.total_reviews(),
        'distribution': dist,
    })
