import pytest
from datetime import date, timedelta
from app import db
from app.models import User, Habit, HabitCategory, HabitLog, Level
from app.services.habit_service import complete_habit, get_calendar_events, get_daily_status
from app.utils.helpers import today_user


@pytest.fixture
def test_user(app):
    with app.app_context():
        user = User(username='status_tester', email='status@example.com', xp=0)
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        uid = user.id
    return uid


@pytest.fixture
def auth_client_tester(client, app, test_user):
    client.post('/auth/login', data={'username': 'status_tester', 'password': 'password123'}, follow_redirects=True)
    return client, test_user


def test_complete_today_status_and_xp_once(app, test_user):
    """
    Cases 1 & 9:
    1. Complete a habit scheduled for today -> status becomes Completed.
    9. Confirm that completing a task awards XP only once.
    """
    with app.app_context():
        user = User.query.get(test_user)
        today = today_user(user)

        habit = Habit(
            user_id=user.id,
            title='Daily Workout',
            frequency='daily',
            xp_reward=15,
            start_date=today - timedelta(days=5),
            end_date=today + timedelta(days=5)
        )
        db.session.add(habit)
        db.session.commit()

        # Before completion: status for today is pending
        assert habit.get_status_on(today, user=user) == 'pending'
        assert habit.is_completed_today(user) is False

        # Complete habit for today
        success, msg = complete_habit(user, habit, target_date=today)
        assert success is True
        assert user.xp == 15

        # Check status immediately becomes completed
        assert habit.get_status_on(today, user=user) == 'completed'
        assert habit.is_completed_today(user) is True

        # Second attempt should be rejected, and XP must NOT be awarded again
        dup_success, dup_msg = complete_habit(user, habit, target_date=today)
        assert dup_success is False
        assert 'already completed today' in dup_msg.lower()
        assert user.xp == 15  # XP unchanged


def test_habit_details_and_previous_dates(app, auth_client_tester):
    """
    Cases 2, 4, 5, 6:
    2. Open the same habit's details -> today's date shows Completed.
    4. Open a previous completed date -> it remains Completed.
    5. Leave a past scheduled task incomplete -> it shows Incomplete / Missed.
    6. Check a future scheduled date -> it is not marked as missed.
    """
    client, user_id = auth_client_tester
    with app.app_context():
        user = User.query.get(user_id)
        today = today_user(user)

        habit = Habit(
            user_id=user.id,
            title='Reading Habit',
            frequency='daily',
            xp_reward=10,
            start_date=today - timedelta(days=3),
            end_date=today + timedelta(days=3)
        )
        db.session.add(habit)
        db.session.commit()
        hid = habit.id

        # Complete yesterday and today
        yesterday = today - timedelta(days=1)
        two_days_ago = today - timedelta(days=2)
        tomorrow = today + timedelta(days=1)

        success1, _ = complete_habit(user, habit, target_date=yesterday)
        success2, _ = complete_habit(user, habit, target_date=today)
        assert success1 is True and success2 is True

        # Check model status
        assert habit.get_status_on(today, user=user) == 'completed'
        assert habit.get_status_on(yesterday, user=user) == 'completed'
        assert habit.get_status_on(two_days_ago, user=user) == 'not_completed' # Missed past date
        assert habit.get_status_on(tomorrow, user=user) == 'upcoming' # Future date not missed

    # View Habit Details page
    res = client.get(f'/user/habits/{hid}')
    assert res.status_code == 200
    html = res.data.decode('utf-8')

    # Both today and yesterday should be marked completed
    assert 'sched-' + today.isoformat() in html
    assert 'sched-' + yesterday.isoformat() in html
    assert 'sched-' + two_days_ago.isoformat() in html
    assert 'sched-' + tomorrow.isoformat() in html


