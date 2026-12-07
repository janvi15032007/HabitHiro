from app import db
from app.models.habit import Habit, HabitLog
from app.services.gamification_service import award_xp, update_streak, check_and_award_badges
from app.services.garden_service import advance_plant_growth
from app.utils.helpers import today_user
from datetime import date, timedelta
from sqlalchemy.exc import IntegrityError


def complete_habit(user, habit, target_date=None, note=''):
    """
    Mark a habit as completed for today (or target_date if provided).
    Validates scheduling rules.
    Returns (success: bool, message: str)
    """
    if habit.user_id != user.id:
        return False, 'You do not own this habit.'

    if not habit.is_active:
        return False, 'This habit is inactive.'

    today = today_user(user)
    completion_date = target_date or today

    # Cannot complete future dates
    if completion_date > today:
        return False, 'Cannot complete a habit for a future date.'

    # Validate the habit was scheduled on that date
    if not habit.is_scheduled_on(completion_date):
        return False, 'This habit was not scheduled on that date.'

    # Check duplicate
    already_done = HabitLog.query.filter_by(
        user_id=user.id,
        habit_id=habit.id,
        completed_at=completion_date
    ).first()

    if already_done:
        msg = 'Habit already completed today.' if completion_date == today else 'Habit already completed for that date.'
        return False, msg

    log = HabitLog(
        user_id=user.id,
        habit_id=habit.id,
        completed_at=completion_date,
        xp_earned=habit.xp_reward,
        notes=note or ''
    )
    db.session.add(log)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        msg = 'Habit already completed today.' if completion_date == today else 'Habit already completed for that date.'
        return False, msg

    # Award XP (awarded only once per habit completion)
    award_xp(user, habit.xp_reward, reason=f'Completed habit: {habit.title}')

    # Update streak
    update_streak(user)

    # Check badges
    check_and_award_badges(user)

    # Advance virtual garden plant growth
    stage_changed, old_stage, new_stage, plant = advance_plant_growth(user, habit)

    # Update challenge progress for any active user challenges linked to this habit
    _update_challenge_progress(user, habit)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        msg = 'Habit already completed today.' if completion_date == today else 'Habit already completed for that date.'
        return False, msg

    msg = f'+{habit.xp_reward} XP earned!'
    if stage_changed:
        msg += f' 🌱 Plant flourished into a {new_stage}!'
    else:
        msg += f' 🌱 Plant nurtured ({plant.growth_points} growth pts)!'

    return True, msg


def _update_challenge_progress(user, habit):
    """
    Recalculate progress on all active challenges linked to this habit.
    Uses the correct calculation method based on challenge_type and target_unit.
    Awards XP exactly once when target is reached (reward_claimed guard).
    """
    from app.models.extras import UserChallenge, Challenge
    from app.models.system import Notification

    participations = UserChallenge.query.filter_by(
        user_id=user.id,
        habit_id=habit.id,
        is_complete=False
    ).all()

    for uc in participations:
        ch = uc.challenge
        if not ch.is_active:
            continue

        # Choose the right counting method
        if ch.target_unit == 'weeks':
            new_progress = uc.calculate_weekly_progress()
        else:
            new_progress = uc.calculate_progress()

        uc.progress = new_progress

        # Check whether target has been reached — guard with reward_claimed
        if new_progress >= ch.target_count and not uc.is_complete:
            if not uc.reward_claimed:
                uc.is_complete     = True
                uc.completed_at    = __import__('datetime').datetime.utcnow()
                uc.reward_claimed  = True
                award_xp(user, ch.xp_reward,
                         reason=f'Completed challenge: {ch.title}')
                notif = Notification(
                    user_id=user.id,
                    message=(f'🏆 Challenge complete: "{ch.title}"! '
                             f'You earned {ch.xp_reward} XP!'),
                    icon='fa-trophy',
                    link='/user/challenges',
                )
                db.session.add(notif)


