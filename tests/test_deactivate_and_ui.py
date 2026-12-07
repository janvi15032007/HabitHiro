import pytest
from app import db
from app.models import User, Level, Badge, HabitCategory, Habit
from app.services.gamification_service import award_xp, check_and_award_badges


def test_toggle_and_deactivate_category(client, app):
    with app.app_context():
        admin = User(username='admin', email='admin@test.com', role='admin')
        admin.set_password('password123')
        cat = HabitCategory(name='Fitness', icon='fa-dumbbell', color='#10b981', is_active=True)
        db.session.add_all([admin, cat])
        db.session.commit()
        admin_id = admin.id
        cat_id = cat.id

    with client.session_transaction() as sess:
        sess['_user_id'] = str(admin_id)

    # Toggle category to deactivate
    resp = client.post(f'/admin/categories/{cat_id}/toggle', follow_redirects=True)
    assert resp.status_code == 200

    with app.app_context():
        updated_cat = db.session.get(HabitCategory, cat_id)
        assert updated_cat.is_active is False

    # Toggle category back to activate
    resp2 = client.post(f'/admin/categories/{cat_id}/toggle', follow_redirects=True)
    assert resp2.status_code == 200

    with app.app_context():
        updated_cat = db.session.get(HabitCategory, cat_id)
        assert updated_cat.is_active is True


def test_toggle_and_deactivate_badge(client, app):
    with app.app_context():
        admin = User(username='admin_badge', email='admin_b@test.com', role='admin')
        admin.set_password('password123')
        user = User(username='user_badge', email='user_b@test.com', current_streak=10)
        user.set_password('password123')
        badge = Badge(name='10-Day Streak', condition_type='streak', condition_value=10, is_active=True)
        db.session.add_all([admin, user, badge])
        db.session.commit()
        admin_id = admin.id
        badge_id = badge.id
        user_id = user.id

    with client.session_transaction() as sess:
        sess['_user_id'] = str(admin_id)

    # Deactivate badge
    resp = client.post(f'/admin/badges/{badge_id}/toggle', follow_redirects=True)
    assert resp.status_code == 200

    with app.app_context():
        b = db.session.get(Badge, badge_id)
        assert b.is_active is False
        u = db.session.get(User, user_id)
        # Inactive badge should NOT be awarded
        check_and_award_badges(u)
        assert u.badges.count() == 0

    # Reactivate badge
    resp2 = client.post(f'/admin/badges/{badge_id}/toggle', follow_redirects=True)
    assert resp2.status_code == 200

    with app.app_context():
        b = db.session.get(Badge, badge_id)
        assert b.is_active is True
        u = db.session.get(User, user_id)
        # Now active badge should be awarded
        check_and_award_badges(u)
        assert u.badges.count() == 1


def test_toggle_and_deactivate_level(client, app):
    with app.app_context():
        admin = User(username='admin_lvl', email='admin_l@test.com', role='admin')
        admin.set_password('password123')
        lvl2 = Level(name='Intermediate', min_xp=100, max_xp=199, is_active=True)
        user = User(username='user_lvl', email='user_l@test.com', xp=50)
        user.set_password('password123')
        db.session.add_all([admin, lvl2, user])
        db.session.commit()
        admin_id = admin.id
        lvl2_id = lvl2.id
        user_id = user.id

    with client.session_transaction() as sess:
        sess['_user_id'] = str(admin_id)

    # Deactivate Level 2
    resp = client.post(f'/admin/levels/{lvl2_id}/toggle', follow_redirects=True)
    assert resp.status_code == 200

    with app.app_context():
        l2 = db.session.get(Level, lvl2_id)
        assert l2.is_active is False
        u = db.session.get(User, user_id)
        # Award XP past 100 — since level is inactive, user should NOT level up to it
        leveled = award_xp(u, 60, 'Completed tasks')
        assert leveled is False
        assert u.level_id != lvl2_id