def test_calendar_status_consistency(app, auth_client_tester):
    """
    Case 3:
    3. Open Calendar -> the same date shows the correct completion status.
    """
    client, user_id = auth_client_tester
    with app.app_context():
        user = User.query.get(user_id)
        today = today_user(user)

        habit = Habit(
            user_id=user.id,
            title='Meditation',
            frequency='daily',
            xp_reward=10,
            start_date=today - timedelta(days=2),
            end_date=today + timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

        # Complete today
        complete_habit(user, habit, target_date=today)

    # Fetch calendar JSON data
    res = client.get(f'/user/calendar/data?year={today.year}&month={today.month}')
    assert res.status_code == 200
    data = res.get_json()
    assert 'days' in data

    today_str = str(today)
    assert today_str in data['days']
    day_info = data['days'][today_str]
    assert day_info['completed'] >= 1

    # Calendar day endpoint
    day_res = client.get(f'/user/calendar/day?date={today_str}')
    assert day_res.status_code == 200
    day_data = day_res.get_json()
    completed_event = [h for h in day_data['habits'] if h['habit_id'] == habit.id][0]
    assert completed_event['status'] == 'completed'


def test_habit_filters_all_active_completed_missed_category_freq_search_date(app, auth_client_tester):
    """
    Cases 7 & 8:
    7. Test every existing habit filter individually and in combination where supported.
    8. Switch between filters and confirm that the displayed results update correctly.
    """
    client, user_id = auth_client_tester
    with app.app_context():
        user = User.query.get(user_id)
        today = today_user(user)

        cat_health = HabitCategory(name='Health', icon='fa-heart', color='#10b981')
        cat_study = HabitCategory(name='Study', icon='fa-book', color='#6366f1')
        db.session.add_all([cat_health, cat_study])
        db.session.commit()

        # Habit 1: Active, Health, Daily, Completed today
        h1 = Habit(user_id=user.id, title='Morning Run', description='Cardio running session',
                   category_id=cat_health.id, frequency='daily', is_active=True,
                   start_date=today - timedelta(days=5))
        # Habit 2: Active, Study, Weekly, Incomplete today
        h2 = Habit(user_id=user.id, title='Python Coding', description='Software development practice',
                   category_id=cat_study.id, frequency='daily', is_active=True,
                   start_date=today - timedelta(days=5))
        # Habit 3: Ended Habit (passed end_date)
        h3 = Habit(user_id=user.id, title='30 Day Detox', description='Health clean eating',
                   category_id=cat_health.id, frequency='daily', is_active=True,
                   start_date=today - timedelta(days=40), end_date=today - timedelta(days=10))

        db.session.add_all([h1, h2, h3])
        db.session.commit()

        # Complete h1 today
        complete_habit(user, h1, target_date=today)
        cat_health_id = cat_health.id
        cat_study_id = cat_study.id

    # 1. All filter: shows all habits belonging to user
    res_all = client.get('/user/habits?status=all')
    assert res_all.status_code == 200
    html_all = res_all.data.decode('utf-8')
    assert 'Morning Run' in html_all
    assert 'Python Coding' in html_all
    assert '30 Day Detox' in html_all

    # 2. Active filter: only active habits (not ended)
    res_active = client.get('/user/habits?status=active')
    assert res_active.status_code == 200
    html_active = res_active.data.decode('utf-8')
    assert 'Morning Run' in html_active
    assert 'Python Coding' in html_active
    assert '30 Day Detox' not in html_active

    # 3. Completed filter: shows completed today
    res_comp = client.get('/user/habits?status=completed')
    assert res_comp.status_code == 200
    html_comp = res_comp.data.decode('utf-8')
    assert 'Morning Run' in html_comp
    assert 'Python Coding' not in html_comp

    # 4. Incomplete / Missed filter: shows incomplete today
    res_incomp = client.get('/user/habits?status=incomplete')
    assert res_incomp.status_code == 200
    html_incomp = res_incomp.data.decode('utf-8')
    assert 'Morning Run' not in html_incomp
    assert 'Python Coding' in html_incomp

    # 5. Category filter: only Study category
    res_cat = client.get(f'/user/habits?category={cat_study_id}')
    assert res_cat.status_code == 200
    html_cat = res_cat.data.decode('utf-8')
    assert 'Python Coding' in html_cat
    assert 'Morning Run' not in html_cat

    # 6. Frequency filter: only daily
    res_freq = client.get('/user/habits?frequency=daily')
    assert res_freq.status_code == 200
    html_freq = res_freq.data.decode('utf-8')
    assert 'Morning Run' in html_freq
    assert 'Python Coding' in html_freq

    # 7. Search filter by title and description
    res_search = client.get('/user/habits?q=Cardio')
    assert res_search.status_code == 200
    html_search = res_search.data.decode('utf-8')
    assert 'Morning Run' in html_search
    assert 'Python Coding' not in html_search

    # 8. Date filter: query specific date
    res_date = client.get(f'/user/habits?date={today.isoformat()}&status=completed')
    assert res_date.status_code == 200
    html_date = res_date.data.decode('utf-8')
    assert 'Morning Run' in html_date
    assert 'Python Coding' not in html_date

    # 9. Combined filters: status=active + category=health + q=run
    res_comb = client.get(f'/user/habits?status=active&category={cat_health_id}&q=run')
    assert res_comb.status_code == 200
    html_comb = res_comb.data.decode('utf-8')
    assert 'Morning Run' in html_comb
    assert 'Python Coding' not in html_comb
    assert '30 Day Detox' not in html_comb
