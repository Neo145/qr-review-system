import re
from datetime import datetime


def validate_maps_url(url: str) -> bool:
    """
    Validate that a URL is a plausible Google Maps link.
    Accepts maps.google.com, google.com/maps, goo.gl, maps.app.goo.gl, etc.
    """
    if not url:
        return False
    patterns = [
        r'https?://(www\.)?maps\.google\.',
        r'https?://(www\.)?google\.[a-z]+/maps',
        r'https?://goo\.gl/',
        r'https?://maps\.app\.goo\.gl/',
    ]
    return any(re.match(p, url) for p in patterns)


def sanitize_text(text: str, max_length: int = 1000) -> str:
    """Strip excessive whitespace and truncate to max_length."""
    if not text:
        return ''
    return text.strip()[:max_length]


def get_star_percentage(rating_dist: dict, star: int, total: int) -> int:
    """Return percentage of reviews with a given star rating."""
    if total == 0:
        return 0
    return round((rating_dist.get(star, 0) / total) * 100)


def format_datetime(dt: datetime) -> str:
    """Human-friendly date string."""
    if not dt:
        return ''
    return dt.strftime('%b %d, %Y %I:%M %p')


def get_rating_label(avg: float) -> str:
    """Return a human label for an average rating."""
    if avg >= 4.5:
        return 'Excellent'
    elif avg >= 4.0:
        return 'Very Good'
    elif avg >= 3.0:
        return 'Good'
    elif avg >= 2.0:
        return 'Fair'
    elif avg > 0:
        return 'Poor'
    return 'No Ratings Yet'


def get_client_ip(request) -> str:
    """Extract the real client IP, accounting for proxies."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers['X-Forwarded-For'].split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'
