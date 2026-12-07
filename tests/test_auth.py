import pytest
from app.models import User
from app import db

def test_registration(client, app):
    response = client.post('/auth/register', data={
        'username': 'testuser',
        'email': 'test@example.com',
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Account created' in response.data or b'login' in response.data.lower()
    
    with app.app_context():
        user = User.query.filter_by(username='testuser').first()
        assert user is not None
        assert user.email == 'test@example.com'

def test_login_logout(client, app):
    with app.app_context():
        user = User(username='testuser2', email='test2@example.com')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        
    response = client.post('/auth/login', data={
        'username': 'testuser2',
        'password': 'password123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    assert b'Welcome back' in response.data or b'Dashboard' in response.data
    
    response = client.get('/auth/logout', follow_redirects=True)
    assert b'logged out' in response.data.lower()
