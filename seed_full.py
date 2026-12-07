"""
Full database seed for HabitHero.
Covers every table: levels, badges, categories, habit_templates (library),
rewards, challenges, site_settings, users, habits, habit_logs,
garden_plants, xp_logs, user_badges, user_challenges, journal_entries,
mood_entries, user_settings, notifications, focus_sessions.
"""

from app import create_app, db
from app.models.user import User
from app.models.habit import Habit, HabitLog, HabitCategory
from app.models.gamification import Level, Badge, UserBadge, XPLog
from app.models.garden import GardenPlant
from app.models.extras import (
    HabitTemplate, Reward, UserReward, Challenge, UserChallenge,
    JournalEntry, MoodEntry, UserSettings, FocusSession
)
from app.models.system import SiteSetting, Notification
from datetime import date, timedelta, datetime

app = create_app('development')

with app.app_context():

    today = date.today()

    # ═══════════════════════════════════════════════════════════════════════
    # 1. SITE SETTINGS
    # ═══════════════════════════════════════════════════════════════════════
    if not SiteSetting.query.first():
        db.session.add(SiteSetting(
            site_name='HabitHero',
            contact_email='support@habithero.com',
            contact_phone='+1 (555) 123-4567',
            contact_address='123 Innovation Drive, Tech City, CA 94016',
            footer_text='© 2026 HabitHero. All rights reserved.',
            theme='light',
        ))
        db.session.commit()
    print('✔ Site settings')

    # ═══════════════════════════════════════════════════════════════════════
    # 2. LEVELS  (10 levels)
    # ═══════════════════════════════════════════════════════════════════════
    levels_data = [
        {'name': 'Novice',       'min_xp': 0,    'max_xp': 99,    'badge_icon': 'fa-seedling',   'color': '#94a3b8'},
        {'name': 'Beginner',     'min_xp': 100,  'max_xp': 249,   'badge_icon': 'fa-leaf',       'color': '#22c55e'},
        {'name': 'Explorer',     'min_xp': 250,  'max_xp': 499,   'badge_icon': 'fa-compass',    'color': '#3b82f6'},
        {'name': 'Achiever',     'min_xp': 500,  'max_xp': 999,   'badge_icon': 'fa-trophy',     'color': '#f59e0b'},
        {'name': 'Champion',     'min_xp': 1000, 'max_xp': 1999,  'badge_icon': 'fa-crown',      'color': '#a855f7'},
        {'name': 'Master',       'min_xp': 2000, 'max_xp': 3499,  'badge_icon': 'fa-graduation-cap', 'color': '#ec4899'},
        {'name': 'Grandmaster',  'min_xp': 3500, 'max_xp': 5499,  'badge_icon': 'fa-gem',        'color': '#14b8a6'},
        {'name': 'Legend',       'min_xp': 5500, 'max_xp': 8999,  'badge_icon': 'fa-bolt',       'color': '#f97316'},
        {'name': 'Mythic',       'min_xp': 9000, 'max_xp': 14999, 'badge_icon': 'fa-dragon',     'color': '#ef4444'},
        {'name': 'Transcendent', 'min_xp': 15000,'max_xp': 999999,'badge_icon': 'fa-infinity',   'color': '#6366f1'},
    ]
    for ld in levels_data:
        if not Level.query.filter_by(name=ld['name']).first():
            db.session.add(Level(**ld))
    db.session.commit()
    print('✔ Levels (10)')

    # ═══════════════════════════════════════════════════════════════════════
    # 3. BADGES  (10 badges)
    # ═══════════════════════════════════════════════════════════════════════
    badges_data = [
        {'name': 'First Step',      'description': 'Complete your very first habit.',               'icon': 'fa-shoe-prints',    'color': '#22c55e', 'condition_type': 'total_completions', 'condition_value': 1},
        {'name': 'Habit Spark',     'description': 'Complete a habit 5 times.',                     'icon': 'fa-fire-flame-simple','color':'#f97316','condition_type': 'total_completions', 'condition_value': 5},
        {'name': 'Week Warrior',    'description': 'Maintain a 7-day streak.',                      'icon': 'fa-fire',           'color': '#f97316', 'condition_type': 'streak',            'condition_value': 7},
        {'name': 'Fortnight Force', 'description': 'Keep a 14-day streak going.',                   'icon': 'fa-fire-flame-curved','color':'#ef4444','condition_type': 'streak',            'condition_value': 14},
        {'name': 'Month Master',    'description': 'Complete habits every day for 30 days.',        'icon': 'fa-calendar-check', 'color': '#a855f7', 'condition_type': 'streak',            'condition_value': 30},
        {'name': 'Habit Builder',   'description': 'Create 5 different habits.',                    'icon': 'fa-hammer',         'color': '#3b82f6', 'condition_type': 'total_habits',      'condition_value': 5},
        {'name': 'Century Club',    'description': 'Earn 100 XP total.',                            'icon': 'fa-star',           'color': '#f59e0b', 'condition_type': 'xp',                'condition_value': 100},
        {'name': 'XP Powerhouse',   'description': 'Earn 500 XP total.',                            'icon': 'fa-bolt',           'color': '#6366f1', 'condition_type': 'xp',                'condition_value': 500},
        {'name': 'Garden Guru',     'description': 'Grow a plant to Mature stage.',                 'icon': 'fa-seedling',       'color': '#14b8a6', 'condition_type': 'mature_plant',      'condition_value': 1},
        {'name': 'Challenge Crusher','description': 'Complete your first challenge.',               'icon': 'fa-trophy',         'color': '#ec4899', 'condition_type': 'challenges_completed','condition_value': 1},
    ]
    for bd in badges_data:
        if not Badge.query.filter_by(name=bd['name']).first():
            db.session.add(Badge(**bd))
    db.session.commit()
    print('✔ Badges (10)')

    # ═══════════════════════════════════════════════════════════════════════
    # 4. HABIT CATEGORIES  (12 categories)
    # ═══════════════════════════════════════════════════════════════════════
    categories_data = [
        {'name': 'Health & Fitness', 'icon': 'fa-heartbeat',      'color': '#ef4444'},
        {'name': 'Mindfulness',      'icon': 'fa-brain',           'color': '#8b5cf6'},
        {'name': 'Learning',         'icon': 'fa-book',            'color': '#3b82f6'},
        {'name': 'Productivity',     'icon': 'fa-tasks',           'color': '#f59e0b'},
        {'name': 'Social',           'icon': 'fa-users',           'color': '#22c55e'},
        {'name': 'Finance',          'icon': 'fa-wallet',          'color': '#14b8a6'},
        {'name': 'Nutrition',        'icon': 'fa-apple-whole',     'color': '#f97316'},
        {'name': 'Sleep',            'icon': 'fa-moon',            'color': '#6366f1'},
        {'name': 'Creativity',       'icon': 'fa-palette',         'color': '#ec4899'},
        {'name': 'Career',           'icon': 'fa-briefcase',       'color': '#0ea5e9'},
        {'name': 'Environment',      'icon': 'fa-leaf',            'color': '#16a34a'},
        {'name': 'Relationships',    'icon': 'fa-heart',           'color': '#e11d48'},
    ]
    for cd in categories_data:
        if not HabitCategory.query.filter_by(name=cd['name']).first():
            db.session.add(HabitCategory(**cd))
    db.session.commit()
    print('✔ Categories (12)')

    # ═══════════════════════════════════════════════════════════════════════
    # 5. HABIT LIBRARY / TEMPLATES  (40 templates)
    # ═══════════════════════════════════════════════════════════════════════
    templates_data = [
        # Health & Fitness
        {'title': 'Morning Run',              'description': 'Go for a 30-minute run every morning to boost energy and cardiovascular health.', 'category': 'Health & Fitness', 'icon': 'fa-person-running',    'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'fitness,cardio,morning',      'is_featured': True},
        {'title': '10,000 Steps Daily',       'description': 'Walk at least 10,000 steps per day for sustained activity.',                       'category': 'Health & Fitness', 'icon': 'fa-shoe-prints',       'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'walking,fitness,daily',       'is_featured': True},
        {'title': 'Strength Training',        'description': 'Complete a 45-minute strength workout 3 days a week.',                             'category': 'Health & Fitness', 'icon': 'fa-dumbbell',          'color': '#ef4444', 'frequency': 'weekdays', 'xp_reward': 25, 'difficulty': 'hard',   'tags': 'gym,strength,weights',        'is_featured': False},
        {'title': 'Evening Stretch',          'description': 'Spend 10 minutes stretching before bed to improve flexibility.',                   'category': 'Health & Fitness', 'icon': 'fa-child-reaching',    'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'flexibility,recovery,evening','is_featured': False},
        {'title': 'Cold Shower',              'description': 'Start the day with a 2-minute cold shower to increase alertness.',                  'category': 'Health & Fitness', 'icon': 'fa-shower',            'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'hard',   'tags': 'wellness,morning,discipline', 'is_featured': False},
        # Mindfulness
        {'title': '10-min Meditation',        'description': 'Sit quietly and focus on your breath for 10 minutes each morning.',                'category': 'Mindfulness',      'icon': 'fa-spa',               'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'meditation,calm,morning',     'is_featured': True},
        {'title': 'Gratitude Journal',        'description': 'Write down 3 things you are grateful for every evening.',                          'category': 'Mindfulness',      'icon': 'fa-book-open',         'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'journal,gratitude,evening',   'is_featured': True},
        {'title': 'Digital Detox Hour',       'description': 'Spend one hour each evening without any screens.',                                 'category': 'Mindfulness',      'icon': 'fa-mobile-screen-button','color':'#8b5cf6','frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'detox,screen,evening',        'is_featured': False},
        {'title': 'Deep Breathing',           'description': 'Practice 5 minutes of box breathing twice a day.',                                 'category': 'Mindfulness',      'icon': 'fa-wind',              'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'breathing,stress,calm',       'is_featured': False},
        # Learning
        {'title': 'Read 20 Pages',            'description': 'Read at least 20 pages of a non-fiction or fiction book daily.',                   'category': 'Learning',         'icon': 'fa-book',              'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'reading,books,knowledge',     'is_featured': True},
        {'title': 'Learn a New Language',     'description': 'Practice your target language for 20 minutes via Duolingo or flashcards.',         'category': 'Learning',         'icon': 'fa-language',          'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'language,duolingo,study',     'is_featured': True},
        {'title': 'Online Course Lesson',     'description': 'Complete at least one lesson from an online course every day.',                    'category': 'Learning',         'icon': 'fa-graduation-cap',    'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'course,online,skills',        'is_featured': False},
        {'title': 'Learn to Code',            'description': 'Spend 30 minutes coding or doing a programming challenge.',                        'category': 'Learning',         'icon': 'fa-code',              'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'hard',   'tags': 'coding,programming,tech',     'is_featured': False},
        {'title': 'Vocabulary Builder',       'description': 'Learn 5 new words and use them in a sentence.',                                    'category': 'Learning',         'icon': 'fa-spell-check',       'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'vocabulary,words,language',   'is_featured': False},
        # Productivity
        {'title': 'Plan Next Day Tasks',      'description': 'Write your top 3 priorities for tomorrow every evening.',                          'category': 'Productivity',     'icon': 'fa-list-check',        'color': '#f59e0b', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'planning,tasks,evening',      'is_featured': True},
        {'title': 'Pomodoro Focus Session',   'description': 'Complete two 25-minute focused work sessions without distractions.',               'category': 'Productivity',     'icon': 'fa-stopwatch',         'color': '#f59e0b', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'focus,pomodoro,work',         'is_featured': True},
        {'title': 'Inbox Zero',               'description': 'Clear your email inbox to zero every weekday.',                                    'category': 'Productivity',     'icon': 'fa-envelope',          'color': '#f59e0b', 'frequency': 'weekdays', 'xp_reward': 15, 'difficulty': 'medium', 'tags': 'email,inbox,work',            'is_featured': False},
        {'title': 'No Social Media AM',       'description': 'Avoid all social media before 10:00 AM on weekdays.',                              'category': 'Productivity',     'icon': 'fa-ban',               'color': '#f59e0b', 'frequency': 'weekdays', 'xp_reward': 10, 'difficulty': 'medium', 'tags': 'social,focus,morning',        'is_featured': False},
        {'title': 'Weekly Review',            'description': 'Spend 30 minutes every Sunday reviewing your week and planning the next.',         'category': 'Productivity',     'icon': 'fa-magnifying-glass',  'color': '#f59e0b', 'frequency': 'weekly',   'xp_reward': 25, 'difficulty': 'medium', 'tags': 'review,planning,weekly',      'is_featured': False},
        # Nutrition
        {'title': 'Drink 8 Glasses of Water', 'description': 'Drink at least 2 litres of water throughout the day.',                            'category': 'Nutrition',        'icon': 'fa-droplet',           'color': '#f97316', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'hydration,water,health',      'is_featured': True},
        {'title': 'Eat a Healthy Breakfast',  'description': 'Start each morning with a nutritious, balanced breakfast.',                        'category': 'Nutrition',        'icon': 'fa-utensils',          'color': '#f97316', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'breakfast,nutrition,morning', 'is_featured': False},
        {'title': 'No Junk Food',             'description': 'Avoid processed snacks, fast food, and sugary drinks today.',                      'category': 'Nutrition',        'icon': 'fa-circle-xmark',      'color': '#f97316', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'hard',   'tags': 'diet,clean,nutrition',        'is_featured': False},
        {'title': 'Meal Prep Sunday',         'description': 'Prepare healthy meals for the upcoming week every Sunday.',                        'category': 'Nutrition',        'icon': 'fa-bowl-food',         'color': '#f97316', 'frequency': 'weekly',   'xp_reward': 30, 'difficulty': 'medium', 'tags': 'meal-prep,cooking,weekly',    'is_featured': False},
        # Sleep
        {'title': 'Sleep by 11 PM',           'description': 'Be in bed with lights off no later than 11:00 PM every night.',                   'category': 'Sleep',            'icon': 'fa-moon',              'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'sleep,bedtime,recovery',      'is_featured': True},
        {'title': 'No Screen 1hr Before Bed', 'description': 'Avoid all screens for one hour before sleeping.',                                  'category': 'Sleep',            'icon': 'fa-tv',                'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'screen,sleep,evening',        'is_featured': False},
        {'title': '8 Hours of Sleep',         'description': 'Get a full 8 hours of uninterrupted sleep each night.',                            'category': 'Sleep',            'icon': 'fa-bed',               'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'hard',   'tags': 'sleep,health,recovery',       'is_featured': False},
        # Finance
        {'title': 'Weekly Budget Review',     'description': 'Review your spending and savings versus your budget every week.',                  'category': 'Finance',          'icon': 'fa-chart-pie',         'color': '#14b8a6', 'frequency': 'weekly',   'xp_reward': 25, 'difficulty': 'medium', 'tags': 'budget,finance,weekly',       'is_featured': True},
        {'title': 'Log Daily Expenses',       'description': 'Record every expense in a budgeting app or spreadsheet each day.',                 'category': 'Finance',          'icon': 'fa-receipt',           'color': '#14b8a6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'expenses,budget,daily',       'is_featured': False},
        {'title': 'Save 10% of Income',       'description': 'Transfer 10% of any income received into your savings account.',                  'category': 'Finance',          'icon': 'fa-piggy-bank',        'color': '#14b8a6', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'hard',   'tags': 'savings,finance,money',       'is_featured': False},
        # Creativity
        {'title': 'Daily Sketching',          'description': 'Spend 15 minutes sketching or doodling anything you like.',                        'category': 'Creativity',       'icon': 'fa-pencil',            'color': '#ec4899', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'art,sketch,creative',         'is_featured': False},
        {'title': 'Write 500 Words',          'description': 'Write freely for at least 500 words, any topic.',                                  'category': 'Creativity',       'icon': 'fa-pen-nib',           'color': '#ec4899', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'writing,creative,daily',      'is_featured': True},
        {'title': 'Practice an Instrument',   'description': 'Practice your musical instrument for at least 20 minutes.',                        'category': 'Creativity',       'icon': 'fa-music',             'color': '#ec4899', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'music,instrument,practice',   'is_featured': False},
        # Career
        {'title': 'Network Outreach',         'description': 'Send one meaningful message or connection request to someone in your industry.',   'category': 'Career',           'icon': 'fa-handshake',         'color': '#0ea5e9', 'frequency': 'weekdays', 'xp_reward': 20, 'difficulty': 'medium', 'tags': 'networking,career,linkedin',  'is_featured': False},
        {'title': 'Portfolio Update',         'description': 'Add at least one new item or update to your portfolio or resume weekly.',          'category': 'Career',           'icon': 'fa-briefcase',         'color': '#0ea5e9', 'frequency': 'weekly',   'xp_reward': 25, 'difficulty': 'medium', 'tags': 'portfolio,career,weekly',     'is_featured': False},
        # Environment
        {'title': 'Plastic-Free Day',         'description': 'Go through the entire day without using single-use plastic.',                      'category': 'Environment',      'icon': 'fa-recycle',           'color': '#16a34a', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'eco,plastic,green',           'is_featured': False},
        {'title': 'Tidy Your Space',          'description': 'Spend 10 minutes decluttering and tidying your living or work area.',              'category': 'Environment',      'icon': 'fa-broom',             'color': '#16a34a', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'clean,tidy,environment',      'is_featured': False},
        # Relationships
        {'title': 'Call a Friend or Family',  'description': 'Make a phone or video call to a friend or family member.',                        'category': 'Relationships',    'icon': 'fa-phone',             'color': '#e11d48', 'frequency': 'weekly',   'xp_reward': 15, 'difficulty': 'easy',   'tags': 'social,family,connection',    'is_featured': False},
        {'title': 'Random Act of Kindness',   'description': 'Do one unexpected kind thing for someone else today.',                             'category': 'Relationships',    'icon': 'fa-heart',             'color': '#e11d48', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'kindness,social,community',   'is_featured': True},
        # Social
        {'title': 'Join a Community Event',   'description': 'Attend or participate in a club, class, or community gathering.',                  'category': 'Social',           'icon': 'fa-users',             'color': '#22c55e', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'medium', 'tags': 'community,social,event',      'is_featured': False},
        {'title': 'Volunteer Work',           'description': 'Dedicate at least one hour to volunteer work this week.',                          'category': 'Social',           'icon': 'fa-hands-helping',     'color': '#22c55e', 'frequency': 'weekly',   'xp_reward': 30, 'difficulty': 'medium', 'tags': 'volunteer,giving,social',     'is_featured': False},
    ]

    added_templates = 0
    for td in templates_data:
        if not HabitTemplate.query.filter_by(title=td['title']).first():
            db.session.add(HabitTemplate(
                title=td['title'],
                description=td['description'],
                category=td['category'],
                icon=td['icon'],
                color=td['color'],
                frequency=td['frequency'],
                xp_reward=td['xp_reward'],
                difficulty=td['difficulty'],
                tags=td['tags'],
                is_featured=td.get('is_featured', False),
                is_published=True,
                clone_count=0,
            ))
            added_templates += 1
    db.session.commit()
    print(f'✔ Habit library / templates ({added_templates} new, {len(templates_data)} total)')

    # ═══════════════════════════════════════════════════════════════════════
    # 6. REWARDS  (15 rewards)
    # ═══════════════════════════════════════════════════════════════════════
    rewards_data = [
        # Wellness
        {'name': 'Spa Day Pass',           'description': 'Treat yourself to a full-day spa experience. You earned it!',             'icon': 'fa-spa',           'color': '#8b5cf6', 'category': 'Wellness',     'xp_cost': 500,  'stock': -1},
        {'name': 'Relaxation Kit',         'description': 'A curated kit with scented candles, bath salts, and herbal tea.',         'icon': 'fa-gift',          'color': '#a855f7', 'category': 'Wellness',     'xp_cost': 200,  'stock': 50},
        {'name': 'Yoga Class Voucher',     'description': 'One free drop-in yoga class at a partner studio.',                        'icon': 'fa-child-reaching','color': '#6366f1', 'category': 'Wellness',     'xp_cost': 150,  'stock': 100},
        # Learning
        {'name': 'Premium Course Access',  'description': '1-month access to any premium course on our partner learning platform.',  'icon': 'fa-graduation-cap','color': '#3b82f6', 'category': 'Learning',     'xp_cost': 400,  'stock': -1},
        {'name': 'Audiobook Credit',       'description': 'Download one audiobook of your choice from our library partner.',         'icon': 'fa-headphones',    'color': '#0ea5e9', 'category': 'Learning',     'xp_cost': 150,  'stock': -1},
        {'name': 'E-Book Bundle',          'description': 'Access a bundle of 5 hand-picked e-books on productivity and habits.',    'icon': 'fa-book',          'color': '#1d4ed8', 'category': 'Learning',     'xp_cost': 100,  'stock': -1},
        # Productivity
        {'name': 'Premium Theme Unlock',   'description': 'Unlock an exclusive dark-mode theme for your HabitHero dashboard.',       'icon': 'fa-palette',       'color': '#f59e0b', 'category': 'App Perks',    'xp_cost': 50,   'stock': -1},
        {'name': 'Custom Badge Frame',     'description': 'A special animated frame for your profile badge.',                        'icon': 'fa-id-badge',      'color': '#ec4899', 'category': 'App Perks',    'xp_cost': 75,   'stock': -1},
        {'name': 'Extra Garden Slot',      'description': 'Unlock one additional plant slot in your personal garden.',               'icon': 'fa-seedling',      'color': '#16a34a', 'category': 'App Perks',    'xp_cost': 100,  'stock': -1},
        # Food & Drink
        {'name': 'Coffee Shop Voucher',    'description': 'A £5 voucher redeemable at a local or partner coffee shop.',              'icon': 'fa-mug-hot',       'color': '#a16207', 'category': 'Food & Drink',  'xp_cost': 200,  'stock': 200},
        {'name': 'Healthy Snack Box',      'description': 'A monthly box of curated healthy snacks delivered to your door.',         'icon': 'fa-apple-whole',   'color': '#f97316', 'category': 'Food & Drink',  'xp_cost': 350,  'stock': 30},
        # Experiences
        {'name': 'Movie Night Pack',       'description': 'Two cinema tickets and a large popcorn combo.',                           'icon': 'fa-film',          'color': '#ef4444', 'category': 'Experiences',  'xp_cost': 300,  'stock': 75},
        {'name': 'Fitness Class Bundle',   'description': '3 group fitness classes at a local gym of your choice.',                  'icon': 'fa-dumbbell',      'color': '#22c55e', 'category': 'Experiences',  'xp_cost': 400,  'stock': 50},
        {'name': 'Weekend Hike Voucher',   'description': 'Guided group hike at a scenic national park.',                            'icon': 'fa-mountain-sun',  'color': '#14b8a6', 'category': 'Experiences',  'xp_cost': 500,  'stock': 20},
        # Charity
        {'name': 'Plant a Tree',           'description': 'We will plant a real tree in your name through our charity partner.',     'icon': 'fa-tree',          'color': '#15803d', 'category': 'Charity',      'xp_cost': 100,  'stock': -1},
    ]
    added_rewards = 0
    for rd in rewards_data:
        if not Reward.query.filter_by(name=rd['name']).first():
            db.session.add(Reward(
                name=rd['name'],
                description=rd['description'],
                icon=rd['icon'],
                color=rd['color'],
                category=rd['category'],
                xp_cost=rd['xp_cost'],
                stock=rd['stock'],
                is_active=True,
            ))
            added_rewards += 1
    db.session.commit()
    print(f'✔ Rewards ({added_rewards} new, {len(rewards_data)} total)')

    # ═══════════════════════════════════════════════════════════════════════
    # 7. CHALLENGES  (8 challenges)
    # ═══════════════════════════════════════════════════════════════════════
    challenges_data = [
        {'title': '7-Day Hydration Challenge',    'description': 'Drink 8 glasses of water every day for 7 consecutive days.',          'icon': 'fa-droplet',         'color': '#3b82f6', 'challenge_type': 'streak',       'xp_reward': 70,  'target_count': 7,  'target_unit': 'days',        'duration_days': 7},
        {'title': '30-Day Morning Routine',       'description': 'Complete your morning habit every day for 30 days straight.',         'icon': 'fa-sun',             'color': '#f59e0b', 'challenge_type': 'streak',       'xp_reward': 300, 'target_count': 30, 'target_unit': 'days',        'duration_days': 30},
        {'title': 'Read 10 Books This Month',     'description': 'Log your reading habit 10 times in a single month.',                  'icon': 'fa-book',            'color': '#8b5cf6', 'challenge_type': 'completions',  'xp_reward': 150, 'target_count': 10, 'target_unit': 'completions', 'duration_days': 30},
        {'title': '21-Day No Junk Food',          'description': 'Avoid junk food every day for 21 days. Reset on first miss.',         'icon': 'fa-apple-whole',     'color': '#22c55e', 'challenge_type': 'streak',       'xp_reward': 210, 'target_count': 21, 'target_unit': 'days',        'duration_days': 21},
        {'title': 'Fitness Month',                'description': 'Work out or run at least 20 times in a 30-day window.',               'icon': 'fa-dumbbell',        'color': '#ef4444', 'challenge_type': 'completions',  'xp_reward': 200, 'target_count': 20, 'target_unit': 'completions', 'duration_days': 30},
        {'title': '14-Day Mindfulness Sprint',    'description': 'Meditate or journal every day for 14 consecutive days.',              'icon': 'fa-spa',             'color': '#a855f7', 'challenge_type': 'streak',       'xp_reward': 140, 'target_count': 14, 'target_unit': 'days',        'duration_days': 14},
        {'title': 'Weekly Savings Streak',        'description': 'Log your budget review habit every week for 4 weeks.',                'icon': 'fa-piggy-bank',      'color': '#14b8a6', 'challenge_type': 'completions',  'xp_reward': 100, 'target_count': 4,  'target_unit': 'completions', 'duration_days': 28},
        {'title': '10 Creative Sessions',         'description': 'Complete a creative habit (writing, art, music) 10 times.',           'icon': 'fa-palette',         'color': '#ec4899', 'challenge_type': 'completions',  'xp_reward': 120, 'target_count': 10, 'target_unit': 'completions', 'duration_days': 30},
    ]
    for ch in challenges_data:
        if not Challenge.query.filter_by(title=ch['title']).first():
            db.session.add(Challenge(
                title=ch['title'],
                description=ch['description'],
                icon=ch['icon'],
                color=ch['color'],
                challenge_type=ch['challenge_type'],
                xp_reward=ch['xp_reward'],
                duration_days=ch['duration_days'],
                target_count=ch['target_count'],
                target_unit=ch['target_unit'],
                start_date=today - timedelta(days=5),
                end_date=today + timedelta(days=ch['duration_days']),
                is_active=True,
            ))
    db.session.commit()
    print(f'✔ Challenges ({len(challenges_data)})')

    # ═══════════════════════════════════════════════════════════════════════
    # 8. USERS  (3 users)
    # ═══════════════════════════════════════════════════════════════════════
    achiever_lvl = Level.query.filter_by(name='Achiever').first()
    explorer_lvl = Level.query.filter_by(name='Explorer').first()

    users_seed = [
        {'username': 'alex_habits', 'email': 'alex@habithero.com',  'password': 'Alex@1234',  'role': 'user',  'xp': 580, 'level': achiever_lvl, 'streak': 12, 'longest': 21, 'bio': 'Fitness enthusiast building better daily routines.'},
        {'username': 'sara_grows',  'email': 'sara@habithero.com',  'password': 'Sara@5678',  'role': 'user',  'xp': 310, 'level': explorer_lvl, 'streak': 7,  'longest': 14, 'bio': 'Mindfulness practitioner and avid reader.'},
        {'username': 'admin',       'email': 'admin@habithero.com', 'password': 'Admin@9999', 'role': 'admin', 'xp': 0,   'level': None,          'streak': 0,  'longest': 0,  'bio': 'Site administrator.'},
    ]
    for ui in users_seed:
        if not User.query.filter_by(username=ui['username']).first():
            u = User(
                username=ui['username'], email=ui['email'], role=ui['role'],
                xp=ui['xp'], level_id=ui['level'].id if ui['level'] else None,
                current_streak=ui['streak'], longest_streak=ui['longest'],
                bio=ui['bio'], is_active=True,
            )
            u.set_password(ui['password'])
            db.session.add(u)
    db.session.commit()

    alex  = User.query.filter_by(username='alex_habits').first()
    sara  = User.query.filter_by(username='sara_grows').first()
    admin = User.query.filter_by(username='admin').first()
    print('✔ Users (3)')

    # ═══════════════════════════════════════════════════════════════════════
    # 9. HABITS for alex & sara
    # ═══════════════════════════════════════════════════════════════════════
    def cat(name):
        return HabitCategory.query.filter_by(name=name).first()

    start30 = today - timedelta(days=30)

    alex_habits_list = [
        {'title': 'Morning Run',           'desc': '30-minute jog every morning.',          'freq': 'daily',    'cat': 'Health & Fitness', 'xp': 20, 'wd': ''},
        {'title': 'Drink 8 Glasses Water', 'desc': 'Stay hydrated throughout the day.',     'freq': 'daily',    'cat': 'Nutrition',         'xp': 10, 'wd': ''},
        {'title': 'Read 20 Pages',         'desc': 'Read at least 20 pages of a book.',     'freq': 'daily',    'cat': 'Learning',          'xp': 15, 'wd': ''},
        {'title': '10-min Meditation',     'desc': 'Guided breathing and meditation.',      'freq': 'daily',    'cat': 'Mindfulness',       'xp': 15, 'wd': ''},
        {'title': 'Weekly Budget Review',  'desc': 'Review weekly spending and savings.',   'freq': 'weekly',   'cat': 'Finance',           'xp': 25, 'wd': ''},
        {'title': 'Plan Next Day Tasks',   'desc': 'Write tomorrows top 3 priorities.',     'freq': 'daily',    'cat': 'Productivity',      'xp': 10, 'wd': ''},
        {'title': 'Evening Stretch',       'desc': '10 minutes of full-body stretching.',   'freq': 'daily',    'cat': 'Health & Fitness',  'xp': 10, 'wd': ''},
    ]
    sara_habits_list = [
        {'title': 'Morning Yoga',         'desc': '20-minute yoga flow after waking.',   'freq': 'daily',    'cat': 'Health & Fitness', 'xp': 20, 'wd': ''},
        {'title': 'Gratitude Journal',    'desc': 'Write 3 things I am grateful for.',  'freq': 'daily',    'cat': 'Mindfulness',      'xp': 10, 'wd': ''},
        {'title': 'Learn Spanish',        'desc': 'Duolingo or vocabulary practice.',    'freq': 'daily',    'cat': 'Learning',         'xp': 15, 'wd': ''},
        {'title': 'No Social Media AM',   'desc': 'Avoid social media before 10am.',     'freq': 'weekdays', 'cat': 'Productivity',     'xp': 10, 'wd': '0,1,2,3,4'},
        {'title': 'Sleep by 11 PM',       'desc': 'Lights off before 11pm.',            'freq': 'daily',    'cat': 'Sleep',            'xp': 15, 'wd': ''},
    ]

    def insert_habits(user, habits_list):
        for hd in habits_list:
            if not Habit.query.filter_by(user_id=user.id, title=hd['title']).first():
                c = cat(hd['cat'])
                db.session.add(Habit(
                    user_id=user.id, category_id=c.id if c else None,
                    title=hd['title'], description=hd['desc'],
                    frequency=hd['freq'], weekdays=hd['wd'],
                    xp_reward=hd['xp'], is_active=True, start_date=start30,
                ))
        db.session.commit()

    insert_habits(alex, alex_habits_list)
    insert_habits(sara, sara_habits_list)
    print('✔ Habits (alex: 7, sara: 5)')

    # ═══════════════════════════════════════════════════════════════════════
    # 10. HABIT LOGS  (past completions)
    # ═══════════════════════════════════════════════════════════════════════
    def log_days(user, habit, days_back):
        for d in days_back:
            log_date = today - timedelta(days=d)
            if not HabitLog.query.filter_by(user_id=user.id, habit_id=habit.id, completed_at=log_date).first():
                db.session.add(HabitLog(
                    user_id=user.id, habit_id=habit.id,
                    completed_at=log_date, xp_earned=habit.xp_reward,
                ))
        db.session.commit()

    for h in Habit.query.filter_by(user_id=alex.id).all():
        if h.frequency == 'daily':
            log_days(alex, h, list(range(0, 14)))
        elif h.frequency == 'weekly':
            log_days(alex, h, [7, 14, 21])

    for h in Habit.query.filter_by(user_id=sara.id).all():
        if h.frequency in ('daily', 'weekdays'):
            log_days(sara, h, list(range(0, 8)))
        elif h.frequency == 'weekly':
            log_days(sara, h, [7])

    print('✔ Habit logs (alex: 14 days, sara: 8 days)')

    # ═══════════════════════════════════════════════════════════════════════
    # 11. GARDEN PLANTS
    # ═══════════════════════════════════════════════════════════════════════
    species_pool = ['Emerald Sprout', 'Crimson Rose', 'Golden Fern', 'Azure Orchid', 'Lavender Bush', 'Jade Cactus', 'Sunblossom']
    for idx, h in enumerate(Habit.query.filter_by(user_id=alex.id).all()):
        if not GardenPlant.query.filter_by(user_id=alex.id, habit_id=h.id).first():
            completions = HabitLog.query.filter_by(user_id=alex.id, habit_id=h.id).count()
            stage = 1
            if completions >= 21: stage = 5
            elif completions >= 14: stage = 4
            elif completions >= 7: stage = 3
            elif completions >= 3: stage = 2
            db.session.add(GardenPlant(
                user_id=alex.id, habit_id=h.id,
                species=species_pool[idx % len(species_pool)],
                stage=stage, growth_points=completions,
                water_count=completions, health_status='thriving',
                last_watered_at=datetime.utcnow(),
            ))
    for idx, h in enumerate(Habit.query.filter_by(user_id=sara.id).all()):
        if not GardenPlant.query.filter_by(user_id=sara.id, habit_id=h.id).first():
            completions = HabitLog.query.filter_by(user_id=sara.id, habit_id=h.id).count()
            stage = 1
            if completions >= 21: stage = 5
            elif completions >= 14: stage = 4
            elif completions >= 7: stage = 3
            elif completions >= 3: stage = 2
            db.session.add(GardenPlant(
                user_id=sara.id, habit_id=h.id,
                species=species_pool[(idx + 2) % len(species_pool)],
                stage=stage, growth_points=completions,
                water_count=completions, health_status='healthy',
                last_watered_at=datetime.utcnow(),
            ))
    db.session.commit()
    print('✔ Garden plants')

    # ═══════════════════════════════════════════════════════════════════════
    # 12. XP LOGS
    # ═══════════════════════════════════════════════════════════════════════
    if not XPLog.query.filter_by(user_id=alex.id).first():
        db.session.add(XPLog(user_id=alex.id, amount=580, reason='Accumulated XP from habit completions'))
    if not XPLog.query.filter_by(user_id=sara.id).first():
        db.session.add(XPLog(user_id=sara.id, amount=310, reason='Accumulated XP from habit completions'))
    db.session.commit()
    print('✔ XP logs')

    # ═══════════════════════════════════════════════════════════════════════
    # 13. BADGES AWARDED
    # ═══════════════════════════════════════════════════════════════════════
    def award(user, badge_name):
        b = Badge.query.filter_by(name=badge_name).first()
        if b and not UserBadge.query.filter_by(user_id=user.id, badge_id=b.id).first():
            db.session.add(UserBadge(user_id=user.id, badge_id=b.id))

    for name in ['First Step', 'Habit Spark', 'Week Warrior', 'Fortnight Force', 'Century Club', 'XP Powerhouse', 'Habit Builder', 'Garden Guru']:
        award(alex, name)
    for name in ['First Step', 'Habit Spark', 'Week Warrior', 'Century Club']:
        award(sara, name)
    db.session.commit()
    print('✔ Badges awarded (alex: 8, sara: 4)')

    # ═══════════════════════════════════════════════════════════════════════
    # 14. CHALLENGES – enroll alex & sara
    # ═══════════════════════════════════════════════════════════════════════
    alex_run = Habit.query.filter_by(user_id=alex.id, title='Morning Run').first()
    sara_yoga = Habit.query.filter_by(user_id=sara.id, title='Morning Yoga').first()
    ch30 = Challenge.query.filter_by(title='30-Day Morning Routine').first()
    ch7  = Challenge.query.filter_by(title='7-Day Hydration Challenge').first()

    if ch30 and alex_run and not UserChallenge.query.filter_by(user_id=alex.id, challenge_id=ch30.id).first():
        db.session.add(UserChallenge(user_id=alex.id, challenge_id=ch30.id, habit_id=alex_run.id, progress=12))
    if ch7 and sara_yoga and not UserChallenge.query.filter_by(user_id=sara.id, challenge_id=ch7.id).first():
        db.session.add(UserChallenge(user_id=sara.id, challenge_id=ch7.id, habit_id=sara_yoga.id, progress=7, is_complete=True, completed_at=datetime.utcnow()))
    db.session.commit()
    print('✔ User challenges')

    # ═══════════════════════════════════════════════════════════════════════
    # 15. JOURNAL ENTRIES
    # ═══════════════════════════════════════════════════════════════════════
    journals = [
        {'user': alex,  'title': 'Great start to the week!',    'content': 'Nailed my morning run and meditation today. Feeling energized and ready to tackle the week. The consistency is really paying off — I can feel the positive momentum building.',           'mood': 'great',   'score': 5, 'tags': 'fitness,motivation',  'days': 0},
        {'user': alex,  'title': 'Tough day but kept going',     'content': 'Work was stressful but I still managed to get my run in. It was shorter than usual but I am proud I did not skip. Small wins matter.',                                                   'mood': 'okay',    'score': 3, 'tags': 'resilience,work',     'days': 3},
        {'user': alex,  'title': 'Meal prep Sunday success',     'content': 'Prepared all meals for the week. Brown rice, grilled chicken, roasted veggies. Feeling organised and healthy choices will be so much easier this week.',                               'mood': 'good',    'score': 4, 'tags': 'nutrition,planning',  'days': 7},
        {'user': sara,  'title': 'Yoga transformed my morning',  'content': 'Starting with 20 minutes of yoga has completely changed how I feel throughout the day. Calmer, more focused, and genuinely happier. So grateful I built this habit.',                   'mood': 'great',   'score': 5, 'tags': 'yoga,mindfulness',    'days': 1},
        {'user': sara,  'title': 'Gratitude changes everything', 'content': 'On rough days writing three things I am grateful for genuinely shifts my mindset. Today I was grateful for good coffee, sunny weather, and a funny conversation with a colleague.',     'mood': 'good',    'score': 4, 'tags': 'gratitude,mindset',   'days': 4},
        {'user': sara,  'title': 'Spanish milestone!',           'description': '', 'content': 'Reached a 30-day Duolingo streak today. My conversational Spanish is noticeably improving. Next goal: watch a Spanish film without subtitles.',                       'mood': 'great',   'score': 5, 'tags': 'spanish,learning',    'days': 6},
    ]
    for jd in journals:
        entry_date = today - timedelta(days=jd['days'])
        if not JournalEntry.query.filter_by(user_id=jd['user'].id, entry_date=entry_date).first():
            db.session.add(JournalEntry(
                user_id=jd['user'].id, title=jd['title'],
                content=jd['content'], mood=jd['mood'],
                tags=jd['tags'], entry_date=entry_date,
            ))
    db.session.commit()
    print('✔ Journal entries (6)')

    # ═══════════════════════════════════════════════════════════════════════
    # 16. MOOD ENTRIES
    # ═══════════════════════════════════════════════════════════════════════
    moods = [
        # alex – last 7 days
        {'user': alex, 'mood': 'great', 'score': 5, 'note': 'Crushed my workout!',          'days': 0},
        {'user': alex, 'mood': 'good',  'score': 4, 'note': 'Productive work day.',          'days': 1},
        {'user': alex, 'mood': 'okay',  'score': 3, 'note': 'Bit tired but managed habits.', 'days': 2},
        {'user': alex, 'mood': 'good',  'score': 4, 'note': 'Nice run in the park.',         'days': 3},
        {'user': alex, 'mood': 'great', 'score': 5, 'note': 'Everything clicked today.',     'days': 4},
        {'user': alex, 'mood': 'good',  'score': 4, 'note': 'Calm and focused.',             'days': 5},
        {'user': alex, 'mood': 'okay',  'score': 3, 'note': 'Rainy day, stayed indoors.',    'days': 6},
        # sara – last 5 days
        {'user': sara, 'mood': 'great', 'score': 5, 'note': 'Yoga was amazing.',             'days': 0},
        {'user': sara, 'mood': 'good',  'score': 4, 'note': 'Grateful and present.',         'days': 1},
        {'user': sara, 'mood': 'good',  'score': 4, 'note': 'Spanish lesson clicked!',       'days': 2},
        {'user': sara, 'mood': 'okay',  'score': 3, 'note': 'Bit anxious but journaled.',    'days': 3},
        {'user': sara, 'mood': 'great', 'score': 5, 'note': 'Full streak maintained.',       'days': 4},
    ]
    for md in moods:
        entry_date = today - timedelta(days=md['days'])
        if not MoodEntry.query.filter_by(user_id=md['user'].id, entry_date=entry_date).first():
            db.session.add(MoodEntry(
                user_id=md['user'].id, mood=md['mood'],
                mood_score=md['score'], note=md['note'], entry_date=entry_date,
            ))
    db.session.commit()
    print('✔ Mood entries (12)')

    # ═══════════════════════════════════════════════════════════════════════
    # 17. USER SETTINGS
    # ═══════════════════════════════════════════════════════════════════════
    settings_map = [
        {'user': alex,  'theme': 'dark',  'reminder': '07:00', 'tz': 'America/New_York'},
        {'user': sara,  'theme': 'light', 'reminder': '08:30', 'tz': 'Europe/London'},
        {'user': admin, 'theme': 'dark',  'reminder': '09:00', 'tz': 'UTC'},
    ]
    from app.models.extras import UserSettings
    for s in settings_map:
        if not UserSettings.query.filter_by(user_id=s['user'].id).first():
            db.session.add(UserSettings(
                user_id=s['user'].id, theme=s['theme'],
                daily_reminder=True, reminder_time=s['reminder'],
                email_notifications=True, timezone=s['tz'],
                show_xp_bar=True, public_profile=False,
                pomodoro_work_mins=25, pomodoro_break_mins=5, pomodoro_long_break=15,
            ))
    db.session.commit()
    print('✔ User settings (3)')

    # ═══════════════════════════════════════════════════════════════════════
    # 18. NOTIFICATIONS
    # ═══════════════════════════════════════════════════════════════════════
    notifs = [
        {'user': alex, 'msg': 'You earned the "Week Warrior" badge! Keep your streak alive.',        'icon': 'fa-trophy',  'link': '/badges',      'read': False},
        {'user': alex, 'msg': 'Your Morning Run plant has reached the Flowering Plant stage!',       'icon': 'fa-seedling','link': '/garden',      'read': False},
        {'user': alex, 'msg': 'You have a new challenge available: 30-Day Morning Routine.',         'icon': 'fa-flag',    'link': '/challenges',  'read': True},
        {'user': alex, 'msg': 'Level up! You are now an Achiever with 580 XP.',                      'icon': 'fa-crown',   'link': '/profile',     'read': True},
        {'user': sara, 'msg': 'Congratulations! You completed the 7-Day Hydration Challenge.',       'icon': 'fa-trophy',  'link': '/challenges',  'read': False},
        {'user': sara, 'msg': 'Your Gratitude Journal plant sprouted. Keep logging daily!',          'icon': 'fa-seedling','link': '/garden',      'read': False},
        {'user': sara, 'msg': 'You earned the "First Step" badge for completing your first habit.',  'icon': 'fa-award',   'link': '/badges',      'read': True},
    ]
    from app.models.system import Notification
    for nd in notifs:
        if not Notification.query.filter_by(user_id=nd['user'].id, message=nd['msg']).first():
            db.session.add(Notification(
                user_id=nd['user'].id, message=nd['msg'],
                icon=nd['icon'], link=nd['link'], is_read=nd['read'],
            ))
    db.session.commit()
    print('✔ Notifications (7)')

    # ═══════════════════════════════════════════════════════════════════════
    # 19. FOCUS SESSIONS (Pomodoro)
    # ═══════════════════════════════════════════════════════════════════════
    alex_plan = Habit.query.filter_by(user_id=alex.id, title='Plan Next Day Tasks').first()
    sara_yoga_h = Habit.query.filter_by(user_id=sara.id, title='Morning Yoga').first()
    focus_sessions = [
        {'user': alex, 'habit': alex_plan,   'work_mins': 25, 'sessions': 2, 'note': 'Deep work on quarterly goals',  'days': 0},
        {'user': alex, 'habit': alex_plan,   'work_mins': 25, 'sessions': 3, 'note': 'Project planning session',      'days': 1},
        {'user': alex, 'habit': alex_plan,   'work_mins': 50, 'sessions': 2, 'note': 'Report writing',                'days': 2},
        {'user': sara, 'habit': sara_yoga_h, 'work_mins': 25, 'sessions': 1, 'note': 'Spanish study session',         'days': 0},
        {'user': sara, 'habit': sara_yoga_h, 'work_mins': 25, 'sessions': 2, 'note': 'Book chapter summary',          'days': 1},
    ]
    for fd in focus_sessions:
        started = datetime.utcnow() - timedelta(days=fd['days'], hours=2)
        ended   = started + timedelta(minutes=fd['work_mins'] * fd['sessions'])
        if fd['habit']:
            db.session.add(FocusSession(
                user_id=fd['user'].id, habit_id=fd['habit'].id,
                work_minutes=fd['work_mins'], sessions_done=fd['sessions'],
                note=fd['note'], started_at=started, ended_at=ended,
            ))
    db.session.commit()
    print('✔ Focus / Pomodoro sessions (5)')

    # ═══════════════════════════════════════════════════════════════════════
    # 20. USER REWARDS (redemptions)
    # ═══════════════════════════════════════════════════════════════════════
    coffee = Reward.query.filter_by(name='Coffee Shop Voucher').first()
    theme  = Reward.query.filter_by(name='Premium Theme Unlock').first()
    tree   = Reward.query.filter_by(name='Plant a Tree').first()

    if coffee and not UserReward.query.filter_by(user_id=alex.id, reward_id=coffee.id).first():
        db.session.add(UserReward(user_id=alex.id, reward_id=coffee.id, xp_spent=coffee.xp_cost))
    if theme and not UserReward.query.filter_by(user_id=alex.id, reward_id=theme.id).first():
        db.session.add(UserReward(user_id=alex.id, reward_id=theme.id,  xp_spent=theme.xp_cost))
    if tree and not UserReward.query.filter_by(user_id=sara.id, reward_id=tree.id).first():
        db.session.add(UserReward(user_id=sara.id, reward_id=tree.id,   xp_spent=tree.xp_cost))
    db.session.commit()
    print('✔ Reward redemptions (3)')

    # ═══════════════════════════════════════════════════════════════════════
    # FINAL SUMMARY
    # ═══════════════════════════════════════════════════════════════════════
    print()
    print('=' * 60)
    print('  HABITHERO DATABASE — FULL SEED COMPLETE')
    print('=' * 60)

    rows = [
        ('levels',          Level.query.count()),
        ('badges',          Badge.query.count()),
        ('habit_categories',HabitCategory.query.count()),
        ('habit_templates', HabitTemplate.query.count()),
        ('rewards',         Reward.query.count()),
        ('challenges',      Challenge.query.count()),
        ('users',           User.query.count()),
        ('habits',          Habit.query.count()),
        ('habit_logs',      HabitLog.query.count()),
        ('garden_plants',   GardenPlant.query.count()),
        ('xp_logs',         XPLog.query.count()),
        ('user_badges',     UserBadge.query.count()),
        ('user_challenges', UserChallenge.query.count()),
        ('journal_entries', JournalEntry.query.count()),
        ('mood_entries',    MoodEntry.query.count()),
        ('user_settings',   UserSettings.query.count()),
        ('notifications',   Notification.query.count()),
        ('focus_sessions',  FocusSession.query.count()),
        ('user_rewards',    UserReward.query.count()),
        ('site_settings',   SiteSetting.query.count()),
    ]
    for table, count in rows:
        print(f'  {table:<25} {count:>4} rows')
    print('=' * 60)
    print()
    print('  LOGIN CREDENTIALS')
    print('-' * 60)
    print('  Username: alex_habits   Password: Alex@1234   (user)')
    print('  Username: sara_grows    Password: Sara@5678   (user)')
    print('  Username: admin         Password: Admin@9999  (admin)')
    print('=' * 60)
