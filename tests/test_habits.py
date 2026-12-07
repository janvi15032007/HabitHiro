import pytest
from app.models import User, Habit
from app import db


@pytest.fixture
def auth_client(client, app):
    with app.app_context():
        user = User(username='habituser', email='habit@example.com')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        
    client.post('/auth/login', data={'username': 'habituser', 'password': 'password123'})
    return client


def test_add_habit(auth_client, app):
    response = auth_client.post('/user/habits/add', data={
        'title': 'Read 10 pages',
        'description': 'Daily reading habit',
        'frequency': 'daily',
        'category_id': 0,
        'xp_reward': 10
    }, follow_redirects=True)
    
    assert response.status_code == 200
    
    with app.app_context():
        habit = Habit.query.filter_by(title='Read 10 pages').first()
        assert habit is not None
        assert habit.frequency == 'daily'


def test_edit_habit(auth_client, app):
    with app.app_context():
        user = User.query.filter_by(username='habituser').first()
        habit = Habit(user_id=user.id, title='Old Habit')
        db.session.add(habit)
        db.session.commit()
        habit_id = habit.id
        
    response = auth_client.post(f'/user/habits/{habit_id}/edit', data={
        'title': 'New Habit Title',
        'description': 'Updated',
        'frequency': 'weekly',
        'category_id': 0,
        'xp_reward': 10
    }, follow_redirects=True)
    
    assert response.status_code == 200
    with app.app_context():
        habit = Habit.query.get(habit_id)
        assert habit.title == 'New Habit Title'


def test_delete_habit(auth_client, app):
    with app.app_context():
        user = User.query.filter_by(username='habituser').first()
        habit = Habit(user_id=user.id, title='Delete Me')
        db.session.add(habit)
        db.session.commit()
        habit_id = habit.id
        
    response = auth_client.post(f'/user/habits/{habit_id}/delete', follow_redirects=True)
    assert response.status_code == 200
    
    with app.app_context():
        habit = Habit.query.get(habit_id)
        assert habit.is_active is False
