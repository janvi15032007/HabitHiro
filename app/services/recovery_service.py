import re
from app import db
from app.models.recovery import HabitRecovery
from app.models.habit import Habit, HabitLog
from app.models.system import Notification
from app.services.gamification_service import award_xp, update_streak, check_and_award_badges
from app.utils.helpers import today_user
from datetime import datetime, date, timedelta


# Compassionate encouragement phrases
EMPATHY_QUOTES = [
    "It's completely okay to miss a day. What matters is taking a gentle step forward today!",
    "Missing once is an accident; getting back up is a superpower. Let's restart with zero guilt.",
    "Perfection is never the goal—momentum is. A tiny 2-minute step is all you need right now.",
    "Small steps compound into massive change. Be kind to yourself and take one small breath.",
    "Your streak is a journey, not a fragile glass. Pick up right where you left off!"
]


def generate_micro_step(habit):
    """
    Intelligently generates a small, frictionless version of a missed habit.
    Breaks down intimidating goals into gentle 2-minute starter steps.
    """
    title_lower = habit.title.lower()

    # Numerical reductions (e.g., "10 pages", "1 hour", "30 mins", "1000 steps")
    # 1) Minutes:
    min_match = re.search(r'(\d+)\s*(min|mins|minute|minutes)', title_lower)
    if min_match:
        val = int(min_match.group(1))
        micro_val = max(2, min(5, val // 4))
        return {
            'action': f"Do just {micro_val} minutes of {habit.title}",
            'detail': f"Lower the bar to just {micro_val} minutes. Once you start, you can stop guilt-free or keep going if you feel energized."
        }

    # 2) Hours:
    hr_match = re.search(r'(\d+)\s*(hr|hrs|hour|hours)', title_lower)
    if hr_match:
        return {
            'action': f"Do a quick 5-minute starter session of {habit.title}",
            'detail': "Commit to only 5 minutes. The hardest part is simply showing up and opening the door."
        }

    # 3) Steps / reps:
    step_match = re.search(r'(\d+)\s*(k|kilo|thousand)?\s*(step|steps)', title_lower)
    if step_match:
        return {
            'action': "Take a 3-minute casual walk or 200 light steps",
            'detail': "Stand up, stretch your legs, and walk around your room or patio for just 3 minutes."
        }

    # Category and keyword-specific micro-steps:
    if any(k in title_lower for k in ['water', 'drink', 'hydrate', '1l', '2l']):
        return {
            'action': "Drink 1 refreshing glass of cool water right now",
            'detail': "Pour a fresh glass of water, drink mindfully, and celebrate your hydration restart."
        }

    if any(k in title_lower for k in ['read', 'book', 'study', 'chapter', 'pages']):
        return {
            'action': "Read just 1 or 2 pages of your book",
            'detail': "Open your book or article and read just one page. It takes less than 60 seconds."
        }

    if any(k in title_lower for k in ['walk', 'run', 'jog', 'gym', 'workout', 'exercise', 'pushup', 'squat']):
        return {
            'action': "Do a gentle 3-minute body stretch or 5 easy reps",
            'detail': "No gym clothes needed—just a quick stretch to get your circulation flowing."
        }

    if any(k in title_lower for k in ['meditat', 'breathe', 'mindful', 'calm', 'relax']):
        return {
            'action': "Take 3 slow deep breaths with your eyes closed",
            'detail': "Inhale deeply for 4 seconds, hold for 4, and exhale for 6. Feel your tension melt."
        }

    if any(k in title_lower for k in ['sugar', 'junk', 'diet', 'fast', 'eat', 'food']):
        return {
            'action': "Choose one healthy, vibrant snack or fruit today",
            'detail': "Enjoy an apple, a handful of almonds, or a cup of warm herbal tea."
        }

    if any(k in title_lower for k in ['sleep', 'bed', 'rest']):
        return {
            'action': "Put your phone away 5 minutes before bed tonight",
            'detail': "Give your eyes and nervous system 5 serene, screen-free minutes before sleep."
        }

    if any(k in title_lower for k in ['code', 'program', 'develop', 'write', 'work', 'project']):
        return {
            'action': f"Open your workspace and work on {habit.title} for 3 minutes",
            'detail': "Write just a single sentence, commit one line of code, or clean your desk."
        }

    # Universal default starter action:
    return {
        'action': f"Do a gentle 2-minute starter version of '{habit.title}'",
        'detail': "James Clear's Rule: Make the starter action so small it requires practically zero willpower."
    }


def detect_and_create_missed_habits(user):
    """
    Detects missed habits based on actual scheduling rules (start/end dates, weekdays)
    and actual completion records. Safely creates recovery suggestions.
    """
    today = today_user(user)
    active_habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    created_count = 0

    for habit in active_habits:
        # Check if habit has an active pending suggestion already
        existing_active = HabitRecovery.query.filter_by(
            user_id=user.id,
            habit_id=habit.id
        ).filter(HabitRecovery.status.in_(['suggested', 'in_progress'])).first()

        if existing_active:
            continue

        # Check yesterday and the day before yesterday
        for days_back in [1, 2, 3]:
            check_date = today - timedelta(days=days_back)

            # Only check if the habit was scheduled on that date (respects start/end/weekdays)
            if not habit.is_scheduled_on(check_date):
                continue

            # Was it completed on that date?
            completed = HabitLog.query.filter_by(
                user_id=user.id,
                habit_id=habit.id,
                completed_at=check_date
            ).first()

            if not completed:
                # Check if a recovery record already exists for this exact missed occurrence
                existing = HabitRecovery.query.filter_by(
                    user_id=user.id,
                    habit_id=habit.id,
                    missed_date=check_date
                ).first()

                if not existing:
                    micro = generate_micro_step(habit)
                    recovery = HabitRecovery(
                        user_id=user.id,
                        habit_id=habit.id,
                        missed_date=check_date,
                        suggested_action=micro['action'],
                        micro_steps_detail=micro['detail'],
                        status='suggested',
                        xp_reward=10
                    )
                    db.session.add(recovery)
                    created_count += 1
                    break  # Only create one recent suggestion per habit at a time

    if created_count > 0:
        db.session.commit()

    return created_count


def accept_recovery(recovery_id, user):
    """
    Accepts a suggested recovery micro-step.
    Sets status to 'in_progress'.
    Crucially: DOES NOT mark the original habit as completed.
    """
    recovery = HabitRecovery.query.filter_by(id=recovery_id, user_id=user.id).first()
    if not recovery:
        return False, "Recovery item not found or unauthorized."

    if recovery.status != 'suggested':
        return False, f"Cannot accept recovery in status '{recovery.status}'."

    recovery.status = 'in_progress'
    recovery.accepted_at = datetime.utcnow()
    db.session.commit()
    return True, "Recovery challenge accepted! Take your micro-step when ready."


def complete_recovery(recovery_id, user):
    """
    Marks the recovery micro-step as completed.
    Records completion, awards recovery XP, and preserves streaks.
    """
    recovery = HabitRecovery.query.filter_by(id=recovery_id, user_id=user.id).first()
    if not recovery:
        return False, "Recovery item not found or unauthorized."

    if recovery.status not in ('suggested', 'in_progress'):
        return False, f"Cannot complete recovery in status '{recovery.status}'."

    recovery.status = 'completed'
    recovery.completed_at = datetime.utcnow()

    # Award Recovery XP
    award_xp(
        user,
        recovery.xp_reward,
        reason=f"Completed Recovery Micro-step for '{recovery.habit.title}'"
    )

    # Re-evaluate streak safely according to existing streak rules
    update_streak(user)

    # Check badges
    check_and_award_badges(user)

    # Send encouraging notification
    notif = Notification(
        user_id=user.id,
        message=f"💚 Comeback Victory! You finished the recovery step for '{recovery.habit.title}' (+{recovery.xp_reward} XP).",
        icon='fa-heart-pulse'
    )
    db.session.add(notif)
    db.session.commit()

    return True, f"Awesome comeback! +{recovery.xp_reward} XP awarded for completing your recovery micro-step!"


def dismiss_recovery(recovery_id, user):
    """
    Allows user to dismiss a recovery suggestion without guilt or penalty.
    """
    recovery = HabitRecovery.query.filter_by(id=recovery_id, user_id=user.id).first()
    if not recovery:
        return False, "Recovery item not found or unauthorized."

    recovery.status = 'dismissed'
    recovery.dismissed_at = datetime.utcnow()
    db.session.commit()
    return True, "Recovery suggestion dismissed. Focus on what serves you best today!"


def get_recovery_stats(user):
    """
    Returns analytics and lists for the Recovery Mode interface.
    """
    # Trigger scan for any newly missed occurrences
    detect_and_create_missed_habits(user)

    all_user_recoveries = HabitRecovery.query.filter_by(user_id=user.id).all()

    suggested = [r for r in all_user_recoveries if r.status == 'suggested']
    in_progress = [r for r in all_user_recoveries if r.status == 'in_progress']
    completed = [r for r in all_user_recoveries if r.status == 'completed']
    dismissed = [r for r in all_user_recoveries if r.status == 'dismissed']

    total_recovered_xp = sum(r.xp_reward for r in completed)
    total_suggested_count = len(suggested) + len(in_progress)

    return {
        'suggested': suggested,
        'in_progress': in_progress,
        'completed': completed,
        'dismissed': dismissed,
        'total_recovered_count': len(completed),
        'total_recovered_xp': total_recovered_xp,
        'pending_count': len(suggested),
        'in_progress_count': len(in_progress),
        'active_total': total_suggested_count,
        'random_quote': EMPATHY_QUOTES[hash(str(user.id) + str(date.today())) % len(EMPATHY_QUOTES)]
    }
