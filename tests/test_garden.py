import pytest
from datetime import date, timedelta
from app import db
from app.models import User, Habit, HabitLog, GardenPlant
from app.services.garden_service import sync_user_garden, get_garden_stats, advance_plant_growth
from app.services.habit_service import complete_habit


@pytest.fixture
def auth_user(app):
    with app.app_context():
        user = User(username='gardener', email='gardener@example.com')
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()
        return user.id


def test_plant_stages_and_thresholds(app, auth_user):
    """Test that all 5 growth stages advance accurately based on completions count."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(user_id=user.id, title='Daily Meditation', frequency='daily')
        db.session.add(habit)
        db.session.commit()

        # Initial sync -> Stage 1: Seed (0 completions)
        plants = sync_user_garden(user)
        assert len(plants) == 1
        plant = plants[0]
        assert plant.stage == 1
        assert plant.stage_name == 'Seed'
        assert plant.growth_points == 0
        assert plant.next_milestone_completions == 3
        assert plant.completions_to_next_stage == 3

        # Add 3 logs -> Stage 2: Sprout
        for i in range(3):
            log = HabitLog(user_id=user.id, habit_id=habit.id, completed_at=date.today() - timedelta(days=i+1))
            db.session.add(log)
        db.session.commit()

        plant.sync_growth()
        assert plant.stage == 2
        assert plant.stage_name == 'Sprout'
        assert plant.growth_points == 3
        assert plant.next_milestone_completions == 7
        assert plant.completions_to_next_stage == 4

        # Add 4 more logs (total 7) -> Stage 3: Growing Plant
        for i in range(3, 7):
            log = HabitLog(user_id=user.id, habit_id=habit.id, completed_at=date.today() - timedelta(days=i+1))
            db.session.add(log)
        db.session.commit()

        plant.sync_growth()
        assert plant.stage == 3
        assert plant.stage_name == 'Growing Plant'
        assert plant.growth_points == 7
        assert plant.next_milestone_completions == 14

        # Add 7 more logs (total 14) -> Stage 4: Flowering Plant
        for i in range(7, 14):
            log = HabitLog(user_id=user.id, habit_id=habit.id, completed_at=date.today() - timedelta(days=i+1))
            db.session.add(log)
        db.session.commit()

        plant.sync_growth()
        assert plant.stage == 4
        assert plant.stage_name == 'Flowering Plant'
        assert plant.growth_points == 14
        assert plant.next_milestone_completions == 21

        # Add 7 more logs (total 21) -> Stage 5: Mature Plant
        for i in range(14, 21):
            log = HabitLog(user_id=user.id, habit_id=habit.id, completed_at=date.today() - timedelta(days=i+1))
            db.session.add(log)
        db.session.commit()

        plant.sync_growth()
        assert plant.stage == 5
        assert plant.stage_name == 'Mature Plant'
        assert plant.growth_points == 21
        assert plant.progress_to_next_stage == 100
        assert plant.next_milestone_completions is None


def test_complete_habit_advances_plant(app, auth_user):
    """Test that completing a habit via complete_habit directly advances plant growth."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(user_id=user.id, title='Drink 2L Water', frequency='daily', xp_reward=15)
        db.session.add(habit)
        db.session.commit()

        success, msg = complete_habit(user, habit)
        assert success is True
        assert 'Plant' in msg

        plant = GardenPlant.query.filter_by(user_id=user.id, habit_id=habit.id).first()
        assert plant is not None
        assert plant.growth_points == 1
        assert plant.water_count >= 1
        assert plant.health_status == 'thriving'


def test_prevent_duplicate_growth(app, auth_user):
    """Ensure refreshing, syncing, or repeated attempts do not award duplicate growth."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(user_id=user.id, title='Read Books', frequency='daily')
        db.session.add(habit)
        db.session.commit()

        # Complete once
        success, _ = complete_habit(user, habit)
        assert success is True

        # Second attempt today should fail
        dup_success, dup_msg = complete_habit(user, habit)
        assert dup_success is False
        assert 'already completed today' in dup_msg.lower()

        # Sync multiple times
        for _ in range(5):
            sync_user_garden(user)

        plant = GardenPlant.query.filter_by(user_id=user.id, habit_id=habit.id).first()
        assert plant.growth_points == 1  # Still exactly 1


def test_user_data_isolation(app, auth_user):
    """Verify that User A cannot see or manipulate User B's garden plants."""
    with app.app_context():
        user_a = User.query.get(auth_user)
        user_b = User(username='other_gardener', email='other@example.com')
        user_b.set_password('pass123')
        db.session.add(user_b)
        db.session.commit()

        habit_b = Habit(user_id=user_b.id, title='Private Habit B')
        db.session.add(habit_b)
        db.session.commit()

        sync_user_garden(user_b)
        plant_b = GardenPlant.query.filter_by(habit_id=habit_b.id).first()

        # User A's garden sync does not include User B's plants
        plants_a = sync_user_garden(user_a)
        assert plant_b.id not in [p.id for p in plants_a]

        # User A trying to water User B's habit fails
        success, err = complete_habit(user_a, habit_b)
        assert success is False
        assert 'do not own' in err.lower()


def test_garden_stats_analytics(app, auth_user):
    """Verify garden statistics calculation (totals, tiers, next milestone)."""
    with app.app_context():
        user = User.query.get(auth_user)
        h1 = Habit(user_id=user.id, title='Habit One')
        h2 = Habit(user_id=user.id, title='Habit Two')
        db.session.add_all([h1, h2])
        db.session.commit()

        stats = get_garden_stats(user)
        assert stats['total_plants'] == 2
        assert stats['total_completions'] == 0
        assert stats['mature_plants'] == 0
        assert 'tier_name' in stats
        assert stats['next_milestone_plant'] is not None
