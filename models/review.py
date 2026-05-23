from datetime import datetime
from models import db


class Review(db.Model):
    """Review model — stores customer reviews for a business."""
    __tablename__ = 'reviews'

    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey('businesses.id'), nullable=False)
    customer_name = db.Column(db.String(150), nullable=True, default='Anonymous')
    rating = db.Column(db.Integer, nullable=False)          # 1 – 5 stars
    review_text = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)    # for duplicate prevention
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def star_display(self):
        """Return filled + empty star string."""
        return '★' * self.rating + '☆' * (5 - self.rating)

    def __repr__(self):
        return f'<Review {self.id} | {self.rating}★ for Business {self.business_id}>'
