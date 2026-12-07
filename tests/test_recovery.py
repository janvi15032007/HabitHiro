import pytest
from datetime import date, timedelta, datetime
from app import db
from app.models import User, Habit, HabitLog, HabitRecovery, XPLog
from app.services.recovery_service import (
    detect_and_create_missed_habits, generate_micro_step,
    accept_recovery, complete_recovery, dismiss_recovery, get_recovery_stats
)


@pytest.fixture
def auth_user(app):
    with app.app_context():
        user = User(username='recover_user', email='recover@example.com', xp=100)
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()
        return user.id


def test_micro_step_generator():
    """Verify micro-step generator scales down different habit types into manageable actions."""
    # Test reading habit
    h_read = Habit(title='Read 30 pages of a book')
    res_read = generate_micro_step(h_read)
    assert 'read' in res_read['action'].lower() or '2 pages' in res_read['action'].lower()

    # Test workout habit
    h_work = Habit(title='45 minutes gym workout')
    res_work = generate_micro_step(h_work)
    assert 'minute' in res_work['action'].lower() or 'stretch' in res_work['action'].lower()

    # Test hydration habit
    h_water = Habit(title='Drink 2L of water daily')
    res_water = generate_micro_step(h_water)
    assert 'glass' in res_water['action'].lower() or 'water' in res_water['action'].lower()

    # Test general fallback
    h_gen = Habit(title='Practice Guitar Chords')
    res_gen = generate_micro_step(h_gen)
    assert '2-minute' in res_gen['action'].lower() or 'starter' in res_gen['action'].lower()


def test_missed_habit_detection(app, auth_user):
    """Verify that daily habits missed yesterday are detected and suggestions created."""
    with app.app_context():
        user = User.query.get(auth_user)
        yesterday = date.today() - timedelta(days=1)

        # Habit created 3 days ago, but NOT completed yesterday
        habit = Habit(
            user_id=user.id,
            title='Morning Yoga',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=3)
        )
        db.session.add(habit)
        db.session.commit()

        # Run detection
        count = detect_and_create_missed_habits(user)
        assert count >= 1

        rec = HabitRecovery.query.filter_by(user_id=user.id, habit_id=habit.id).first()
        assert rec is not None
        assert rec.status == 'suggested'
        assert rec.missed_date == yesterday
        assert 'Yoga' in rec.suggested_action or 'minute' in rec.suggested_action


def test_no_duplicate_recovery_suggestions(app, auth_user):
    """Ensure running detection multiple times never creates duplicate suggestions for the same occurrence."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(
            user_id=user.id,
            title='Night Journaling',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=4)
        )
        db.session.add(habit)
        db.session.commit()

        # First scan
        count1 = detect_and_create_missed_habits(user)
        assert count1 == 1

        # Second scan immediately after
        count2 = detect_and_create_missed_habits(user)
        assert count2 == 0  # No duplicates!

        all_recs = HabitRecovery.query.filter_by(user_id=user.id, habit_id=habit.id).all()
        assert len(all_recs) == 1


def test_accept_recovery_does_not_complete_original_habit(app, auth_user):
    """Requirement 6: Do not automatically mark the original habit as completed when user only accepts a suggestion."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(
            user_id=user.id,
            title='10k Steps Walk',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

        detect_and_create_missed_habits(user)
        rec = HabitRecovery.query.filter_by(user_id=user.id, habit_id=habit.id).first()

        # Accept suggestion
        success, msg = accept_recovery(rec.id, user)
        assert success is True
        assert rec.status == 'in_progress'
        assert rec.accepted_at is not None

        # Verify original habit is NOT marked completed today
        assert habit.is_completed_today() is False
        assert HabitLog.query.filter_by(user_id=user.id, habit_id=habit.id, completed_at=date.today()).first() is None


def test_complete_recovery_awards_xp_and_updates_status(app, auth_user):
    """Verify completing a recovery action awards XP, logs XP, and changes status to 'completed'."""
    with app.app_context():
        user = User.query.get(auth_user)
        initial_xp = user.xp
        habit = Habit(
            user_id=user.id,
            title='Spanish Flashcards',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

        detect_and_create_missed_habits(user)
        rec = HabitRecovery.query.filter_by(user_id=user.id, habit_id=habit.id).first()

        accept_recovery(rec.id, user)
        success, msg = complete_recovery(rec.id, user)
        assert success is True
        assert rec.status == 'completed'
        assert rec.completed_at is not None

        # XP check
        assert user.xp == initial_xp + rec.xp_reward

        # Check XPLog
        xp_entry = XPLog.query.filter_by(user_id=user.id).order_by(XPLog.created_at.desc()).first()
        assert xp_entry is not None
        assert 'Recovery' in xp_entry.reason


def test_dismiss_recovery(app, auth_user):
    """Verify dismissing a suggestion updates status to 'dismissed' with no penalty."""
    with app.app_context():
        user = User.query.get(auth_user)
        habit = Habit(
            user_id=user.id,
            title='Guitar Practice',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

        detect_and_create_missed_habits(user)
        rec = HabitRecovery.query.filter_by(user_id=user.id, habit_id=habit.id).first()

        success, msg = dismiss_recovery(rec.id, user)
        assert success is True
        assert rec.status == 'dismissed'
        assert rec.dismissed_at is not None


def test_user_recovery_data_isolation(app, auth_user):
    """Ensure user A cannot accept or complete user B's recovery records."""
    with app.app_context():
        user_a = User.query.get(auth_user)
        user_b = User(username='other_rec', email='other_rec@example.com')
        user_b.set_password('pass123')
        db.session.add(user_b)
        db.session.commit()

        habit_b = Habit(user_id=user_b.id, title='Private B Habit', created_at=datetime.utcnow() - timedelta(days=2))
        db.session.add(habit_b)
        db.session.commit()

        detect_and_create_missed_habits(user_b)
        rec_b = HabitRecovery.query.filter_by(user_id=user_b.id).first()

        # User A attempting to accept or complete User B's recovery
        success_acc, _ = accept_recovery(rec_b.id, user_a)
        assert success_acc is False

        success_comp, _ = complete_recovery(rec_b.id, user_a)
        assert success_comp is False


def test_recovery_stats(app, auth_user):
    """Verify analytics and tab counters for the recovery system."""
    with app.app_context():
        user = User.query.get(auth_user)
        stats = get_recovery_stats(user)
        assert 'suggested' in stats
        assert 'in_progress' in stats
        assert 'completed' in stats
        assert 'total_recovered_xp' in stats
        assert 'random_quote' in stats
