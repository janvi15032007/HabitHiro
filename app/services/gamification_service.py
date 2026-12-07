from app import db
from app.models.gamification import Level, Badge, UserBadge, XPLog
from app.models.system import Notification
from datetime import datetime, date, timedelta


def award_xp(user, amount, reason=''):
    """Award XP to a user, log it, and check for level-up."""
    user.xp += amount

    # Log XP
    xp_log = XPLog(user_id=user.id, amount=amount, reason=reason)
    db.session.add(xp_log)

    # Check level-up
    new_level = Level.query.filter(
        Level.is_active == True,
        Level.min_xp <= user.xp,
        Level.max_xp >= user.xp
    ).first()

    leveled_up = False
    if new_level and new_level.id != user.level_id:
        user.level_id = new_level.id
        leveled_up = True
        notif = Notification(
            user_id=user.id,
            message=f'Congratulations! You reached Level {new_level.name}!',
            icon='fa-trophy'
        )
        db.session.add(notif)

    db.session.commit()
    return leveled_up


def update_streak(user):
    """Recalculate the user's current streak based on daily habit completions."""
    from app.models.habit import HabitLog
    today = date.today()

    # Get distinct days the user completed at least one habit (most recent first)
    days = db.session.query(
        db.func.date(HabitLog.completed_at)
    ).filter_by(user_id=user.id).distinct().order_by(
        db.func.date(HabitLog.completed_at).desc()
    ).all()

    cleaned_days = []
    for d in days:
        val = d[0]
        if isinstance(val, str):
            try:
                val = datetime.strptime(val[:10], '%Y-%m-%d').date()
            except Exception:
                continue
        elif isinstance(val, datetime):
            val = val.date()
        cleaned_days.append(val)

    if not cleaned_days:
        user.current_streak = 0
        db.session.commit()
        return

    streak = 0
    expected = today
    for d in cleaned_days:
        if d == expected:
            streak += 1
            expected = expected - timedelta(days=1)
        else:
            break

    user.current_streak = streak
    if streak > user.longest_streak:
        user.longest_streak = streak

    db.session.commit()


def check_and_award_badges(user):
    """Check all badge conditions and award any newly earned badges."""
    all_badges = Badge.query.filter_by(is_active=True).all()
    earned_ids = {ub.badge_id for ub in user.badges.all()}

    newly_earned = []
    for badge in all_badges:
        if badge.id in earned_ids:
            continue

        awarded = False
        if badge.condition_type == 'streak' and user.current_streak >= badge.condition_value:
            awarded = True
        elif badge.condition_type == 'xp' and user.xp >= badge.condition_value:
            awarded = True
        elif badge.condition_type == 'level' and user.level_id and user.level_id >= badge.condition_value:
            awarded = True
        elif badge.condition_type == 'completions':
            from app.models.habit import HabitLog
            count = HabitLog.query.filter_by(user_id=user.id).count()
            if count >= badge.condition_value:
                awarded = True

        if awarded:
            user_badge = UserBadge(user_id=user.id, badge_id=badge.id)
            db.session.add(user_badge)
            notif = Notification(
                user_id=user.id,
                message=f'You earned the "{badge.name}" badge!',
                icon='fa-award'
            )
            db.session.add(notif)
            newly_earned.append(badge)

    if newly_earned:
        db.session.commit()

    return newly_earned
