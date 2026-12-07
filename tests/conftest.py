import pytest
from app import create_app, db
from app.models import Level

class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = 'test_secret'
    WTF_CSRF_ENABLED = False

@pytest.fixture
def app():
    app = create_app(config_class=TestConfig)
    
    with app.app_context():
        db.create_all()
        # Seed minimum test data
        level = Level(name='Novice', min_xp=0, max_xp=99, badge_icon='fa-star', color='#6366f1')
        db.session.add(level)
        db.session.commit()
        
        yield app
        
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app.test_client()
