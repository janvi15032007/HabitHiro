from app import create_app, db
from app.models import User, Habit, HabitLog, Level, Badge, UserBadge, XPLog, GardenPlant, HabitRecovery
from app.models.habit import HabitCategory
from app.models.system import ContactMessage, SiteSetting, Notification
from app.models.user import PasswordReset

app = create_app('development')


with app.app_context():
    db.create_all()


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Habit': Habit,
        'HabitLog': HabitLog,
        'HabitCategory': HabitCategory,
        'Level': Level,
        'Badge': Badge,
        'UserBadge': UserBadge,
        'XPLog': XPLog,
        'ContactMessage': ContactMessage,
        'SiteSetting': SiteSetting,
        'Notification': Notification,
        'PasswordReset': PasswordReset,
        'GardenPlant': GardenPlant,
        'HabitRecovery': HabitRecovery,
    }


if __name__ == '__main__':
    app.run(debug=True)
