from app import db, login
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(20), default='user')  # 'user' or 'admin'
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    avatar = db.Column(db.String(255), default='default_avatar.png')
    bio = db.Column(db.Text, default='')

    # Gamification
    xp = db.Column(db.Integer, default=0)
    level_id = db.Column(db.Integer, db.ForeignKey('levels.id'), nullable=True)
    current_streak = db.Column(db.Integer, default=0)
    longest_streak = db.Column(db.Integer, default=0)

    # Auth
    reset_token = db.Column(db.String(100), unique=True, nullable=True)
    reset_token_expiry = db.Column(db.DateTime, nullable=True)

    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime, nullable=True, default=None)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    habits = db.relationship('Habit', backref='owner', lazy='dynamic', cascade='all, delete-orphan')
    habit_logs = db.relationship('HabitLog', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    badges = db.relationship('UserBadge', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    xp_logs = db.relationship('XPLog', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    password_resets = db.relationship('PasswordReset', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 'admin'

    def get_level_name(self):
        if self.level:
            return self.level.name
        return 'Novice'

    def get_avatar_url(self):
        return f'/static/uploads/avatars/{self.avatar}'

    def unread_notifications_count(self):
        return self.notifications.filter_by(is_read=False).count()

    def pending_recoveries_count(self):
        from app.models.recovery import HabitRecovery
        return self.recoveries.filter(HabitRecovery.status.in_(['suggested', 'in_progress'])).count()

    def mature_plants_count(self):
        from app.models.garden import GardenPlant
        return self.garden_plants.filter(GardenPlant.stage >= 5).count()

    def __repr__(self):
        return f'<User {self.username}>'


class PasswordReset(db.Model):
    __tablename__ = 'password_resets'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    token = db.Column(db.String(100), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