def get_daily_status(user, target_date=None):
    """
    Return a list of dicts for every active habit on the given date,
    with accurate status: completed / not_completed / pending / upcoming / not_scheduled
    """
    today = today_user(user)
    check_date = target_date or today
    habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    # Also include recently deactivated if they had logs (to show history)
    result = []
    completed_map = {
        log.habit_id: log
        for log in HabitLog.query.filter_by(
            user_id=user.id, completed_at=check_date
        ).all()
    }

    for habit in habits:
        status = habit.get_status_on(check_date, user=user)
        log = completed_map.get(habit.id)
        result.append({
            'habit': habit,
            'status': status,
            'log': log,
            'note': log.notes if log else '',
            'xp': log.xp_earned if log else 0,
        })

    return result


def get_calendar_events(user, year, month):
    """
    Return a dict keyed by date string (YYYY-MM-DD) with per-day habit events.
    Each entry is a list of dicts: {habit_id, title, status, note, xp}.
    """
    from calendar import monthrange
    from datetime import date as dt_date

    _, days_in_month = monthrange(year, month)
    month_start = dt_date(year, month, 1)
    month_end = dt_date(year, month, days_in_month)
    today = today_user(user)

    # Fetch all logs in this month for this user
    logs_in_month = HabitLog.query.filter(
        HabitLog.user_id == user.id,
        HabitLog.completed_at >= month_start,
        HabitLog.completed_at <= month_end
    ).all()
    log_map = {}  # (habit_id, date) -> HabitLog
    for log in logs_in_month:
        log_map[(log.habit_id, log.completed_at)] = log

    habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    # Also include inactive habits that had logs this month
    inactive_habit_ids = {log.habit_id for log in logs_in_month}
    if inactive_habit_ids:
        inactive_habits = Habit.query.filter(
            Habit.id.in_(inactive_habit_ids),
            Habit.is_active == False,
            Habit.user_id == user.id
        ).all()
        habits = habits + inactive_habits

    events = {}
    for day_num in range(1, days_in_month + 1):
        check_date = dt_date(year, month, day_num)
        date_str = str(check_date)
        day_events = []

        for habit in habits:
            log = log_map.get((habit.id, check_date))
            if log:
                status = 'completed'
            elif habit.is_active and habit.is_scheduled_on(check_date):
                if check_date < today:
                    status = 'not_completed'
                elif check_date == today:
                    status = 'pending'
                else:
                    status = 'upcoming'
            else:
                # Not scheduled or inactive — only show if there's a log
                if log:
                    status = 'completed'
                else:
                    continue  # Skip unscheduled days silently

            day_events.append({
                'habit_id': habit.id,
                'title': habit.title,
                'status': status,
                'note': log.notes if log else '',
                'xp': log.xp_earned if log else 0,
                'log_id': log.id if log else None,
            })

        if day_events:
            events[date_str] = day_events

    return events


def get_weekly_progress(user):
    """
    Return a list of 7 dicts, one per day of current week.
    Each dict: { date, label, completed_count }
    """
    from app.utils.helpers import get_week_dates
    week_dates = get_week_dates()
    result = []
    for d in week_dates:
        count = HabitLog.query.filter_by(user_id=user.id, completed_at=d).count()
        result.append({
            'date': d,
            'label': d.strftime('%a'),
            'completed': count
        })
    return result


def get_completion_rate(user, days=30):
    """Return habit completion rate as a percentage over the last N days."""
    today = today_user(user)
    start = today - timedelta(days=days)

    active_habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    if not active_habits:
        return 0

    total_scheduled = 0
    total_completed = 0

    for habit in active_habits:
        for i in range(days):
            check_date = today - timedelta(days=i)
            if habit.is_scheduled_on(check_date):
                total_scheduled += 1
                if HabitLog.query.filter_by(
                    user_id=user.id,
                    habit_id=habit.id,
                    completed_at=check_date
                ).first():
                    total_completed += 1

    return round((total_completed / total_scheduled) * 100, 1) if total_scheduled > 0 else 0


