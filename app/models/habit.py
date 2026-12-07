from app import db
from datetime import datetime, date, timedelta


class HabitCategory(db.Model):
    __tablename__ = 'habit_categories'

    id        = db.Column(db.Integer, primary_key=True)
    name      = db.Column(db.String(50), nullable=False, unique=True)
    icon      = db.Column(db.String(50), default='fa-star')
    color     = db.Column(db.String(20), default='#6366f1')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    habits = db.relationship('Habit', backref='category', lazy='dynamic')

    def __repr__(self):
        return f'<HabitCategory {self.name}>'


class Habit(db.Model):
    __tablename__ = 'habits'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey('habit_categories.id'), nullable=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, default='')
    frequency = db.Column(db.String(20), default='daily')  # 'daily', 'weekly', 'weekdays'
    # Comma-separated weekday numbers (0=Mon..6=Sun) used when frequency='weekdays'
    weekdays = db.Column(db.String(20), default='')
    xp_reward = db.Column(db.Integer, default=10)
    is_active = db.Column(db.Boolean, default=True)
    # Scheduling dates — NULL means "no boundary"
    start_date = db.Column(db.Date, nullable=True, default=None)
    end_date = db.Column(db.Date, nullable=True, default=None)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    logs = db.relationship('HabitLog', backref='habit', lazy='dynamic', cascade='all, delete-orphan')

    # ------------------------------------------------------------------
    # Scheduling helpers
    # ------------------------------------------------------------------

    def is_scheduled_on(self, check_date):
        """Return True if this habit is scheduled on the given date."""
        if not self.is_active:
            return False
        # Date-range boundaries
        effective_start = self.start_date or (self.created_at.date() if self.created_at else date.today())
        if check_date < effective_start:
            return False
        if self.end_date and check_date > self.end_date:
            return False
        # Frequency check
        if self.frequency == 'daily':
            return True
        if self.frequency == 'weekly':
            # Scheduled on the same weekday as the start/created date, each week
            anchor = effective_start
            return check_date.weekday() == anchor.weekday()
        if self.frequency == 'weekdays':
            if not self.weekdays:
                return False
            allowed = [int(d) for d in self.weekdays.split(',') if d.strip().isdigit()]
            return check_date.weekday() in allowed
        return True

    def get_status_on(self, check_date, user=None):
        """
        Returns one of: 'completed', 'not_completed', 'pending', 'upcoming', 'not_scheduled'
        """
        if not self.is_scheduled_on(check_date):
            return 'not_scheduled'
        from app.utils.helpers import today_user
        today = today_user(user or getattr(self, 'owner', None))
        completed = self.logs.filter(HabitLog.completed_at == check_date).first()
        if completed:
            return 'completed'
        if check_date < today:
            return 'not_completed'
        if check_date == today:
            return 'pending'
        return 'upcoming'

    def get_scheduled_dates(self, start, end):
        """Return list of dates in [start, end] when this habit is scheduled."""
        result = []
        current = start
        while current <= end:
            if self.is_scheduled_on(current):
                result.append(current)
            current += timedelta(days=1)
        return result

    def is_completed_today(self, user=None):
        from app.utils.helpers import today_user
        today = today_user(user or getattr(self, 'owner', None))
        return self.logs.filter(
            HabitLog.completed_at == today
        ).first() is not None

    def total_completions(self):
        return self.logs.count()

    def get_schedule_status(self, user=None):
        """
        Returns the habit's scheduling state relative to today:
          'upcoming'  — start_date is in the future
          'active'    — within date range (or no end_date set)
          'ended'     — end_date has passed
        """
        from app.utils.helpers import today_user
        today = today_user(user or getattr(self, 'owner', None))
        effective_start = self.start_date or (self.created_at.date() if self.created_at else today)
        if today < effective_start:
            return 'upcoming'
        if self.end_date and today > self.end_date:
            return 'ended'
        return 'active'

    @property
    def schedule_status(self):
        return self.get_schedule_status()

    def get_status_display(self, check_date=None, user=None):
        """
        Return user-facing status label:
        - If completed:
          - If date-based habit and check_date < end_date: 'In Progress'
          - If due date has arrived (check_date >= end_date) or open-ended: 'Done'
        - If not completed:
          - past: 'Missed'
          - today: 'Pending'
          - future: 'Upcoming'
        """
        from app.utils.helpers import today_user
        today = today_user(user or getattr(self, 'owner', None))
        d = check_date or today
        raw = self.get_status_on(d, user=user)
        if raw == 'completed':
            if self.end_date and d < self.end_date:
                return 'In Progress'
            return 'Done'
        elif raw == 'not_completed':
            return 'Missed'
        elif raw == 'pending':
            return 'Pending'
        elif raw == 'upcoming':
            return 'Upcoming'
        return 'Not Scheduled'

    @property
    def is_ended(self):
        return self.schedule_status == 'ended'

    @property
    def is_upcoming(self):
        return self.schedule_status == 'upcoming'

    def __repr__(self):
        return f'<Habit {self.title}>'


class HabitLog(db.Model):
    __tablename__ = 'habit_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    habit_id = db.Column(db.Integer, db.ForeignKey('habits.id'), nullable=False, index=True)
    completed_at = db.Column(db.Date, default=date.today, nullable=False)
    notes = db.Column(db.Text, default='')
    xp_earned = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Unique: one completion per user+habit+date
    __table_args__ = (
        db.UniqueConstraint('user_id', 'habit_id', 'completed_at',
                            name='uq_user_habit_date'),
    )

    def __repr__(self):
        return f'<HabitLog habit={self.habit_id} date={self.completed_at}>'
