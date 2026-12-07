"""
Add 40 more habit templates to the library (habit_templates table).
Safe to re-run — skips any template whose title already exists.
"""

from app import create_app, db
from app.models.extras import HabitTemplate

app = create_app('development')

with app.app_context():

    new_templates = [
        # ── Health & Fitness ──────────────────────────────────────────────
        {'title': 'Jump Rope 10 Minutes',       'description': 'Skip rope for 10 minutes to improve coordination and burn calories.',          'category': 'Health & Fitness', 'icon': 'fa-circle-nodes',      'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'cardio,jump,fitness',         'is_featured': False},
        {'title': 'Swim 20 Laps',               'description': 'Swim 20 laps in a pool for full-body low-impact exercise.',                    'category': 'Health & Fitness', 'icon': 'fa-person-swimming',   'color': '#ef4444', 'frequency': 'weekly',   'xp_reward': 30, 'difficulty': 'hard',   'tags': 'swim,cardio,fitness',         'is_featured': False},
        {'title': '7-Minute Workout',           'description': 'Complete a science-backed 7-minute full-body circuit every morning.',          'category': 'Health & Fitness', 'icon': 'fa-stopwatch-20',      'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'workout,bodyweight,morning',  'is_featured': True},
        {'title': 'Cycling Session',            'description': 'Ride a bike (indoor or outdoor) for at least 20 minutes.',                    'category': 'Health & Fitness', 'icon': 'fa-bicycle',           'color': '#ef4444', 'frequency': 'weekdays', 'xp_reward': 20, 'difficulty': 'medium', 'tags': 'cycling,cardio,outdoor',      'is_featured': False},
        {'title': 'Track Weight Weekly',        'description': 'Weigh yourself every Monday morning and log the result.',                     'category': 'Health & Fitness', 'icon': 'fa-weight-scale',      'color': '#ef4444', 'frequency': 'weekly',   'xp_reward': 10, 'difficulty': 'easy',   'tags': 'weight,tracking,health',      'is_featured': False},
        {'title': 'Take Vitamins Daily',        'description': 'Take your daily vitamins or supplements with breakfast.',                      'category': 'Health & Fitness', 'icon': 'fa-capsules',          'color': '#ef4444', 'frequency': 'daily',    'xp_reward': 5,  'difficulty': 'easy',   'tags': 'vitamins,health,supplements', 'is_featured': False},

        # ── Mindfulness ───────────────────────────────────────────────────
        {'title': 'Evening Reflection',         'description': 'Spend 5 minutes before bed reflecting on what went well today.',              'category': 'Mindfulness',      'icon': 'fa-moon',              'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'reflection,evening,mindset',  'is_featured': False},
        {'title': 'Body Scan Meditation',       'description': 'Do a 15-minute body scan to release tension and improve body awareness.',     'category': 'Mindfulness',      'icon': 'fa-heart-pulse',       'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'meditation,bodycan,calm',     'is_featured': False},
        {'title': 'Affirmations Practice',      'description': 'Read or write 5 positive affirmations aloud each morning.',                   'category': 'Mindfulness',      'icon': 'fa-comment-dots',      'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'affirmations,positivity,am',  'is_featured': True},
        {'title': 'Mindful Eating',             'description': 'Eat one meal per day without screens or distractions, chewing slowly.',       'category': 'Mindfulness',      'icon': 'fa-utensils',          'color': '#8b5cf6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'medium', 'tags': 'mindful,eating,nutrition',    'is_featured': False},
        {'title': 'Nature Walk',                'description': 'Take a 20-minute walk in a park or nature setting without headphones.',       'category': 'Mindfulness',      'icon': 'fa-tree',              'color': '#8b5cf6', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'easy',   'tags': 'nature,walk,calm',            'is_featured': False},

        # ── Learning ──────────────────────────────────────────────────────
        {'title': 'Watch a TED Talk',           'description': 'Watch one TED Talk and write a one-sentence takeaway.',                        'category': 'Learning',         'icon': 'fa-video',             'color': '#3b82f6', 'frequency': 'weekly',   'xp_reward': 15, 'difficulty': 'easy',   'tags': 'tedtalk,learning,ideas',      'is_featured': False},
        {'title': 'Practice Touch Typing',      'description': 'Spend 15 minutes on a typing speed website to build accuracy.',               'category': 'Learning',         'icon': 'fa-keyboard',          'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'typing,skill,productivity',   'is_featured': False},
        {'title': 'Study Flashcards',           'description': 'Review 20 flashcards (Anki or physical) on any subject.',                     'category': 'Learning',         'icon': 'fa-rectangle-list',    'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'flashcards,memory,study',     'is_featured': False},
        {'title': 'Listen to a Podcast',        'description': 'Listen to one educational or industry podcast episode.',                      'category': 'Learning',         'icon': 'fa-podcast',           'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'podcast,learning,audio',      'is_featured': True},
        {'title': 'Summarise What You Learned', 'description': 'Write a 3-sentence summary of the most important thing you learned today.',   'category': 'Learning',         'icon': 'fa-pen-to-square',     'color': '#3b82f6', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'summary,reflection,learning', 'is_featured': False},

        # ── Productivity ──────────────────────────────────────────────────
        {'title': 'Deep Work Block',            'description': 'Block 90 minutes every morning for deep, uninterrupted work.',                'category': 'Productivity',     'icon': 'fa-lock',              'color': '#f59e0b', 'frequency': 'weekdays', 'xp_reward': 25, 'difficulty': 'hard',   'tags': 'deepwork,focus,morning',      'is_featured': True},
        {'title': 'Clear Desktop/Downloads',    'description': 'Delete or organise files on your desktop and downloads folder.',              'category': 'Productivity',     'icon': 'fa-folder-open',       'color': '#f59e0b', 'frequency': 'weekly',   'xp_reward': 10, 'difficulty': 'easy',   'tags': 'organisation,files,clean',    'is_featured': False},
        {'title': '2-Minute Rule',              'description': 'If a task takes less than 2 minutes, do it immediately — don\'t defer.',     'category': 'Productivity',     'icon': 'fa-bolt',              'color': '#f59e0b', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'gtd,tasks,productivity',      'is_featured': False},
        {'title': 'Evening Shutdown Ritual',    'description': 'Close all tabs, review tomorrow\'s tasks, and log off work at a fixed time.','category': 'Productivity',     'icon': 'fa-power-off',         'color': '#f59e0b', 'frequency': 'weekdays', 'xp_reward': 15, 'difficulty': 'medium', 'tags': 'shutdown,work,routine',       'is_featured': False},
        {'title': 'Single-Tab Focus',           'description': 'Work with only one browser tab open during focus blocks.',                    'category': 'Productivity',     'icon': 'fa-window-minimize',   'color': '#f59e0b', 'frequency': 'weekdays', 'xp_reward': 10, 'difficulty': 'medium', 'tags': 'focus,browser,distraction',   'is_featured': False},

        # ── Nutrition ─────────────────────────────────────────────────────
        {'title': 'Eat 5 Fruits & Vegetables',  'description': 'Consume at least 5 portions of fruit or vegetables throughout the day.',     'category': 'Nutrition',        'icon': 'fa-carrot',            'color': '#f97316', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'medium', 'tags': 'vegetables,fruit,health',     'is_featured': True},
        {'title': 'Avoid Added Sugar',          'description': 'Eliminate all added sugar from meals and drinks today.',                      'category': 'Nutrition',        'icon': 'fa-candy-cane',        'color': '#f97316', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'hard',   'tags': 'sugar,diet,nutrition',        'is_featured': False},
        {'title': 'Intermittent Fasting',       'description': 'Follow a 16:8 intermittent fasting window (no eating 8pm–12pm).',           'category': 'Nutrition',        'icon': 'fa-clock',             'color': '#f97316', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'hard',   'tags': 'fasting,diet,nutrition',      'is_featured': False},
        {'title': 'Cook at Home',               'description': 'Prepare and eat at least one home-cooked meal today.',                       'category': 'Nutrition',        'icon': 'fa-kitchen-set',       'color': '#f97316', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'cooking,homemade,nutrition',  'is_featured': False},

        # ── Sleep ─────────────────────────────────────────────────────────
        {'title': 'Consistent Wake Time',       'description': 'Wake up at the same time every day — even weekends.',                        'category': 'Sleep',            'icon': 'fa-alarm-clock',       'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'hard',   'tags': 'wakeup,sleep,routine',        'is_featured': True},
        {'title': 'No Caffeine After 2pm',      'description': 'Avoid all caffeinated drinks after 2:00 PM.',                               'category': 'Sleep',            'icon': 'fa-mug-saucer',        'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'medium', 'tags': 'caffeine,sleep,health',       'is_featured': False},
        {'title': 'Sleep Diary',                'description': 'Log your sleep time, quality and dreams each morning.',                      'category': 'Sleep',            'icon': 'fa-book',              'color': '#6366f1', 'frequency': 'daily',    'xp_reward': 5,  'difficulty': 'easy',   'tags': 'sleep,diary,tracking',        'is_featured': False},

        # ── Finance ───────────────────────────────────────────────────────
        {'title': 'No-Spend Day',               'description': 'Go through the whole day without spending any discretionary money.',         'category': 'Finance',          'icon': 'fa-hand-holding-dollar','color': '#14b8a6', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'medium', 'tags': 'nospend,savings,finance',     'is_featured': True},
        {'title': 'Check Net Worth',            'description': 'Update and review your total assets minus liabilities once a month.',        'category': 'Finance',          'icon': 'fa-chart-line',        'color': '#14b8a6', 'frequency': 'weekly',   'xp_reward': 15, 'difficulty': 'easy',   'tags': 'networth,finance,tracking',   'is_featured': False},
        {'title': 'Cancel Unused Subscriptions','description': 'Review subscriptions and cancel at least one you are not using.',           'category': 'Finance',          'icon': 'fa-scissors',          'color': '#14b8a6', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'easy',   'tags': 'subscriptions,budget,money',  'is_featured': False},

        # ── Creativity ────────────────────────────────────────────────────
        {'title': 'Photography Walk',           'description': 'Go for a walk with the goal of capturing 10 interesting photos.',           'category': 'Creativity',       'icon': 'fa-camera',            'color': '#ec4899', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'easy',   'tags': 'photography,creative,walk',   'is_featured': False},
        {'title': 'Bullet Journal Spread',      'description': 'Design and fill in a weekly bullet journal spread.',                        'category': 'Creativity',       'icon': 'fa-paintbrush',        'color': '#ec4899', 'frequency': 'weekly',   'xp_reward': 15, 'difficulty': 'easy',   'tags': 'bulletjournal,art,planning',  'is_featured': False},
        {'title': 'Cook a New Recipe',          'description': 'Find and cook a recipe you have never tried before.',                       'category': 'Creativity',       'icon': 'fa-bowl-food',         'color': '#ec4899', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'medium', 'tags': 'cooking,recipe,creative',     'is_featured': True},

        # ── Career ────────────────────────────────────────────────────────
        {'title': 'Work on Side Project',       'description': 'Spend at least 30 minutes on your personal or side project.',               'category': 'Career',           'icon': 'fa-laptop-code',       'color': '#0ea5e9', 'frequency': 'daily',    'xp_reward': 20, 'difficulty': 'medium', 'tags': 'sideproject,career,coding',   'is_featured': True},
        {'title': 'Public Speaking Practice',   'description': 'Record yourself speaking for 2 minutes on any topic and review it.',       'category': 'Career',           'icon': 'fa-microphone',        'color': '#0ea5e9', 'frequency': 'weekly',   'xp_reward': 20, 'difficulty': 'hard',   'tags': 'speaking,confidence,career',  'is_featured': False},
        {'title': 'Industry News Read',         'description': 'Read one article about trends in your professional field.',                 'category': 'Career',           'icon': 'fa-newspaper',         'color': '#0ea5e9', 'frequency': 'weekdays', 'xp_reward': 10, 'difficulty': 'easy',   'tags': 'news,industry,career',        'is_featured': False},

        # ── Environment ───────────────────────────────────────────────────
        {'title': 'Carry a Reusable Bag',       'description': 'Use only reusable bags for all shopping trips today.',                      'category': 'Environment',      'icon': 'fa-bag-shopping',      'color': '#16a34a', 'frequency': 'daily',    'xp_reward': 5,  'difficulty': 'easy',   'tags': 'eco,bag,green',               'is_featured': False},
        {'title': 'Reduce Screen Brightness',   'description': 'Keep all device brightness below 50% to save energy.',                     'category': 'Environment',      'icon': 'fa-sun',               'color': '#16a34a', 'frequency': 'daily',    'xp_reward': 5,  'difficulty': 'easy',   'tags': 'energy,eco,screen',           'is_featured': False},
        {'title': 'Compost Food Scraps',        'description': 'Collect kitchen scraps and add them to a compost bin.',                    'category': 'Environment',      'icon': 'fa-seedling',          'color': '#16a34a', 'frequency': 'daily',    'xp_reward': 10, 'difficulty': 'easy',   'tags': 'compost,eco,garden',          'is_featured': False},

        # ── Relationships ─────────────────────────────────────────────────
        {'title': 'Write a Thank-You Note',     'description': 'Write a short handwritten or digital thank-you note to someone.',          'category': 'Relationships',    'icon': 'fa-envelope-open-text', 'color': '#e11d48', 'frequency': 'weekly',   'xp_reward': 15, 'difficulty': 'easy',   'tags': 'thankyou,kindness,social',    'is_featured': False},
        {'title': 'Quality Time With Family',   'description': 'Spend 30 minutes of fully present, screen-free time with family.',        'category': 'Relationships',    'icon': 'fa-house-chimney-user', 'color': '#e11d48', 'frequency': 'daily',    'xp_reward': 15, 'difficulty': 'easy',   'tags': 'family,quality,present',      'is_featured': True},
        {'title': 'Check In With a Friend',     'description': 'Send a thoughtful message to a friend you have not spoken to recently.',  'category': 'Relationships',    'icon': 'fa-comments',          'color': '#e11d48', 'frequency': 'weekly',   'xp_reward': 10, 'difficulty': 'easy',   'tags': 'friend,checkin,social',       'is_featured': False},

        # ── Social ────────────────────────────────────────────────────────
        {'title': 'Mentor Someone',             'description': 'Share knowledge or guidance with a junior colleague or peer.',              'category': 'Social',           'icon': 'fa-chalkboard-user',   'color': '#22c55e', 'frequency': 'weekly',   'xp_reward': 25, 'difficulty': 'medium', 'tags': 'mentor,teach,social',         'is_featured': False},
        {'title': 'Attend a Networking Event',  'description': 'Attend an in-person or online networking or industry meetup.',             'category': 'Social',           'icon': 'fa-calendar-day',      'color': '#22c55e', 'frequency': 'weekly',   'xp_reward': 30, 'difficulty': 'hard',   'tags': 'networking,meetup,career',    'is_featured': False},
    ]

    added = 0
    skipped = 0
    for td in new_templates:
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
            added += 1
        else:
            skipped += 1
    db.session.commit()

    total = HabitTemplate.query.count()
    print(f'✔ Added {added} new templates ({skipped} skipped — already existed)')
    print(f'✔ Habit library now has {total} templates total')
