"""
Seed script — populates the database with initial data.
Run once: python seed.py
"""
from app import create_app, db
from app.models import User, Level, Badge
from app.models.habit import HabitCategory
from app.models.system import SiteSetting

app = create_app('development')


def seed():
    with app.app_context():
        db.create_all()

        # ── Levels ──────────────────────────────────────────────────────────
        if Level.query.count() == 0:
            levels = [
                Level(name='Novice',      min_xp=0,    max_xp=99,   badge_icon='fa-seedling',   color='#94a3b8'),
                Level(name='Beginner',    min_xp=100,  max_xp=299,  badge_icon='fa-leaf',       color='#22c55e'),
                Level(name='Apprentice',  min_xp=300,  max_xp=599,  badge_icon='fa-bolt',       color='#3b82f6'),
                Level(name='Journeyman',  min_xp=600,  max_xp=999,  badge_icon='fa-star',       color='#a855f7'),
                Level(name='Expert',      min_xp=1000, max_xp=1999, badge_icon='fa-crown',      color='#f59e0b'),
                Level(name='Master',      min_xp=2000, max_xp=3999, badge_icon='fa-trophy',     color='#ef4444'),
                Level(name='Grandmaster', min_xp=4000, max_xp=9999, badge_icon='fa-dragon',     color='#6366f1'),
                Level(name='Legend',      min_xp=10000,max_xp=99999,badge_icon='fa-fire-flame-curved', color='#f43f5e'),
            ]
            db.session.add_all(levels)
            db.session.commit()
            print(f'  ✓ {len(levels)} levels created')

        # ── Habit Categories ─────────────────────────────────────────────────
        if HabitCategory.query.count() == 0:
            categories = [
                HabitCategory(name='Health & Fitness', icon='fa-heart-pulse',  color='#ef4444'),
                HabitCategory(name='Learning',          icon='fa-book-open',    color='#3b82f6'),
                HabitCategory(name='Productivity',      icon='fa-rocket',       color='#6366f1'),
                HabitCategory(name='Mindfulness',       icon='fa-brain',        color='#a855f7'),
                HabitCategory(name='Nutrition',         icon='fa-apple-whole',  color='#22c55e'),
                HabitCategory(name='Sleep',             icon='fa-moon',         color='#0ea5e9'),
                HabitCategory(name='Social',            icon='fa-people-group', color='#f59e0b'),
                HabitCategory(name='Finance',           icon='fa-piggy-bank',   color='#10b981'),
                HabitCategory(name='Creative',          icon='fa-palette',      color='#ec4899'),
                HabitCategory(name='Other',             icon='fa-star',         color='#94a3b8'),
            ]
            db.session.add_all(categories)
            db.session.commit()
            print(f'  ✓ {len(categories)} categories created')

        # ── Badges ───────────────────────────────────────────────────────────
        if Badge.query.count() == 0:
            badges = [
                Badge(name='First Step',      description='Complete your first habit.',        icon='fa-shoe-prints', color='#22c55e', condition_type='completions', condition_value=1),
                Badge(name='On a Roll',        description='Complete 10 habits.',               icon='fa-fire',        color='#f59e0b', condition_type='completions', condition_value=10),
                Badge(name='Century Club',     description='Complete 100 habits.',              icon='fa-hundred-points', color='#6366f1', condition_type='completions', condition_value=100),
                Badge(name='Streak Starter',   description='Maintain a 3-day streak.',         icon='fa-bolt',        color='#3b82f6', condition_type='streak',       condition_value=3),
                Badge(name='Week Warrior',     description='Maintain a 7-day streak.',         icon='fa-calendar-week', color='#a855f7', condition_type='streak',    condition_value=7),
                Badge(name='Fortnight Force',  description='Maintain a 14-day streak.',        icon='fa-calendar',    color='#f43f5e', condition_type='streak',       condition_value=14),
                Badge(name='Monthly Master',   description='Maintain a 30-day streak.',        icon='fa-trophy',      color='#ef4444', condition_type='streak',       condition_value=30),
                Badge(name='XP Collector',     description='Earn 500 XP.',                     icon='fa-star',        color='#f59e0b', condition_type='xp',           condition_value=500),
                Badge(name='XP Hunter',        description='Earn 2000 XP.',                    icon='fa-crown',       color='#6366f1', condition_type='xp',           condition_value=2000),
                Badge(name='Level Up!',        description='Reach Level 2.',                   icon='fa-arrow-up',    color='#22c55e', condition_type='level',        condition_value=2),
                Badge(name='Expert Achiever',  description='Reach Expert level.',              icon='fa-award',       color='#a855f7', condition_type='level',        condition_value=5),
            ]
            db.session.add_all(badges)
            db.session.commit()
            print(f'  ✓ {len(badges)} badges created')

        # ── Admin User ───────────────────────────────────────────────────────
        if not User.query.filter_by(role='admin').first():
            starter = Level.query.order_by(Level.min_xp.asc()).first()
            admin = User(
                username='admin',
                email='admin@habithero.com',
                role='admin',
                level_id=starter.id if starter else None
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('  ✓ Admin user created  →  admin / admin123')

        # ── Demo User ────────────────────────────────────────────────────────
        if not User.query.filter_by(username='demo').first():
            starter = Level.query.order_by(Level.min_xp.asc()).first()
            demo = User(
                username='demo',
                email='demo@habithero.com',
                role='user',
                xp=350,
                current_streak=5,
                longest_streak=12,
                level_id=starter.id if starter else None
            )
            demo.set_password('demo123')
            db.session.add(demo)
            db.session.commit()
            print('  ✓ Demo user created   →  demo / demo123')

        # ── Site Settings ────────────────────────────────────────────────────
        if SiteSetting.query.count() == 0:
            setting = SiteSetting(
                site_name='HabitHero',
                contact_email='support@habithero.com',
                contact_phone='+1 (555) 123-4567',
                contact_address='123 Innovation Drive, Tech City',
                footer_text='© 2026 HabitHero. All rights reserved.'
            )
            db.session.add(setting)
            db.session.commit()
            print('  ✓ Site settings seeded')

        print('\n  All seed data ready.')


if __name__ == '__main__':
    print('\nSeeding database...')
    seed()
