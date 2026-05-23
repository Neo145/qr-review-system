from datetime import datetime
from models import db


class Business(db.Model):
    """Business model — stores registered businesses and their QR code info."""
    __tablename__ = 'businesses'

    id = db.Column(db.Integer, primary_key=True)
    business_name = db.Column(db.String(200), nullable=False)
    business_type = db.Column(db.String(100), nullable=True)   # restaurant, cafe, gym, etc.
    google_maps_link = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    website = db.Column(db.String(300), nullable=True)
    qr_code_path = db.Column(db.String(300), nullable=True)
    qr_color = db.Column(db.String(10), default='#000000')      # custom QR color
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship: one business → many reviews
    reviews = db.relationship('Review', backref='business', lazy=True,
                              cascade='all, delete-orphan')

    def average_rating(self):
        """Calculate average star rating across all reviews."""
        if not self.reviews:
            return 0
        total = sum(r.rating for r in self.reviews)
        return round(total / len(self.reviews), 1)

    def rating_distribution(self):
        """Return count of each star rating (1–5)."""
        dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for r in self.reviews:
            dist[r.rating] = dist.get(r.rating, 0) + 1
        return dist

    def total_reviews(self):
        return len(self.reviews)

    def __repr__(self):
        return f'<Business {self.business_name}>'
