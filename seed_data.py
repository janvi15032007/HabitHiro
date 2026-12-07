from app import create_app, db
from app.models.user import User
from app.models.habit import Habit, HabitLog, HabitCategory
from app.models.gamification import Level, Badge, UserBadge, XPLog
from datetime import date, timedelta, datetime

app = create_app('development')

with app.app_context():

    # ── 1. Levels ──────────────────────────────────────────────────────────
    levels_data = [
        {'name': 'Novice',   'min_xp': 0,    'max_xp': 99,   'badge_icon': 'fa-seedling', 'color': '#94a3b8'},
        {'name': 'Beginner', 'min_xp': 100,  'max_xp': 249,  'badge_icon': 'fa-leaf',     'color': '#22c55e'},
        {'name': 'Explorer', 'min_xp': 250,  'max_xp': 499,  'badge_icon': 'fa-compass',  'color': '#3b82f6'},
        {'name': 'Achiever', 'min_xp': 500,  'max_xp': 999,  'badge_icon': 'fa-trophy',   'color': '#f59e0b'},
        {'name': 'Champion', 'min_xp': 1000, 'max_xp': 9999, 'badge_icon': 'fa-crown',    'color': '#a855f7'},
    ]
    for ld in levels_data:
        if not Level.query.filter_by(name=ld['name']).first():
            db.session.add(Level(**ld))
    db.session.commit()
    print('Levels inserted.')

    # ── 2. Badges ──────────────────────────────────────────────────────────
    badges_data = [
        {'name': 'First Step',    'description': 'Complete your first habit',        'icon': 'fa-shoe-prints',    'color': '#22c55e', 'condition_type': 'total_completions', 'condition_value': 1},
        {'name': 'Week Warrior',  'description': 'Maintain a 7-day streak',          'icon': 'fa-fire',           'color': '#f97316', 'condition_type': 'streak',            'condition_value': 7},
        {'name': 'Habit Builder', 'description': 'Create 5 habits',                  'icon': 'fa-hammer',         'color': '#3b82f6', 'condition_type': 'total_habits',      'condition_value': 5},
        {'name': 'Century Club',  'description': 'Earn 100 XP',                      'icon': 'fa-star',           'color': '#f59e0b', 'condition_type': 'xp',                'condition_value': 100},
        {'name': 'Consistency',   'description': 'Complete habits 30 days in a row', 'icon': 'fa-calendar-check', 'color': '#a855f7', 'condition_type': 'streak',            'condition_value': 30},
    ]
    for bd in badges_data:
        if not Badge.query.filter_by(name=bd['name']).first():
            db.session.add(Badge(**bd))
    db.session.commit()
    print('Badges inserted.')

    # ── 3. Categories ──────────────────────────────────────────────────────
    categories_data = [
        {'name': 'Health & Fitness', 'icon': 'fa-heartbeat', 'color': '#ef4444'},
        {'name': 'Mindfulness',      'icon': 'fa-brain',     'color': '#8b5cf6'},
        {'name': 'Learning',         'icon': 'fa-book',      'color': '#3b82f6'},
        {'name': 'Productivity',     'icon': 'fa-tasks',     'color': '#f59e0b'},
        {'name': 'Social',           'icon': 'fa-users',     'color': '#22c55e'},
        {'name': 'Finance',          'icon': 'fa-wallet',    'color': '#14b8a6'},
    ]
    for cd in categories_data:
        if not HabitCategory.query.filter_by(name=cd['name']).first():
            db.session.add(HabitCategory(**cd))
    db.session.commit()
    print('Categories inserted.')

    # ── 4. Users ───────────────────────────────────────────────────────────
    achiever_level = Level.query.filter_by(name='Achiever').first()
    explorer_level = Level.query.filter_by(name='Explorer').first()

    users_info = [
        {
            'username': 'alex_habits',
            'email':    'alex@habithero.com',
            'password': 'Alex@1234',
            'role':     'user',
            'xp':       580,
            'level':    achiever_level,
            'streak':   12,
            'longest':  21,
            'bio':      'Fitness enthusiast building better daily routines.',
        },
        {
            'username': 'sara_grows',
            'email':    'sara@habithero.com',
            'password': 'Sara@5678',
            'role':     'user',
            'xp':       310,
            'level':    explorer_level,
            'streak':   7,
            'longest':  14,
            'bio':      'Mindfulness practitioner and avid reader.',
        },
        {
            'username': 'admin',
            'email':    'admin@habithero.com',
            'password': 'Admin@9999',
            'role':     'admin',
            'xp':       0,
            'level':    None,
            'streak':   0,
            'longest':  0,
            'bio':      'Site administrator.',
        },
    ]

    for ui in users_info:
        if not User.query.filter_by(username=ui['username']).first():
            u = User(
                username=ui['username'],
                email=ui['email'],
                role=ui['role'],
                xp=ui['xp'],
                level_id=ui['level'].id if ui['level'] else None,
                current_streak=ui['streak'],
                longest_streak=ui['longest'],
                bio=ui['bio'],
                is_active=True,
            )
            u.set_password(ui['password'])
            db.session.add(u)
    db.session.commit()
    print('Users inserted.')

    # ── 5. Habits ──────────────────────────────────────────────────────────
    alex = User.query.filter_by(username='alex_habits').first()
    sara = User.query.filter_by(username='sara_grows').first()

    cat_health  = HabitCategory.query.filter_by(name='Health & Fitness').first()
    cat_mind    = HabitCategory.query.filter_by(name='Mindfulness').first()
    cat_learn   = HabitCategory.query.filter_by(name='Learning').first()
    cat_prod    = HabitCategory.query.filter_by(name='Productivity').first()
    cat_finance = HabitCategory.query.filter_by(name='Finance').first()

    today = date.today()
    start = today - timedelta(days=30)

    alex_habits = [
        {'title': 'Morning Run',           'description': '30-minute jog every morning.',          'frequency': 'daily',    'category': cat_health,  'xp_reward': 20, 'weekdays': ''},
        {'title': 'Drink 8 Glasses Water', 'description': 'Stay hydrated throughout the day.',     'frequency': 'daily',    'category': cat_health,  'xp_reward': 10, 'weekdays': ''},
        {'title': 'Read 20 Pages',         'description': 'Read at least 20 pages of a book.',     'frequency': 'daily',    'category': cat_learn,   'xp_reward': 15, 'weekdays': ''},
        {'title': '10-min Meditation',     'description': 'Guided breathing and meditation.',      'frequency': 'daily',    'category': cat_mind,    'xp_reward': 15, 'weekdays': ''},
        {'title': 'Weekly Budget Review',  'description': 'Review weekly spending and savings.',   'frequency': 'weekly',   'category': cat_finance, 'xp_reward': 25, 'weekdays': ''},
        {'title': 'Plan Next Day Tasks',   'description': 'Write tomorrows top 3 priorities.',     'frequency': 'daily',    'category': cat_prod,    'xp_reward': 10, 'weekdays': ''},
    ]

    sara_habits = [
        {'title': 'Morning Yoga',        'description': '20-minute yoga flow after waking.',   'frequency': 'daily',    'category': cat_health, 'xp_reward': 20, 'weekdays': ''},
        {'title': 'Gratitude Journal',   'description': 'Write 3 things I am grateful for.',  'frequency': 'daily',    'category': cat_mind,   'xp_reward': 10, 'weekdays': ''},
        {'title': 'Learn Spanish',       'description': 'Duolingo or vocabulary practice.',    'frequency': 'daily',    'category': cat_learn,  'xp_reward': 15, 'weekdays': ''},
        {'title': 'No Social Media AM',  'description': 'Avoid social media before 10am.',     'frequency': 'weekdays', 'category': cat_prod,   'xp_reward': 10, 'weekdays': '0,1,2,3,4'},
    ]

    def insert_habits(user, habits_list):
        for hd in habits_list:
            if not Habit.query.filter_by(user_id=user.id, title=hd['title']).first():
                h = Habit(
                    user_id=user.id,
                    category_id=hd['category'].id,
                    title=hd['title'],
                    description=hd['description'],
                    frequency=hd['frequency'],
                    weekdays=hd['weekdays'],
                    xp_reward=hd['xp_reward'],
                    is_active=True,
                    start_date=start,
                )
                db.session.add(h)
        db.session.commit()

    insert_habits(alex, alex_habits)
    insert_habits(sara, sara_habits)
    print('Habits inserted.')

    # ── 6. Habit Logs ──────────────────────────────────────────────────────
    def log_completions(user, habit, days_back_list):
        for d in days_back_list:
            log_date = today - timedelta(days=d)
            exists = HabitLog.query.filter_by(
                user_id=user.id, habit_id=habit.id, completed_at=log_date
            ).first()
            if not exists:
                db.session.add(HabitLog(
                    user_id=user.id,
                    habit_id=habit.id,
                    completed_at=log_date,
                    xp_earned=habit.xp_reward,
                ))
        db.session.commit()

    for h in Habit.query.filter_by(user_id=alex.id).all():
        if h.frequency == 'daily':
            log_completions(alex, h, list(range(0, 12)))   # last 12 days
        elif h.frequency == 'weekly':
            log_completions(alex, h, [7, 14])

    for h in Habit.query.filter_by(user_id=sara.id).all():
        log_completions(sara, h, list(range(0, 7)))        # last 7 days

    print('Habit logs inserted.')

    # ── 7. XP Logs ─────────────────────────────────────────────────────────
    if not XPLog.query.filter_by(user_id=alex.id).first():
        db.session.add(XPLog(user_id=alex.id, amount=580, reason='Accumulated XP from habit completions'))
    if not XPLog.query.filter_by(user_id=sara.id).first():
        db.session.add(XPLog(user_id=sara.id, amount=310, reason='Accumulated XP from habit completions'))
    db.session.commit()
    print('XP Logs inserted.')

    # ── 8. Award Badges ────────────────────────────────────────────────────
    first_step   = Badge.query.filter_by(name='First Step').first()
    week_warrior = Badge.query.filter_by(name='Week Warrior').first()
    century      = Badge.query.filter_by(name='Century Club').first()

    def award(user, badge):
        if not UserBadge.query.filter_by(user_id=user.id, badge_id=badge.id).first():
            db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))

    award(alex, first_step)
    award(alex, week_warrior)
    award(alex, century)
    award(sara, first_step)
    award(sara, week_warrior)
    db.session.commit()
    print('Badges awarded.')

    # ── Summary ────────────────────────────────────────────────────────────
    print()
    print('=' * 52)
    print('  SEED DATA INSERTED SUCCESSFULLY')
    print('=' * 52)
    for ui in users_info:
        print('  Username : ' + ui['username'])
        print('  Password : ' + ui['password'])
        print('  Role     : ' + ui['role'])
        print('  Email    : ' + ui['email'])
        print('-' * 52)
