import pytest
from app.models import User, Habit, HabitLog, Badge, UserBadge
from app import db
from datetime import date, timedelta


@pytest.fixture
def auth_client(client, app):
    with app.app_context():
        user = User(username='gameuser', email='game@example.com')
        user.set_password('password123')
        db.session.add(user)

        # Seed Streak Starter badge
        badge = Badge(
            name='Streak Starter',
            description='Maintain a 3-day streak.',
            condition_type='streak',
            condition_value=3
        )
        db.session.add(badge)
        db.session.commit()
        
    client.post('/auth/login', data={'username': 'gameuser', 'password': 'password123'})
    return client


def test_xp_and_level_calculation(auth_client, app):
    with app.app_context():
        user = User.query.filter_by(username='gameuser').first()
        habit = Habit(user_id=user.id, title='Workout', xp_reward=10)
        db.session.add(habit)
        db.session.commit()
        habit_id = habit.id
        
    # Mark as complete
    res = auth_client.post(f'/user/habits/{habit_id}/complete', follow_redirects=True)
    assert res.status_code == 200
    
    with app.app_context():
        user = User.query.filter_by(username='gameuser').first()
        assert user.xp == 10
        assert user.current_streak == 1
        
        log = HabitLog.query.filter_by(habit_id=habit_id, completed_at=date.today()).first()
        assert log is not None


def test_badge_unlock(auth_client, app):
    with app.app_context():
        user = User.query.filter_by(username='gameuser').first()
        habit = Habit(user_id=user.id, title='Meditation', xp_reward=10)
        db.session.add(habit)
        db.session.commit()
        habit_id = habit.id

        # Simulate 2 prior consecutive days
        yesterday = date.today() - timedelta(days=1)
        day_before = date.today() - timedelta(days=2)
        log1 = HabitLog(user_id=user.id, habit_id=habit_id, completed_at=day_before)
        log2 = HabitLog(user_id=user.id, habit_id=habit_id, completed_at=yesterday)
        db.session.add_all([log1, log2])
        db.session.commit()
        
    # Completing today makes it 3 consecutive days!
    res = auth_client.post(f'/user/habits/{habit_id}/complete', follow_redirects=True)
    assert res.status_code == 200
    
    with app.app_context():
        user = User.query.filter_by(username='gameuser').first()
        assert user.current_streak == 3
        
        # Check if Streak Starter badge was awarded
        badge = Badge.query.filter_by(name='Streak Starter').first()
        assert badge is not None
        
        user_badge = UserBadge.query.filter_by(user_id=user.id, badge_id=badge.id).first()
        assert user_badge is not None
