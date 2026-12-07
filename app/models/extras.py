from app import db
from datetime import datetime, date


# ── Challenges ────────────────────────────────────────────────────────────────

class Challenge(db.Model):
    __tablename__ = 'challenges'

    id             = db.Column(db.Integer, primary_key=True)
    title          = db.Column(db.String(120), nullable=False)
    description    = db.Column(db.Text, default='')
    icon           = db.Column(db.String(60), default='fa-trophy')
    color          = db.Column(db.String(20), default='#6366f1')
    challenge_type = db.Column(db.String(40), default='completions')  # 'completions', 'streak', 'minutes'
    xp_reward      = db.Column(db.Integer, default=50)
    duration_days  = db.Column(db.Integer, default=7)    # kept for backward compat
    target_count   = db.Column(db.Integer, default=7)    # number of completions/days/minutes needed
    target_unit    = db.Column(db.String(30), default='completions')  # 'completions', 'days', 'minutes'
    start_date     = db.Column(db.Date, nullable=True)   # challenge window start
    end_date       = db.Column(db.Date, nullable=True)   # challenge window end
    is_active      = db.Column(db.Boolean, default=True)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    participants = db.relationship('UserChallenge', backref='challenge',
                                   lazy='dynamic', cascade='all, delete-orphan')

    @property
    def is_open_for_joining(self):
        """True if the challenge is currently accepting new participants."""
        if not self.is_active:
            return False
        today = date.today()
        if self.start_date and today < self.start_date:
            return False
        if self.end_date and today > self.end_date:
            return False
        return True

    @property
    def status_label(self):
        today = date.today()
        if not self.is_active:
            return 'Inactive'
        if self.start_date and today < self.start_date:
            return 'Upcoming'
        if self.end_date and today > self.end_date:
            return 'Ended'
        return 'Active'


class UserChallenge(db.Model):
    __tablename__ = 'user_challenges'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'),      nullable=False, index=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=False)
    habit_id     = db.Column(db.Integer, db.ForeignKey('habits.id'),     nullable=True)   # user's selected habit
    joined_at    = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    progress     = db.Column(db.Integer, default=0)   # cached completions so far
    is_complete  = db.Column(db.Boolean, default=False)
    reward_claimed = db.Column(db.Boolean, default=False)  # prevent double-award

    # Unique: one participation per user per challenge
    __table_args__ = (
        db.UniqueConstraint('user_id', 'challenge_id', name='uq_user_challenge'),
    )

    selected_habit = db.relationship('Habit', foreign_keys=[habit_id],
                                     backref=db.backref('challenge_participations', lazy='dynamic'))

    def calculate_progress(self):
        """
        Calculate progress based on challenge_type:
          - 'completions': count unique habit completions in the window
          - 'streak':      count the current consecutive-day streak of the habit
          - 'minutes':     sum (work_minutes × sessions_done) from focus sessions
        Never double-counts. Returns an integer.
        """
        from app.models.habit import HabitLog
        if not self.habit_id:
            return 0

        ch = self.challenge
        join_date = self.joined_at.date() if self.joined_at else date.min
        window_start = max(join_date, ch.start_date) if ch.start_date else join_date
        window_end   = ch.end_date or date.today()

        # ── Completions ───────────────────────────────────────────────
        if ch.challenge_type in ('completions', 'minutes'):
            if ch.challenge_type == 'minutes':
                # Sum focus-session minutes for the linked habit
                from app.models.extras import FocusSession
                rows = FocusSession.query.filter(
                    FocusSession.user_id  == self.user_id,
                    FocusSession.habit_id == self.habit_id,
                    db.func.date(FocusSession.started_at) >= window_start,
                    db.func.date(FocusSession.started_at) <= window_end,
                ).all()
                return sum(r.work_minutes * r.sessions_done for r in rows)

            # Count unique habit-log completions in the window
            return HabitLog.query.filter(
                HabitLog.user_id      == self.user_id,
                HabitLog.habit_id     == self.habit_id,
                HabitLog.completed_at >= window_start,
                HabitLog.completed_at <= window_end,
            ).count()

        # ── Streak ────────────────────────────────────────────────────
        if ch.challenge_type == 'streak':
            # Fetch all completions in the window, sorted ascending
            logs = HabitLog.query.filter(
                HabitLog.user_id      == self.user_id,
                HabitLog.habit_id     == self.habit_id,
                HabitLog.completed_at >= window_start,
                HabitLog.completed_at <= window_end,
            ).order_by(HabitLog.completed_at.asc()).all()

            if not logs:
                return 0

            completed_dates = {log.completed_at for log in logs}
            today = date.today()

            # Build the set of dates the habit was scheduled within the window
            from app.models.habit import Habit
            habit = Habit.query.get(self.habit_id)
            if not habit:
                return 0

            scheduled = set(habit.get_scheduled_dates(window_start, min(window_end, today)))
            if not scheduled:
                return 0

            # Walk backwards from today (or window_end) to find current streak
            check = min(window_end, today)
            streak = 0
            while check >= window_start:
                if check in scheduled:
                    if check in completed_dates:
                        streak += 1
                    else:
                        # Missed a required scheduled day — streak broken
                        break
                check -= __import__('datetime').timedelta(days=1)

            return streak

        return 0

    # ── Weekly-completion helper (for 'completions' challenges with weekly cadence) ──
    def calculate_weekly_progress(self):
        """
        For challenges where target_unit = 'weeks', counts distinct calendar-weeks
        in which the habit was completed at least once within the challenge window.
        """
        from app.models.habit import HabitLog
        if not self.habit_id:
            return 0
        ch = self.challenge
        join_date    = self.joined_at.date() if self.joined_at else date.min
        window_start = max(join_date, ch.start_date) if ch.start_date else join_date
        window_end   = ch.end_date or date.today()

        logs = HabitLog.query.filter(
            HabitLog.user_id      == self.user_id,
            HabitLog.habit_id     == self.habit_id,
            HabitLog.completed_at >= window_start,
            HabitLog.completed_at <= window_end,
        ).all()

        weeks = {log.completed_at.isocalendar()[:2] for log in logs}
        return len(weeks)


