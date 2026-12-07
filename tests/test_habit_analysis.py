import pytest
from datetime import date, timedelta
from app import db
from app.models import User, Habit, HabitLog
from app.services.habit_service import get_habit_analysis
from app.utils.helpers import today_user


@pytest.fixture
def test_user(app):
    with app.app_context():
        user = User(username='analyst', email='analyst@example.com')
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()
        return user.id


@pytest.fixture
def other_user(app):
    with app.app_context():
        user = User(username='otheruser', email='other@example.com')
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()
        return user.id


def test_habit_analysis_metrics_and_zero_division(app, test_user):
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        # 1. Habit with start date in future: zero eligible days
        future_habit = Habit(
            user_id=user.id,
            title='Future Training',
            frequency='daily',
            start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=10)
        )
        db.session.add(future_habit)
        db.session.commit()

        analysis = get_habit_analysis(user, future_habit, period='all')
        assert analysis['total_scheduled'] == 9
        assert analysis['completed_days'] == 0
        assert analysis['missed_days'] == 0
        assert analysis['upcoming_days'] == 9
        assert analysis['eligible_days'] == 0
        # No division by zero, completion rate is 0.0%
        assert analysis['completion_rate'] == 0.0
        assert analysis['remaining_days'] == 9


def test_habit_analysis_metrics_calculation(app, test_user):
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        # Habit started 5 days ago, ending 2 days from now (8 total scheduled days: day -5, -4, -3, -2, -1, 0, +1, +2)
        habit = Habit(
            user_id=user.id,
            title='Hydration Tracker',
            frequency='daily',
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

        # Mark day -5, -4, -3 as completed (3 completed), day -2, -1 missed (2 missed), day 0 pending (1 pending), day +1, +2 upcoming (2 upcoming)
        for offset in [-5, -4, -3]:
            log = HabitLog(
                user_id=user.id,
                habit_id=habit.id,
                completed_at=today + timedelta(days=offset),
                xp_earned=10
            )
            db.session.add(log)
        db.session.commit()

        analysis = get_habit_analysis(user, habit, period='all')

        assert analysis['total_scheduled'] == 8
        assert analysis['completed_days'] == 3
        assert analysis['missed_days'] == 2
        assert analysis['upcoming_days'] == 2
        assert analysis['pending_days'] == 1
        assert analysis['eligible_days'] == 6  # -5, -4, -3, -2, -1, 0 (excludes +1, +2)
        assert analysis['completion_rate'] == round((3 / 6) * 100, 1)  # 50.0%
        # Remaining days before due date: today is pending, +1, +2 upcoming => 3 days remaining
        assert analysis['remaining_days'] == 3

        # Day -3 was completed, but -2 and -1 were missed, so current streak is 0
        assert analysis['current_streak'] == 0
        # Best streak was 3 consecutive completed days (-5, -4, -3)
        assert analysis['best_streak'] == 3


def test_ongoing_habit_remaining_days(app, test_user):
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        ongoing_habit = Habit(
            user_id=user.id,
            title='Daily Meditation',
            frequency='daily',
            start_date=today - timedelta(days=10),
            end_date=None
        )
        db.session.add(ongoing_habit)
        db.session.commit()

        analysis = get_habit_analysis(user, ongoing_habit, period='30')
        assert analysis['remaining_days'] is None
        assert analysis['remaining_label'] == 'Ongoing'


def test_date_range_filters_and_validation(app, test_user):
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        habit = Habit(
            user_id=user.id,
            title='Morning Run',
            frequency='daily',
            start_date=today - timedelta(days=40),
            end_date=today + timedelta(days=10)
        )
        db.session.add(habit)
        db.session.commit()

        # Test Last 7 Days
        a7 = get_habit_analysis(user, habit, period='7')
        assert a7['period'] == '7'
        assert a7['total_scheduled'] == 7

        # Test Last 30 Days
        a30 = get_habit_analysis(user, habit, period='30')
        assert a30['period'] == '30'
        assert a30['total_scheduled'] == 30

        # Test Custom range with inverted dates (start > end) - should auto-validate
        d_from = (today - timedelta(days=1)).isoformat()
        d_to = (today - timedelta(days=5)).isoformat()
        acustom = get_habit_analysis(user, habit, start_date=d_from, end_date=d_to)
        assert acustom['period'] == 'custom'
        assert acustom['start_date'] == d_to
        assert acustom['end_date'] == d_from
        assert acustom['total_scheduled'] == 5


def test_habit_analysis_charts_and_insights_format(app, test_user):
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        habit = Habit(
            user_id=user.id,
            title='Deep Work',
            frequency='daily',
            start_date=today - timedelta(days=6),
            end_date=today
        )
        db.session.add(habit)
        db.session.commit()

        # Complete today and yesterday
        db.session.add(HabitLog(user_id=user.id, habit_id=habit.id, completed_at=today, xp_earned=15))
        db.session.add(HabitLog(user_id=user.id, habit_id=habit.id, completed_at=today - timedelta(days=1), xp_earned=15))
        db.session.commit()

        analysis = get_habit_analysis(user, habit, period='7')

        # Check doughnut chart data
        assert 'doughnut' in analysis['charts']
        assert 'labels' in analysis['charts']['doughnut']
        assert 'data' in analysis['charts']['doughnut']
        assert 'colors' in analysis['charts']['doughnut']

        # Check weekly chart data
        assert 'weekly' in analysis['charts']
        assert 'scheduled' in analysis['charts']['weekly']
        assert 'completed' in analysis['charts']['weekly']

        # Check daily chart data
        assert 'daily' in analysis['charts']
        assert len(analysis['charts']['daily']['labels']) == 7

        # Check insights
        assert len(analysis['insights']) > 0
        first_insight = analysis['insights'][0]
        assert 'title' in first_insight
        assert 'text' in first_insight
        assert 'icon' in first_insight


def test_routes_analysis_and_export_removal(client, app, test_user, other_user):
    # Log in test_user
    client.post('/auth/login', data={'username': 'analyst', 'password': 'pass123'})

    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)
        habit = Habit(
            user_id=user.id,
            title='Daily Reading',
            frequency='daily',
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=10)
        )
        db.session.add(habit)
        db.session.commit()
        habit_id = habit.id

        # Also create a habit for other_user to verify data isolation
        other_habit = Habit(
            user_id=other_user,
            title='Secret Habit',
            frequency='daily'
        )
        db.session.add(other_habit)
        db.session.commit()
        other_habit_id = other_habit.id

    # 1. Habit detail HTML page contains analysis section and DOES NOT contain CSV download button
    res = client.get(f'/user/habits/{habit_id}')
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'Completion Rate' in html
    assert 'Weekly Performance' in html
    assert 'Day-by-Day Analysis' in html
    assert 'Download CSV' not in html
    assert f'/habits/{habit_id}/export' not in html

    # 2. JSON Analysis endpoint returns 200 with complete metrics
    res_json = client.get(f'/user/habits/{habit_id}/analysis?period=7')
    assert res_json.status_code == 200
    data = res_json.get_json()
    assert data['habit_id'] == habit_id
    assert data['period'] == '7'
    assert 'completion_rate' in data
    assert 'current_streak' in data
    assert 'best_streak' in data
    assert 'charts' in data
    assert 'day_by_day' in data

    # 3. Habit CSV export route was removed and returns 404
    res_export = client.get(f'/user/habits/{habit_id}/export')
    assert res_export.status_code == 404

    # 4. Global reports export route (/user/reports/export) still exists
    res_global_export = client.get('/user/reports/export')
    assert res_global_export.status_code == 200

    # 5. User isolation: user cannot view or get analysis of other user's habit
    res_forbidden = client.get(f'/user/habits/{other_habit_id}')
    assert res_forbidden.status_code == 404

    res_json_forbidden = client.get(f'/user/habits/{other_habit_id}/analysis')
    assert res_json_forbidden.status_code == 404
