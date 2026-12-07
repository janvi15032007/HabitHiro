import pytest
from datetime import date, timedelta, datetime
from app import db
from app.models import User, Habit, HabitLog, GardenPlant, HabitRecovery


@pytest.fixture
def auth_client(client, app):
    with app.app_context():
        user = User(username='client_tester', email='client@example.com', xp=50)
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        user_id = user.id

    client.post('/auth/login', data={'username': 'client_tester', 'password': 'password123'}, follow_redirects=True)
    return client, user_id


def test_dashboard_shows_garden_and_recovery(auth_client, app):
    """Verify dashboard renders and contains Habit Garden and Recovery Mode elements."""
    client, user_id = auth_client

    with app.app_context():
        user = User.query.get(user_id)
        # Add a habit missed yesterday
        habit = Habit(
            user_id=user.id,
            title='Morning Stretch',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=2)
        )
        db.session.add(habit)
        db.session.commit()

    res = client.get('/user/dashboard')
    assert res.status_code == 200
    html = res.data.decode('utf-8')
    assert 'Habit Garden' in html
    assert 'Habit Recovery Mode' in html


def test_garden_page_and_water_action(auth_client, app):
    """Verify /user/garden page renders plants and watering action functions."""
    client, user_id = auth_client

    with app.app_context():
        user = User.query.get(user_id)
        habit = Habit(user_id=user.id, title='Read Tech Blog', frequency='daily', xp_reward=20)
        db.session.add(habit)
        db.session.commit()

    # GET /user/garden
    res = client.get('/user/garden')
    assert res.status_code == 200
    html = res.data.decode('utf-8')
    assert 'Habit Garden' in html
    assert 'Read Tech Blog' in html
    assert 'Seed' in html

    # POST /user/garden/<id>/water
    with app.app_context():
        plant = GardenPlant.query.filter_by(user_id=user_id).first()
        plant_id = plant.id

    res_water = client.post(f'/user/garden/{plant_id}/water', follow_redirects=True)
    assert res_water.status_code == 200

    with app.app_context():
        plant_updated = GardenPlant.query.get(plant_id)
        assert plant_updated.growth_points == 1
        assert plant_updated.water_count >= 1

        # Check HabitLog recorded
        log = HabitLog.query.filter_by(user_id=user_id, habit_id=plant_updated.habit_id).first()
        assert log is not None


def test_recovery_lifecycle_routes(auth_client, app):
    """Verify /user/recovery, accept, complete, dismiss HTTP routes."""
    client, user_id = auth_client

    with app.app_context():
        user = User.query.get(user_id)
        habit = Habit(
            user_id=user.id,
            title='Write Journal Entry',
            frequency='daily',
            created_at=datetime.utcnow() - timedelta(days=3)
        )
        db.session.add(habit)
        db.session.commit()

    # 1. GET /user/recovery (auto-scans for missed habits)
    res = client.get('/user/recovery')
    assert res.status_code == 200
    html = res.data.decode('utf-8')
    assert 'Habit Recovery Mode' in html
    assert 'Write Journal Entry' in html

    with app.app_context():
        rec = HabitRecovery.query.filter_by(user_id=user_id).first()
        assert rec is not None
        rec_id = rec.id

    # 2. POST accept
    res_acc = client.post(f'/user/recovery/{rec_id}/accept', follow_redirects=True)
    assert res_acc.status_code == 200
    with app.app_context():
        rec = HabitRecovery.query.get(rec_id)
        assert rec.status == 'in_progress'

    # 3. POST complete
    res_comp = client.post(f'/user/recovery/{rec_id}/complete', follow_redirects=True)
    assert res_comp.status_code == 200
    with app.app_context():
        rec = HabitRecovery.query.get(rec_id)
        assert rec.status == 'completed'
        user = User.query.get(user_id)
        assert user.xp > 50  # Awarded recovery XP
