from app import db
from datetime import datetime


class Level(db.Model):
    __tablename__ = 'levels'

    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(50), nullable=False)
    min_xp     = db.Column(db.Integer, nullable=False, default=0)
    max_xp     = db.Column(db.Integer, nullable=False, default=99)
    badge_icon = db.Column(db.String(100), default='fa-star')
    color      = db.Column(db.String(20), default='#6366f1')
    is_active  = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    users = db.relationship('User', backref='level', lazy='dynamic')

    def __repr__(self):
        return f'<Level {self.name} ({self.min_xp}-{self.max_xp} XP)>'


class Badge(db.Model):
    __tablename__ = 'badges'

    id              = db.Column(db.Integer, primary_key=True)
    name            = db.Column(db.String(100), nullable=False)
    description     = db.Column(db.Text, default='')
    icon            = db.Column(db.String(100), default='fa-award')
    color           = db.Column(db.String(20), default='#f59e0b')
    condition_type  = db.Column(db.String(50), nullable=False)
    condition_value = db.Column(db.Integer, nullable=False, default=1)
    is_active       = db.Column(db.Boolean, default=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)

    user_badges = db.relationship('UserBadge', backref='badge', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Badge {self.name}>'


class UserBadge(db.Model):
    __tablename__ = 'user_badges'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    badge_id = db.Column(db.Integer, db.ForeignKey('badges.id'), nullable=False)
    earned_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<UserBadge user={self.user_id} badge={self.badge_id}>'


class XPLog(db.Model):
    __tablename__ = 'xp_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    amount = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(255), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<XPLog user={self.user_id} amount={self.amount}>'
