from app import db
from datetime import datetime


class HabitRecovery(db.Model):
    __tablename__ = 'habit_recoveries'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    habit_id = db.Column(db.Integer, db.ForeignKey('habits.id'), nullable=False, index=True)
    missed_date = db.Column(db.Date, nullable=False, index=True)
    suggested_action = db.Column(db.String(255), nullable=False)
    micro_steps_detail = db.Column(db.Text, default='')
    status = db.Column(db.String(20), default='suggested', index=True)  # 'suggested', 'in_progress', 'completed', 'dismissed'
    xp_reward = db.Column(db.Integer, default=10)
    accepted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    dismissed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    habit = db.relationship('Habit', backref=db.backref('recoveries', lazy='dynamic', cascade='all, delete-orphan'))
    user = db.relationship('User', backref=db.backref('recoveries', lazy='dynamic', cascade='all, delete-orphan'))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'habit_id', 'missed_date', name='uq_user_habit_missed_date'),
    )

    @property
    def status_label(self):
        labels = {
            'suggested': 'Suggested',
            'in_progress': 'In Progress',
            'completed': 'Completed',
            'dismissed': 'Dismissed'
        }
        return labels.get(self.status, self.status.capitalize())

    @property
    def status_badge_class(self):
        badges = {
            'suggested': 'bg-warning-subtle text-warning border border-warning',
            'in_progress': 'bg-primary-subtle text-primary border border-primary',
            'completed': 'bg-success-subtle text-success border border-success',
            'dismissed': 'bg-secondary-subtle text-secondary border border-secondary'
        }
        return badges.get(self.status, 'bg-light text-dark')

    def __repr__(self):
        return f'<HabitRecovery habit={self.habit_id} date={self.missed_date} status={self.status}>'
