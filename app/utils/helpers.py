from datetime import date, timedelta
from flask import current_app
import os
import uuid


def get_week_dates():
    """Return a list of 7 date objects starting from Monday of the current week."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def save_avatar(file_storage):
    """Save an uploaded avatar image and return the filename.

    Returns None if file_storage is not a real uploaded file (e.g. a plain
    string carried over from obj= initialisation, or an empty FileStorage).
    """
    # Guard: must be a Werkzeug FileStorage object with an actual filename
    from werkzeug.datastructures import FileStorage
    if not isinstance(file_storage, FileStorage):
        return None
    if not file_storage or not file_storage.filename:
        return None

    ext = os.path.splitext(file_storage.filename)[1].lower()
    allowed = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    if ext not in allowed:
        return None
    filename = f"{uuid.uuid4().hex}{ext}"
    upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'avatars')
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, filename))
    return filename


def paginate_query(query, page, per_page=None):
    """Return a Flask-SQLAlchemy pagination object."""
    if per_page is None:
        per_page = current_app.config.get('ITEMS_PER_PAGE', 10)
    return query.paginate(page=page, per_page=per_page, error_out=False)


def time_ago(dt):
    """Return a human-readable 'time ago' string for a datetime."""
    now = date.today()
    if hasattr(dt, 'date'):
        delta = now - dt.date()
    else:
        delta = now - dt
    days = delta.days
    if days == 0:
        return 'Today'
    elif days == 1:
        return 'Yesterday'
    elif days < 7:
        return f'{days} days ago'
    elif days < 30:
        weeks = days // 7
        return f'{weeks} week{"s" if weeks > 1 else ""} ago'
    elif days < 365:
        months = days // 30
        return f'{months} month{"s" if months > 1 else ""} ago'
    else:
        years = days // 365
        return f'{years} year{"s" if years > 1 else ""} ago'


# ── Timezone helpers ──────────────────────────────────────────────────────────

def get_user_tz(user=None):
    """
    Return a datetime.timezone for the given user.
    Falls back to Asia/Kolkata (IST, UTC+5:30) if not configured or pytz unavailable.
    """
    from datetime import timezone, timedelta as _td
    try:
        import pytz
        tz_name = 'Asia/Kolkata'
        if user:
            from app.models.extras import UserSettings
            s = UserSettings.query.filter_by(user_id=user.id).first()
            if s and s.timezone:
                tz_name = s.timezone
        return pytz.timezone(tz_name)
    except Exception:
        # Fallback: fixed UTC+5:30 offset
        return timezone(_td(hours=5, minutes=30))


def now_user_tz(user=None):
    """Return current datetime in the user's timezone."""
    from datetime import datetime
    tz = get_user_tz(user)
    try:
        import pytz
        return datetime.now(tz)
    except Exception:
        from datetime import timezone
        return datetime.now(tz)


def today_user(user=None):
    """Return today's date in the user's timezone."""
    return now_user_tz(user).date()


def timeago(dt):
    """
    Convert a datetime to a human-readable relative string like '2 hours ago'.
    Works with naive UTC datetimes (the app stores everything as UTC).
    """
    from datetime import datetime, timezone
    if dt is None:
        return ''
    now = datetime.utcnow()
    if hasattr(dt, 'tzinfo') and dt.tzinfo is not None:
        now = datetime.now(timezone.utc)
    diff = now - dt
    secs = int(diff.total_seconds())
    if secs < 0:
        return 'just now'
    if secs < 60:
        return 'just now'
    if secs < 3600:
        m = secs // 60
        return f'{m} minute{"s" if m != 1 else ""} ago'
    if secs < 86400:
        h = secs // 3600
        return f'{h} hour{"s" if h != 1 else ""} ago'
    if secs < 86400 * 7:
        d = secs // 86400
        return f'{d} day{"s" if d != 1 else ""} ago'
    if secs < 86400 * 30:
        w = secs // (86400 * 7)
        return f'{w} week{"s" if w != 1 else ""} ago'
    if secs < 86400 * 365:
        mo = secs // (86400 * 30)
        return f'{mo} month{"s" if mo != 1 else ""} ago'
    y = secs // (86400 * 365)
    return f'{y} year{"s" if y != 1 else ""} ago'