# ── Journal ───────────────────────────────────────────────────────────────────

class JournalEntry(db.Model):
    __tablename__ = 'journal_entries'

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title      = db.Column(db.String(150), default='')
    content    = db.Column(db.Text, nullable=False)
    mood       = db.Column(db.String(20), default='neutral')
    tags       = db.Column(db.String(255), default='')
    entry_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('journal_entries', lazy='dynamic'))


# ── Mood Tracker ──────────────────────────────────────────────────────────────

class MoodEntry(db.Model):
    __tablename__ = 'mood_entries'

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    mood        = db.Column(db.String(20), nullable=False)   # great/good/okay/bad/awful
    mood_score  = db.Column(db.Integer,   default=3)         # 1-5
    note        = db.Column(db.String(255), default='')
    entry_date  = db.Column(db.Date, default=date.today)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


# ── User Settings ─────────────────────────────────────────────────────────────

class UserSettings(db.Model):
    __tablename__ = 'user_settings'

    id                    = db.Column(db.Integer, primary_key=True)
    user_id               = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    theme                 = db.Column(db.String(20), default='light')
    sidebar_collapsed     = db.Column(db.Boolean, default=False)
    email_notifications   = db.Column(db.Boolean, default=True)
    daily_reminder        = db.Column(db.Boolean, default=True)
    reminder_time         = db.Column(db.String(10), default='08:00')
    pomodoro_work_mins    = db.Column(db.Integer, default=25)
    pomodoro_break_mins   = db.Column(db.Integer, default=5)
    pomodoro_long_break   = db.Column(db.Integer, default=15)
    timezone              = db.Column(db.String(60), default='UTC')
    language              = db.Column(db.String(10), default='en')
    show_xp_bar           = db.Column(db.Boolean, default=True)
    public_profile        = db.Column(db.Boolean, default=False)
    onboarding_completed  = db.Column(db.Boolean, default=False)
    updated_at            = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Habit Library (template habits users can clone) ───────────────────────────

class HabitTemplate(db.Model):
    __tablename__ = 'habit_templates'

    id           = db.Column(db.Integer, primary_key=True)
    title        = db.Column(db.String(100), nullable=False)
    description  = db.Column(db.Text, default='')
    category     = db.Column(db.String(50), default='General')
    icon         = db.Column(db.String(60), default='fa-star')
    color        = db.Column(db.String(20), default='#6366f1')
    frequency    = db.Column(db.String(20), default='daily')
    xp_reward    = db.Column(db.Integer, default=10)
    difficulty   = db.Column(db.String(20), default='medium')   # easy/medium/hard
    tags         = db.Column(db.String(255), default='')
    is_featured  = db.Column(db.Boolean, default=False)
    is_published = db.Column(db.Boolean, default=True)   # admin can unpublish
    clone_count  = db.Column(db.Integer, default=0)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at   = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Rewards ───────────────────────────────────────────────────────────────────

class Reward(db.Model):
    __tablename__ = 'rewards'

    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, default='')
    icon        = db.Column(db.String(60), default='fa-gift')
    color       = db.Column(db.String(20), default='#f59e0b')
    category    = db.Column(db.String(50), default='General')
    xp_cost     = db.Column(db.Integer, default=100)
    stock       = db.Column(db.Integer, default=-1)   # -1 = unlimited
    is_active   = db.Column(db.Boolean, default=True)
    start_date  = db.Column(db.Date, nullable=True)
    end_date    = db.Column(db.Date, nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    redemptions = db.relationship('UserReward', backref='reward',
                                  lazy='dynamic', cascade='all, delete-orphan')

    @property
    def is_available(self):
        """True if reward is active, within date window, and in stock."""
        if not self.is_active:
            return False
        today = date.today()
        if self.start_date and today < self.start_date:
            return False
        if self.end_date and today > self.end_date:
            return False
        if self.stock == 0:
            return False
        return True

    @property
    def redemption_count(self):
        return self.redemptions.count()


class UserReward(db.Model):
    __tablename__ = 'user_rewards'

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'),    nullable=False, index=True)
    reward_id   = db.Column(db.Integer, db.ForeignKey('rewards.id'),  nullable=False)
    redeemed_at = db.Column(db.DateTime, default=datetime.utcnow)
    xp_spent    = db.Column(db.Integer, default=0)


# ── Focus / Pomodoro sessions ─────────────────────────────────────────────────

class FocusSession(db.Model):
    __tablename__ = 'focus_sessions'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    habit_id     = db.Column(db.Integer, db.ForeignKey('habits.id'), nullable=True)
    work_minutes = db.Column(db.Integer, default=25)
    sessions_done = db.Column(db.Integer, default=1)
    note         = db.Column(db.String(255), default='')
    started_at   = db.Column(db.DateTime, default=datetime.utcnow)
    ended_at     = db.Column(db.DateTime, nullable=True)
    habit_completed = db.Column(db.Boolean, default=False)
