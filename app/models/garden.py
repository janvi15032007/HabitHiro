from app import db
from datetime import datetime


class GardenPlant(db.Model):
    __tablename__ = 'garden_plants'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    habit_id = db.Column(db.Integer, db.ForeignKey('habits.id'), nullable=False, index=True)
    species = db.Column(db.String(50), default='Emerald Sprout')
    stage = db.Column(db.Integer, default=1)  # 1: Seed, 2: Sprout, 3: Growing Plant, 4: Flowering Plant, 5: Mature Plant
    growth_points = db.Column(db.Integer, default=0)
    water_count = db.Column(db.Integer, default=0)
    last_watered_at = db.Column(db.DateTime, nullable=True)
    health_status = db.Column(db.String(20), default='healthy')  # 'thriving', 'healthy', 'thirsty'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    habit = db.relationship('Habit', backref=db.backref('garden_plant', uselist=False, cascade='all, delete-orphan'))
    user = db.relationship('User', backref=db.backref('garden_plants', lazy='dynamic', cascade='all, delete-orphan'))

    STAGE_NAMES = {
        1: 'Seed',
        2: 'Sprout',
        3: 'Growing Plant',
        4: 'Flowering Plant',
        5: 'Mature Plant'
    }

    STAGE_THRESHOLDS = {
        1: (0, 2),
        2: (3, 6),
        3: (7, 13),
        4: (14, 20),
        5: (21, 999999)
    }

    @property
    def stage_name(self):
        return self.STAGE_NAMES.get(self.stage, 'Seed')

    @property
    def next_milestone_completions(self):
        if self.stage == 1:
            return 3
        elif self.stage == 2:
            return 7
        elif self.stage == 3:
            return 14
        elif self.stage == 4:
            return 21
        return None  # Mature

    @property
    def progress_to_next_stage(self):
        if self.stage >= 5:
            return 100
        min_c, max_c = self.STAGE_THRESHOLDS[self.stage]
        next_target = self.next_milestone_completions
        current_in_tier = max(0, self.growth_points - min_c)
        needed_in_tier = max(1, next_target - min_c)
        return min(100, int((current_in_tier / needed_in_tier) * 100))

    @property
    def completions_to_next_stage(self):
        if self.stage >= 5:
            return 0
        target = self.next_milestone_completions
        return max(0, target - self.growth_points)

    def calculate_stage(self, count):
        if count >= 21:
            return 5
        elif count >= 14:
            return 4
        elif count >= 7:
            return 3
        elif count >= 3:
            return 2
        return 1

    def sync_growth(self):
        """Update growth points and stage based on verified completions in HabitLog."""
        from app.models.habit import HabitLog
        count = HabitLog.query.filter_by(habit_id=self.habit_id, user_id=self.user_id).count()
        self.growth_points = count
        self.stage = self.calculate_stage(count)
        return self.stage

    def __repr__(self):
        return f'<GardenPlant habit={self.habit_id} stage={self.stage_name} points={self.growth_points}>'