def get_habit_analysis(user, habit, start_date=None, end_date=None, period=None):
    """
    Calculate comprehensive date-based analytics for a specific habit and user.
    Respects habit schedule, start_date, end_date, weekdays, and user timezone (fallback Asia/Kolkata).
    """
    from datetime import datetime, timedelta
    from app.utils.helpers import today_user

    today = today_user(user)

    # Effective habit boundaries
    effective_start = habit.start_date or (habit.created_at.date() if habit.created_at else today)
    effective_end = habit.end_date or today

    # Determine start and end date of analysis window
    if start_date and end_date:
        resolved_period = 'custom'
        if isinstance(start_date, str):
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
            except ValueError:
                start = effective_start
        else:
            start = start_date

        if isinstance(end_date, str):
            try:
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
            except ValueError:
                end = effective_end
        else:
            end = end_date

        # Validation: end date must not be earlier than start date
        if end < start:
            start, end = end, start
    elif period == '7':
        resolved_period = '7'
        end = min(today, habit.end_date) if habit.end_date and habit.end_date < today else today
        start = end - timedelta(days=6)
    elif period == '30':
        resolved_period = '30'
        end = min(today, habit.end_date) if habit.end_date and habit.end_date < today else today
        start = end - timedelta(days=29)
    elif period == 'all' or (not period and habit.end_date):
        resolved_period = 'all'
        start = effective_start
        end = habit.end_date if habit.end_date and habit.end_date > today else today
    else:
        resolved_period = '30'
        end = min(today, habit.end_date) if habit.end_date and habit.end_date < today else today
        start = end - timedelta(days=29)

    # Scheduled dates in the selected range
    scheduled_dates = habit.get_scheduled_dates(start, end)

    # Fetch logs for this habit and user
    all_logs = HabitLog.query.filter_by(
        user_id=user.id,
        habit_id=habit.id
    ).all()
    completed_map = {log.completed_at: log for log in all_logs}

    # Day-by-day items in selected window
    day_by_day = []
    for d in scheduled_dates:
        log = completed_map.get(d)
        if log:
            status = 'completed'
            status_label = 'Completed'
        elif d > today:
            status = 'upcoming'
            status_label = 'Upcoming'
        elif d == today:
            status = 'pending'
            status_label = 'Pending (Today)'
        else:
            status = 'not_completed'
            status_label = 'Missed'

        day_by_day.append({
            'date': d.isoformat(),
            'formatted_date': d.strftime('%b %d, %Y'),
            'short_date': d.strftime('%b %d'),
            'day_of_week': d.strftime('%A'),
            'status': status,
            'status_label': status_label,
            'is_completed': status == 'completed',
            'is_missed': status == 'not_completed',
            'is_pending': status == 'pending',
            'is_upcoming': status == 'upcoming',
            'note': log.notes if log and log.notes else '',
            'xp': log.xp_earned if log and log.xp_earned else 0,
            'is_past_or_today': d <= today
        })

    # Stats calculation
    total_scheduled = len(scheduled_dates)
    completed_days = sum(1 for item in day_by_day if item['status'] == 'completed')
    missed_days = sum(1 for item in day_by_day if item['status'] == 'not_completed')
    upcoming_days = sum(1 for item in day_by_day if item['status'] == 'upcoming')
    pending_days = sum(1 for item in day_by_day if item['status'] == 'pending')

    # Eligible scheduled days = dates <= today
    eligible_days = sum(1 for item in day_by_day if item['is_past_or_today'])
    completion_rate = round((completed_days / eligible_days) * 100, 1) if eligible_days > 0 else 0.0

    # Habit-specific streaks across entire timeline up to today
    all_past_scheduled = habit.get_scheduled_dates(effective_start, today)
    current_streak = 0
    best_streak = 0

    # Current streak calculation
    if all_past_scheduled:
        last_d = all_past_scheduled[-1]
        start_idx = len(all_past_scheduled) - 1

        # If today is scheduled and not completed, today is still pending, so don't break streak if previous scheduled day was done
        if last_d == today and today not in completed_map:
            start_idx -= 1

        while start_idx >= 0:
            chk = all_past_scheduled[start_idx]
            if chk in completed_map:
                current_streak += 1
                start_idx -= 1
            else:
                break

    # Best streak calculation
    running_streak = 0
    for d in all_past_scheduled:
        if d in completed_map:
            running_streak += 1
            if running_streak > best_streak:
                best_streak = running_streak
        else:
            if d < today:
                running_streak = 0
    best_streak = max(best_streak, running_streak)

    # Remaining days before habit due date
    if habit.end_date:
        rem_start = today if (habit.is_scheduled_on(today) and today not in completed_map) else (today + timedelta(days=1))
        if rem_start <= habit.end_date:
            remaining_dates = habit.get_scheduled_dates(rem_start, habit.end_date)
            remaining_days = len(remaining_dates)
        else:
            remaining_days = 0
        remaining_label = f"{remaining_days} days"
    else:
        remaining_days = None
        remaining_label = "Ongoing"

    # Completion trend (compare against previous period of same duration)
    range_length = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=range_length - 1)
    prev_start = max(prev_start, effective_start)

    prev_rate = None
    prev_eligible = 0
    if prev_start <= prev_end:
        prev_scheduled = habit.get_scheduled_dates(prev_start, min(prev_end, today))
        prev_eligible = len([d for d in prev_scheduled if d <= today])
        prev_completed = sum(1 for d in prev_scheduled if d in completed_map)
        if prev_eligible > 0:
            prev_rate = round((prev_completed / prev_eligible) * 100, 1)

    if prev_rate is not None and prev_eligible >= 2:
        rate_diff = round(completion_rate - prev_rate, 1)
        if rate_diff > 0:
            trend_status = 'improving'
            trend_badge = f"+{rate_diff}%"
            trend_text = f"Improved by {rate_diff} percentage points compared with the previous period ({prev_rate}%)."
            trend_icon = "fa-arrow-trend-up"
            trend_color = "#10b981"
        elif rate_diff < 0:
            trend_status = 'declining'
            trend_badge = f"{rate_diff}%"
            trend_text = f"Declined by {abs(rate_diff)} percentage points compared with the previous period ({prev_rate}%)."
            trend_icon = "fa-arrow-trend-down"
            trend_color = "#ef4444"
        else:
            trend_status = 'stable'
            trend_badge = "0%"
            trend_text = f"Completion rate remained stable at {completion_rate}%."
            trend_icon = "fa-arrows-left-right"
            trend_color = "#6366f1"
    else:
        trend_status = 'insufficient'
        trend_badge = "N/A"
        trend_text = "Insufficient prior period data for comparison."
        trend_icon = "fa-circle-info"
        trend_color = "#94a3b8"
        rate_diff = 0

    # Weekly Performance Chart Data (Group by week within range)
    weeks_dict = {}
    for d in scheduled_dates:
        iso_year, iso_week, _ = d.isocalendar()
        key = (iso_year, iso_week)
        if key not in weeks_dict:
            monday = d - timedelta(days=d.weekday())
            sunday = monday + timedelta(days=6)
            weeks_dict[key] = {
                'label': f"{monday.strftime('%b %d')} - {sunday.strftime('%b %d')}",
                'scheduled': 0,
                'completed': 0
            }
        weeks_dict[key]['scheduled'] += 1
        if d in completed_map:
            weeks_dict[key]['completed'] += 1

    weekly_chart = {
        'labels': [w['label'] for w in weeks_dict.values()],
        'scheduled': [w['scheduled'] for w in weeks_dict.values()],
        'completed': [w['completed'] for w in weeks_dict.values()]
    }

    # Daily Progress Chart Data
    daily_chart = {
        'labels': [d.strftime('%b %d') for d in scheduled_dates],
        'completed': [1 if d in completed_map else 0 for d in scheduled_dates],
        'xp': [completed_map[d].xp_earned if d in completed_map else 0 for d in scheduled_dates],
        'status': [item['status_label'] for item in day_by_day]
    }

    # Completion Overview Doughnut Data
    doughnut_labels = ['Completed', 'Missed', 'Upcoming']
    doughnut_data = [completed_days, missed_days, upcoming_days]
    doughnut_colors = ['#10b981', '#ef4444', '#94a3b8']
    if pending_days > 0:
        doughnut_labels.append('Pending')
        doughnut_data.append(pending_days)
        doughnut_colors.append('#f59e0b')

    doughnut_chart = {
        'labels': doughnut_labels,
        'data': doughnut_data,
        'colors': doughnut_colors
    }

    # Actionable Insights List
    insights = []
    if eligible_days > 0:
        insights.append({
            'icon': 'fa-circle-check',
            'color': '#10b981' if completion_rate >= 70 else ('#f59e0b' if completion_rate >= 40 else '#ef4444'),
            'title': 'Completion Rate',
            'text': f"You completed {completed_days} out of {eligible_days} eligible scheduled days ({completion_rate}%)."
        })
    elif total_scheduled > 0:
        insights.append({
            'icon': 'fa-calendar',
            'color': '#6366f1',
            'title': 'Scheduled Ahead',
            'text': f"All {total_scheduled} scheduled day(s) in this selected period are in the future."
        })
    else:
        insights.append({
            'icon': 'fa-calendar-xmark',
            'color': '#94a3b8',
            'title': 'No Scheduled Days',
            'text': "No scheduled days were found for this habit within the selected date range."
        })

    if trend_status != 'insufficient':
        insights.append({
            'icon': trend_icon,
            'color': trend_color,
            'title': f'Progress Trend ({trend_status.capitalize()})',
            'text': trend_text
        })
    else:
        insights.append({
            'icon': 'fa-chart-line',
            'color': '#64748b',
            'title': 'Trend Comparison',
            'text': 'Complete more scheduled days across multiple periods to unlock comparative trend insights.'
        })

    if current_streak >= 2:
        insights.append({
            'icon': 'fa-fire',
            'color': '#ef4444',
            'title': 'Current Streak',
            'text': f"You have completed this habit for {current_streak} consecutive scheduled day{'s' if current_streak != 1 else ''}!"
        })
    elif best_streak >= 3:
        insights.append({
            'icon': 'fa-trophy',
            'color': '#f59e0b',
            'title': 'Best Streak',
            'text': f"Your best streak for this habit is {best_streak} consecutive scheduled days."
        })
    else:
        insights.append({
            'icon': 'fa-bolt',
            'color': '#6366f1',
            'title': 'Streak Momentum',
            'text': "Consistent completion builds streak momentum and earns bonus XP."
        })

    if habit.end_date and today <= habit.end_date:
        insights.append({
            'icon': 'fa-hourglass-half',
            'color': '#0ea5e9',
            'title': 'Target Due Date',
            'text': f"{remaining_label} remaining before the target due date ({habit.end_date.strftime('%b %d, %Y')})."
        })
    elif missed_days > 0:
        insights.append({
            'icon': 'fa-heart-pulse',
            'color': '#f59e0b',
            'title': 'Missed Days',
            'text': f"{missed_days} scheduled day(s) were missed in this period. It's okay to miss a day — consistency returns with action!"
        })
    elif completed_days > 0 and missed_days == 0 and eligible_days > 0:
        insights.append({
            'icon': 'fa-award',
            'color': '#10b981',
            'title': 'Perfect Record',
            'text': "Flawless performance! 100% completion with zero missed scheduled dates in this range."
        })

    return {
        'habit_id': habit.id,
        'habit_title': habit.title,
        'start_date': start.isoformat(),
        'end_date': end.isoformat(),
        'period': resolved_period,
        'today': today.isoformat(),
        'total_scheduled': total_scheduled,
        'completed_days': completed_days,
        'missed_days': missed_days,
        'upcoming_days': upcoming_days,
        'pending_days': pending_days,
        'eligible_days': eligible_days,
        'completion_rate': completion_rate,
        'current_streak': current_streak,
        'best_streak': best_streak,
        'remaining_days': remaining_days,
        'remaining_label': remaining_label,
        'has_due_date': bool(habit.end_date),
        'due_date': habit.end_date.isoformat() if habit.end_date else None,
        'due_date_formatted': habit.end_date.strftime('%b %d, %Y') if habit.end_date else 'Ongoing',
        'trend_status': trend_status,
        'trend_badge': trend_badge,
        'trend_text': trend_text,
        'trend_diff': rate_diff,
        'trend_color': trend_color,
        'trend_icon': trend_icon,
        'prev_rate': prev_rate,
        'day_by_day': day_by_day,
        'day_by_day_reversed': list(reversed(day_by_day)),
        'charts': {
            'doughnut': doughnut_chart,
            'daily': daily_chart,
            'weekly': weekly_chart
        },
        'insights': insights
    }
