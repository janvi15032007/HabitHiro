from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, jsonify, make_response)
from flask_login import login_required, current_user
from app import db
from app.models import User
from app.models.habit import Habit, HabitCategory, HabitLog
from app.models.gamification import Badge, UserBadge, XPLog, Level
from app.models.system import Notification, ContactMessage
from app.models.garden import GardenPlant
from app.models.recovery import HabitRecovery
from app.models.extras import (
    Challenge, UserChallenge, JournalEntry, MoodEntry,
    UserSettings, HabitTemplate, Reward, UserReward, FocusSession
)
from app.forms import (
    HabitForm, ProfileForm, ChangePasswordForm,
    JournalForm, MoodForm, UserSettingsForm,
    FocusSessionForm, ChallengeJoinForm, SupportForm
)
from app.services.habit_service import (
    complete_habit, get_weekly_progress, get_completion_rate,
    get_calendar_events, get_daily_status, get_habit_analysis
)
from app.services.gamification_service import award_xp, check_and_award_badges
from app.services.garden_service import get_garden_stats, sync_user_garden, advance_plant_growth
from app.services.recovery_service import (
    get_recovery_stats, accept_recovery, complete_recovery,
    dismiss_recovery, detect_and_create_missed_habits
)
from app.utils.helpers import save_avatar, today_user
from datetime import date, timedelta, datetime

user_bp = Blueprint('user', __name__, url_prefix='/user')


# ── helper ────────────────────────────────────────────────────────────────────
def _get_or_create_settings(user_id):
    s = UserSettings.query.filter_by(user_id=user_id).first()
    if not s:
        s = UserSettings(user_id=user_id)
        db.session.add(s)
        db.session.commit()
    return s


# ═══════════════════════════════════════════════════════════════════════════════
# 1. DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/dashboard')
@login_required
def dashboard():
    # Redirect new users to onboarding if not yet completed
    settings = _get_or_create_settings(current_user.id)
    if not settings.onboarding_completed:
        return redirect(url_for('user.onboarding_step1'))
    today = today_user(current_user)
    all_habits  = Habit.query.filter_by(user_id=current_user.id, is_active=True).all()
    # Only show habits scheduled for today on the dashboard
    habits      = [h for h in all_habits if h.is_scheduled_on(today)]
    today_logs  = HabitLog.query.filter_by(user_id=current_user.id, completed_at=today).all()
    completed_ids = {log.habit_id for log in today_logs}
    weekly      = get_weekly_progress(current_user)
    badges      = current_user.badges.order_by(UserBadge.earned_at.desc()).limit(6).all()
    recent_logs = HabitLog.query.filter_by(user_id=current_user.id)\
                    .order_by(HabitLog.created_at.desc()).limit(10).all()
    notifications = current_user.notifications.filter_by(is_read=False)\
                    .order_by(Notification.created_at.desc()).limit(5).all()
    completion_rate = get_completion_rate(current_user)
    hour        = datetime.now().hour

    # active challenges
    my_challenges = UserChallenge.query.filter_by(
        user_id=current_user.id, is_complete=False).limit(3).all()

    # today mood
    today_mood = MoodEntry.query.filter_by(
        user_id=current_user.id, entry_date=today).first()

    # garden summary & recovery status
    garden_stats = get_garden_stats(current_user)
    recovery_stats = get_recovery_stats(current_user)

    return render_template('user/dashboard.html',
        habits=habits, completed_ids=completed_ids, weekly=weekly,
        badges=badges, recent_logs=recent_logs, notifications=notifications,
        completion_rate=completion_rate, hour=hour,
        my_challenges=my_challenges, today_mood=today_mood,
        garden_stats=garden_stats, recovery_stats=recovery_stats,
        today=today)


# ═══════════════════════════════════════════════════════════════════════════════
# 2. MY HABITS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/habits')
@login_required
def habits():
    q               = request.args.get('q', '').strip()
    category_filter = request.args.get('category', type=int)
    freq_filter     = request.args.get('frequency', '').strip()
    status_filter   = request.args.get('status', 'all').strip().lower()
    date_filter_str = request.args.get('date', '').strip()

    today = today_user(current_user)
    target_date = None
    if date_filter_str:
        try:
            target_date = datetime.strptime(date_filter_str, '%Y-%m-%d').date()
        except ValueError:
            target_date = None
            date_filter_str = ''

    check_date = target_date or today

    # Habits query belonging to the logged-in user
    query = Habit.query.filter_by(user_id=current_user.id)
    if status_filter in ('active', 'completed', 'incomplete', 'missed'):
        query = query.filter_by(is_active=True)

    # Search filter (title and description)
    if q:
        query = query.filter(db.or_(Habit.title.ilike(f'%{q}%'), Habit.description.ilike(f'%{q}%')))
    # Category filter
    if category_filter:
        query = query.filter_by(category_id=category_filter)
    # Frequency filter
    if freq_filter in ('daily', 'weekly', 'weekdays'):
        query = query.filter_by(frequency=freq_filter)

    all_habits = query.order_by(Habit.created_at.desc()).all()

    # Pre-fetch logs for check_date to optimize performance
    logs_on_date = {
        log.habit_id: log for log in HabitLog.query.filter_by(
            user_id=current_user.id,
            completed_at=check_date
        ).all()
    }

    filtered_habits = []
    ended_habits = []

    for h in all_habits:
        is_ended = bool(h.end_date and today > h.end_date)
        is_scheduled = h.is_scheduled_on(check_date)
        is_done = h.id in logs_on_date

        if status_filter == 'active':
            # Display only active habits
            if h.is_active and not is_ended:
                if target_date is not None:
                    if is_scheduled:
                        filtered_habits.append(h)
                else:
                    filtered_habits.append(h)

        elif status_filter == 'completed':
            # Display habits or date-specific tasks completed
            if target_date is not None:
                if is_done:
                    filtered_habits.append(h)
            else:
                if is_done or (is_ended and h.total_completions() > 0):
                    filtered_habits.append(h)

        elif status_filter in ('incomplete', 'missed'):
            # Incomplete / Missed: scheduled but not completed
            if target_date is not None:
                if is_scheduled and not is_done:
                    filtered_habits.append(h)
            else:
                if is_scheduled and not is_done:
                    filtered_habits.append(h)

        else: # 'all'
            # Display all habits belonging to the logged-in user
            if target_date is not None:
                if is_scheduled or is_done:
                    filtered_habits.append(h)
            else:
                if is_ended:
                    ended_habits.append(h)
                else:
                    filtered_habits.append(h)

    categories = HabitCategory.query.filter_by(is_active=True).all()
    form       = HabitForm()
    form.category_id.choices = [(0, 'None')] + [(c.id, c.name) for c in categories]
    return render_template('user/habits.html',
                           habits=filtered_habits,
                           ended_habits=ended_habits,
                           categories=categories, form=form,
                           status_filter=status_filter,
                           category_filter=category_filter,
                           freq_filter=freq_filter,
                           date_filter=date_filter_str,
                           check_date=check_date,
                           target_date=target_date,
                           today=today,
                           q=q,
                           logs_on_date=logs_on_date)


@user_bp.route('/habits/add', methods=['GET', 'POST'])
@login_required
def add_habit():
    categories = HabitCategory.query.filter_by(is_active=True).all()
    form       = HabitForm()
    form.category_id.choices = [(0, 'None')] + [(c.id, c.name) for c in categories]
    if form.validate_on_submit():
        weekdays_str = ','.join(form.weekdays.data) if form.weekdays.data else ''
        habit = Habit(
            user_id=current_user.id,
            title=form.title.data,
            description=form.description.data,
            category_id=form.category_id.data if form.category_id.data != 0 else None,
            frequency=form.frequency.data,
            weekdays=weekdays_str,
            xp_reward=form.xp_reward.data,
            start_date=form.start_date.data or date.today(),
            end_date=form.end_date.data or None,
        )
        db.session.add(habit)
        db.session.commit()
        flash('Habit added!', 'success')
        return redirect(url_for('user.habits'))
    return render_template('user/habit_form.html', form=form, title='Add Habit',
                           today_date=date.today().isoformat())


@user_bp.route('/habits/<int:habit_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_habit(habit_id):
    habit      = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    categories = HabitCategory.query.filter(
        (HabitCategory.is_active == True) | (HabitCategory.id == (habit.category_id or 0))
    ).all()
    form       = HabitForm(obj=habit)
    form.category_id.choices = [(0, 'None')] + [(c.id, c.name) for c in categories]
    # Allow a pre-existing past start_date to remain unchanged during edit
    form._allow_past_start = True

    # Pre-populate weekdays checkboxes from stored string
    if request.method == 'GET' and habit.weekdays:
        form.weekdays.data = habit.weekdays.split(',')

    if form.validate_on_submit():
        habit.title       = form.title.data
        habit.description = form.description.data
        habit.category_id = form.category_id.data if form.category_id.data != 0 else None
        habit.frequency   = form.frequency.data
        habit.weekdays    = ','.join(form.weekdays.data) if form.weekdays.data else ''
        habit.xp_reward   = form.xp_reward.data
        habit.start_date  = form.start_date.data or None
        habit.end_date    = form.end_date.data or None
        # NOTE: We do NOT touch existing logs — history is preserved
        db.session.commit()
        flash('Habit updated!', 'success')
        return redirect(url_for('user.habits'))
    return render_template('user/habit_form.html', form=form, title='Edit Habit', habit=habit,
                           today_date=date.today().isoformat())


@user_bp.route('/habits/<int:habit_id>/delete', methods=['POST'])
@login_required
def delete_habit(habit_id):
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    habit.is_active = False
    db.session.commit()
    flash('Habit removed.', 'info')
    return redirect(url_for('user.habits'))


@user_bp.route('/habits/<int:habit_id>/complete', methods=['POST'])
@login_required
def complete_habit_route(habit_id):
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()

    # Support both FormData (AJAX) and JSON body and plain form POST
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        note            = payload.get('note', '')
        target_date_str = payload.get('date')
    else:
        note            = request.form.get('note', '')
        target_date_str = request.form.get('date')

    # Return JSON if the caller sent Accept: application/json (our AJAX does this)
    wants_json = (
        request.is_json or
        'application/json' in request.headers.get('Accept', '') or
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    )

    target_date = None
    if target_date_str:
        try:
            target_date = datetime.strptime(target_date_str, '%Y-%m-%d').date()
        except ValueError:
            target_date = None

    success, message = complete_habit(current_user, habit, target_date=target_date, note=note)

    if wants_json:
        today = today_user(current_user)
        c_date = target_date or today
        has_more_time = bool(habit.end_date and c_date < habit.end_date)
        display_status = 'In Progress' if has_more_time else 'Done'
        return jsonify({
            'success': success,
            'message': message,
            'xp': current_user.xp,
            'completions': habit.total_completions(),
            'display_status': display_status,
            'has_more_time': has_more_time,
            'is_date_based': bool(habit.end_date)
        })
    flash(message, 'success' if success else 'warning')
    return redirect(url_for('user.dashboard'))


@user_bp.route('/habits/<int:habit_id>')
@login_required
def habit_detail(habit_id):
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    today = today_user(current_user)

    effective_start = habit.start_date or (habit.created_at.date() if habit.created_at else today)
    effective_end   = habit.end_date or today

    # Collect all completion logs for this habit
    all_logs = HabitLog.query.filter_by(
        user_id=current_user.id, habit_id=habit.id
    ).all()
    completed_dates = {log.completed_at: log for log in all_logs}

    # Build full schedule (capped at 365 days to avoid huge ranges)
    from calendar import monthrange as _monthrange
    MAX_DAYS = 365
    window_start = max(effective_start, effective_end - timedelta(days=MAX_DAYS - 1))
    scheduled_dates = habit.get_scheduled_dates(window_start, effective_end)

    # Progress stats — only past+today dates count as eligible
    past_scheduled = [d for d in scheduled_dates if d <= today]
    total_scheduled  = len(past_scheduled)
    completed_count  = sum(1 for d in past_scheduled if d in completed_dates)
    missed_count     = total_scheduled - completed_count
    upcoming_count   = len([d for d in scheduled_dates if d > today])
    pct = round(completed_count / total_scheduled * 100) if total_scheduled > 0 else 0

    # Which months does this habit span?
    months = []
    if scheduled_dates:
        y, m = window_start.year, window_start.month
        end_y, end_m = effective_end.year, effective_end.month
        while (y, m) <= (end_y, end_m):
            months.append((y, m))
            m += 1
            if m > 12: m = 1; y += 1

    # Default display month: current month if in range, else first month
    default_month = (today.year, today.month)
    if months and default_month not in months:
        default_month = months[0]

    return render_template('user/habit_detail.html',
        habit=habit,
        today=today,
        effective_start=effective_start,
        effective_end=effective_end,
        completed_dates=completed_dates,
        scheduled_dates=set(scheduled_dates),
        total_scheduled=total_scheduled,
        completed_count=completed_count,
        missed_count=missed_count,
        upcoming_count=upcoming_count,
        completion_pct=pct,
        months=months,
        default_month=default_month,
    )


@user_bp.route('/habits/<int:habit_id>/calendar-data')
@login_required
def habit_calendar_data(habit_id):
    """JSON endpoint: returns per-day status for a given month."""
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    today = today_user(current_user)
    try:
        year  = int(request.args.get('year',  today.year))
        month = int(request.args.get('month', today.month))
    except (ValueError, TypeError):
        year, month = today.year, today.month
    month = max(1, min(12, month))

    from calendar import monthrange as _mr
    _, days_in_month = _mr(year, month)
    month_start = date(year, month, 1)
    month_end   = date(year, month, days_in_month)

    effective_start = habit.start_date or (habit.created_at.date() if habit.created_at else today)
    effective_end   = habit.end_date or today

    # Fetch logs for this month
    logs_this_month = {
        log.completed_at: log
        for log in HabitLog.query.filter(
            HabitLog.user_id == current_user.id,
            HabitLog.habit_id == habit.id,
            HabitLog.completed_at >= month_start,
            HabitLog.completed_at <= month_end
        ).all()
    }

    days = {}
    for day_n in range(1, days_in_month + 1):
        d = date(year, month, day_n)
        in_range   = effective_start <= d <= effective_end
        scheduled  = habit.is_scheduled_on(d) if in_range else False
        log        = logs_this_month.get(d)

        if log:
            status = 'completed'
        elif not in_range:
            status = 'disabled'
        elif not scheduled:
            status = 'not_scheduled'
        elif d > today:
            status = 'upcoming'
        else:
            # Both today AND past unfinished dates are "pending" —
            # the spec has no "missed" concept: every incomplete scheduled date is Pending.
            status = 'pending'

        days[d.isoformat()] = {
            'status':    status,
            'in_range':  in_range,
            'scheduled': scheduled,
            'note':      log.notes if log else '',
            'xp':        log.xp_earned if log else 0,
            'log_id':    log.id if log else None,
        }

    return jsonify({'year': year, 'month': month, 'days': days})


@user_bp.route('/habits/<int:habit_id>/analysis')
@login_required
def habit_analysis_data(habit_id):
    """Return JSON analytics for dynamic date-range filtering."""
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()
    period = request.args.get('period')
    start_str = request.args.get('start')
    end_str = request.args.get('end')
    analysis = get_habit_analysis(
        current_user, habit,
        start_date=start_str,
        end_date=end_str,
        period=period
    )
    return jsonify(analysis)


@user_bp.route('/habits/<int:habit_id>/uncomplete', methods=['POST'])
@login_required
def uncomplete_habit_route(habit_id):
    """Remove a completion record for a specific date (mark as Incomplete)."""
    habit = Habit.query.filter_by(id=habit_id, user_id=current_user.id).first_or_404()

    target_date_str = request.form.get('date') or (request.get_json(silent=True) or {}).get('date')
    if not target_date_str:
        msg = 'No date provided.'
        if request.is_json:
            return jsonify({'success': False, 'message': msg})
        flash(msg, 'danger')
        return redirect(url_for('user.habit_detail', habit_id=habit_id))

    try:
        target_date = datetime.strptime(target_date_str, '%Y-%m-%d').date()
    except ValueError:
        msg = 'Invalid date format.'
        if request.is_json:
            return jsonify({'success': False, 'message': msg})
        flash(msg, 'danger')
        return redirect(url_for('user.habit_detail', habit_id=habit_id))

    # Security: cannot uncomplete a future date
    if target_date > today_user(current_user):
        msg = 'Cannot uncomplete a future date.'
        if request.is_json:
            return jsonify({'success': False, 'message': msg})
        flash(msg, 'warning')
        return redirect(url_for('user.habit_detail', habit_id=habit_id))

    # Find the log
    log = HabitLog.query.filter_by(
        user_id=current_user.id,
        habit_id=habit.id,
        completed_at=target_date
    ).first()

    if not log:
        msg = 'No completion record found for that date.'
        if request.is_json:
            return jsonify({'success': False, 'message': msg})
        flash(msg, 'warning')
        return redirect(url_for('user.habit_detail', habit_id=habit_id))

    # Reverse the XP — but only if the XP was actually earned (xp_earned > 0)
    xp_reversed = log.xp_earned or 0
    if xp_reversed > 0:
        current_user.xp = max(0, current_user.xp - xp_reversed)
        # Log the reversal
        from app.models.gamification import XPLog as XPLogModel
        reversal_log = XPLogModel(
            user_id=current_user.id,
            amount=-xp_reversed,
            reason=f'Uncompleted habit: {habit.title} ({target_date})'
        )
        db.session.add(reversal_log)

    db.session.delete(log)

    # Recalculate streak after removal
    from app.services.gamification_service import update_streak
    update_streak(current_user)

    # Sync garden growth points (they derive from log count)
    from app.models.garden import GardenPlant
    plant = GardenPlant.query.filter_by(user_id=current_user.id, habit_id=habit.id).first()
    if plant:
        plant.sync_growth()

    db.session.commit()

    msg = f'Marked incomplete for {target_date.strftime("%b %d, %Y")}. -{xp_reversed} XP.'
    if request.is_json:
        return jsonify({'success': True, 'message': msg, 'xp': current_user.xp})
    flash(msg, 'info')
    return redirect(url_for('user.habit_detail', habit_id=habit_id))





# ═══════════════════════════════════════════════════════════════════════════════
# 3. HABIT CALENDAR
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/calendar')
@login_required
def calendar():
    return render_template('user/calendar.html')


@user_bp.route('/calendar/data')
@login_required
def calendar_data():
    """
    Returns full per-habit status events for a given month.
    Query params: year, month (defaults to current).
    """
    today = today_user(current_user)
    try:
        year  = int(request.args.get('year',  today.year))
        month = int(request.args.get('month', today.month))
        # Clamp values
        if month < 1: month = 1
        if month > 12: month = 12
    except (ValueError, TypeError):
        year, month = today.year, today.month

    events = get_calendar_events(current_user, year, month)

    # Also compute summary counts per date for heatmap
    summary = {}
    for date_str, day_events in events.items():
        completed = sum(1 for e in day_events if e['status'] == 'completed')
        missed    = sum(1 for e in day_events if e['status'] == 'not_completed')
        pending   = sum(1 for e in day_events if e['status'] == 'pending')
        upcoming  = sum(1 for e in day_events if e['status'] == 'upcoming')
        summary[date_str] = {
            'completed': completed,
            'missed':    missed,
            'pending':   pending,
            'upcoming':  upcoming,
            'total':     len(day_events),
            'events':    day_events,
        }

    return jsonify({
        'year': year,
        'month': month,
        'days': summary,
    })


@user_bp.route('/calendar/day')
@login_required
def calendar_day():
    """Returns detailed habit statuses for a specific date."""
    today = today_user(current_user)
    date_str = request.args.get('date', str(today))
    try:
        check_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date format'}), 400

    statuses = get_daily_status(current_user, check_date)
    result = []
    for item in statuses:
        h = item['habit']
        result.append({
            'habit_id':   h.id,
            'title':      h.title,
            'status':     item['status'],
            'note':       item['note'],
            'xp':         item['xp'],
            'log_id':     item['log'].id if item['log'] else None,
            'frequency':  h.frequency,
            'xp_reward':  h.xp_reward,
        })
    return jsonify({'date': date_str, 'habits': result})


# ═══════════════════════════════════════════════════════════════════════════════
# 4. CHALLENGES
# ═══════════════════════════════════════════════════════════════════════════════

# Keyword buckets for matching challenge title/description to habit fields
_CHALLENGE_KEYWORD_BUCKETS = [
    # (bucket_name, challenge_keywords, habit_keywords)
    ('hydration',    ['hydrat', 'water', 'drink', 'glasses'],
                     ['water', 'drink', 'hydrat', 'glasses', '8 glass']),
    ('reading',      ['read', 'book', 'literature', 'pages'],
                     ['read', 'book', 'page', 'literature', 'novel']),
    ('fitness',      ['fitness', 'workout', 'exercise', 'run', 'walk', 'gym',
                      'sport', 'cardio', 'swim', 'cycling', 'jump'],
                     ['workout', 'exercise', 'run', 'walk', 'gym', 'sport',
                      'cardio', 'swim', 'cycling', 'jump', 'fitness', 'lift',
                      'strength', 'training']),
    ('mindfulness',  ['mindful', 'meditat', 'breath', 'calm', 'stress', 'yoga',
                      'relaxat'],
                     ['meditat', 'mindful', 'breath', 'yoga', 'calm', 'relax',
                      'stress', 'spa']),
    ('morning',      ['morning', 'wake', 'early', 'sunrise', 'routine'],
                     ['morning', 'wake', 'early', 'sunrise', 'am', 'dawn']),
    ('sleep',        ['sleep', 'bed', 'rest', 'night', 'insomnia'],
                     ['sleep', 'bed', 'rest', 'night', 'nap']),
    ('nutrition',    ['nutrition', 'diet', 'eat', 'food', 'healthy', 'meal',
                      'vegeta', 'fruit', 'junk', 'sugar', 'fast'],
                     ['eat ', 'eating', 'food', 'diet', 'meal', 'nutrition',
                      'vegeta', 'fruit', 'junk', 'sugar', 'cook', 'breakfast',
                      'lunch', 'dinner', 'snack', 'calori', 'protein']),
    ('finance',      ['saving', 'budget', 'finance', 'money', 'spend', 'invest',
                      'expense'],
                     ['saving', 'budget', 'finance', 'money', 'expense',
                      'invest', 'spend']),
    ('creative',     ['creative', 'writing', 'write', 'draw', 'sketch', 'music',
                      'art', 'paint', 'journal'],
                     ['write', 'writing', 'draw', 'sketch', 'music', 'art',
                      'paint', 'creative', 'journal', 'blog']),
    ('social',       ['social', 'friend', 'family', 'connect', 'community'],
                     ['social', 'friend', 'family', 'connect', 'community',
                      'volunteer', 'mentor']),
    ('learning',     ['learn', 'study', 'course', 'language', 'skill', 'code',
                      'programming'],
                     ['learn', 'study ', 'course', 'language', 'skill', 'code',
                      'programming', 'practice', 'lesson ', 'class ']),
    ('environment',  ['eco', 'green', 'plastic', 'recycle', 'environment',
                      'sustainab'],
                     ['eco', 'green', 'plastic', 'recycle', 'environment',
                      'sustainab', 'tidy', 'clean']),
]


def _score_habits_for_challenge(habits, challenge):
    """
    Score each habit for relevance to a challenge.
    Returns a list of dicts sorted best-first:
      { habit, score, label, reason, tier }
    score: 3=best, 2=good, 1=any, 0=unrelated
    tier:  'best'|'good'|'any'
    """
    ch_text = (challenge.title + ' ' + challenge.description).lower()

    # Find which bucket(s) this challenge belongs to
    ch_buckets = set()
    for bucket, ch_kws, _ in _CHALLENGE_KEYWORD_BUCKETS:
        if any(kw in ch_text for kw in ch_kws):
            ch_buckets.add(bucket)

    results = []
    for habit in habits:
        h_text = (
            habit.title + ' ' +
            (habit.description or '') + ' ' +
            (habit.category.name if habit.category else '') + ' ' +
            (habit.category.icon if habit.category else '')
        ).lower()

        score   = 0
        reasons = []

        # Title direct keyword hit (strongest signal)
        for bucket, ch_kws, h_kws in _CHALLENGE_KEYWORD_BUCKETS:
            if bucket not in ch_buckets:
                continue
            # Both challenge and habit share this bucket
            ch_hit = any(kw in ch_text for kw in ch_kws)
            h_hit  = any(kw in h_text  for kw in h_kws)
            if ch_hit and h_hit:
                score = max(score, 3)
                reasons.append(
                    f'Directly matches the {bucket} goal of this challenge.'
                )

        # Category name match
        if habit.category:
            cat_lower = habit.category.name.lower()
            for bucket, ch_kws, _ in _CHALLENGE_KEYWORD_BUCKETS:
                if bucket in ch_buckets and bucket in cat_lower:
                    score = max(score, 2)
                    reasons.append(
                        f'Category "{habit.category.name}" is relevant to this challenge.'
                    )

        # Frequency compatibility with challenge type
        if score == 0:
            if challenge.challenge_type == 'streak' and habit.frequency == 'daily':
                score   = 1
                reasons.append(
                    'Daily habit can satisfy a consecutive-day streak requirement.'
                )
            elif challenge.challenge_type == 'completions' and habit.frequency in ('daily', 'weekdays'):
                score   = 1
                reasons.append(
                    'Frequent completions can contribute to the total count.'
                )

        # Build human-readable label and tier
        if score >= 3:
            tier   = 'best'
            label  = 'Best Match'
            reason = reasons[0] if reasons else 'Directly supports this challenge goal.'
        elif score == 2:
            tier   = 'good'
            label  = 'Good Match'
            reason = reasons[0] if reasons else 'Relevant to this challenge.'
        elif score == 1:
            tier   = 'any'
            label  = 'Compatible'
            reason = reasons[0] if reasons else 'Can contribute completions to this challenge.'
        else:
            tier   = 'unrelated'
            label  = 'Any habit'
            reason = 'No direct match found — any habit will count as progress.'

        results.append({
            'habit':  habit,
            'score':  score,
            'label':  label,
            'reason': reason,
            'tier':   tier,
        })

    # Sort: best first; within same score, daily before weekly
    results.sort(key=lambda x: (
        -x['score'],
        0 if x['habit'].frequency == 'daily' else 1,
    ))
    return results

@user_bp.route('/challenges')
@login_required
def challenges():
    today = date.today()
    # Show active challenges (including upcoming ones)
    all_ch = Challenge.query.filter_by(is_active=True).order_by(Challenge.created_at.desc()).all()

    # Build a map of user's participations
    user_participations = {
        uc.challenge_id: uc
        for uc in UserChallenge.query.filter_by(user_id=current_user.id).all()
    }

    # Recalculate progress for all active participations using the right method
    for uc in user_participations.values():
        if uc.is_complete:
            continue
        ch = uc.challenge
        if ch.target_unit == 'weeks':
            new_prog = uc.calculate_weekly_progress()
        else:
            new_prog = uc.calculate_progress()
        if new_prog != uc.progress:
            uc.progress = new_prog
            # Check auto-completion
            if new_prog >= ch.target_count and not uc.is_complete and not uc.reward_claimed:
                uc.is_complete    = True
                uc.reward_claimed = True
                uc.completed_at   = datetime.utcnow()
                from app.services.gamification_service import award_xp as _award_xp
                _award_xp(current_user, ch.xp_reward,
                          reason=f'Completed challenge: {ch.title}')
                from app.models.system import Notification as _N
                db.session.add(_N(
                    user_id=current_user.id,
                    message=f'🏆 Challenge complete: "{ch.title}"! +{ch.xp_reward} XP!',
                    icon='fa-trophy', link='/user/challenges',
                ))
            db.session.commit()

    my_ch = UserChallenge.query.filter_by(user_id=current_user.id)\
                .order_by(UserChallenge.joined_at.desc()).all()

    return render_template('user/challenges.html',
                           all_challenges=all_ch,
                           user_participations=user_participations,
                           my_challenges=my_ch,
                           today=today)


@user_bp.route('/challenges/<int:ch_id>/join', methods=['GET', 'POST'])
@login_required
def join_challenge(ch_id):
    ch = Challenge.query.get_or_404(ch_id)

    # Already joined?
    exists = UserChallenge.query.filter_by(user_id=current_user.id,
                                           challenge_id=ch_id).first()
    if exists:
        flash('You already joined this challenge.', 'warning')
        return redirect(url_for('user.challenges'))

    # Challenge still open?
    if not ch.is_open_for_joining:
        flash('This challenge is not currently open for new participants.', 'warning')
        return redirect(url_for('user.challenges'))

    user_habits = Habit.query.filter_by(user_id=current_user.id, is_active=True).all()

    # Build habit selection form
    form = ChallengeJoinForm()
    form.habit_id.choices = [(h.id, f"{h.title} ({h.frequency})") for h in user_habits]

    if not user_habits:
        flash('You need at least one active habit to join a challenge.', 'warning')
        return redirect(url_for('user.challenges'))

    if form.validate_on_submit():
        selected_habit = Habit.query.filter_by(
            id=form.habit_id.data, user_id=current_user.id
        ).first()
        if not selected_habit:
            flash('Invalid habit selection.', 'danger')
            return redirect(url_for('user.challenges'))

        uc = UserChallenge(
            user_id=current_user.id,
            challenge_id=ch_id,
            habit_id=selected_habit.id
        )
        db.session.add(uc)
        db.session.commit()
        flash(f'Joined "{ch.title}" with habit "{selected_habit.title}"!', 'success')
        return redirect(url_for('user.challenges'))

    # Score habits for relevance to this challenge
    scored = _score_habits_for_challenge(user_habits, ch)

    return render_template('user/challenge_join.html', challenge=ch, form=form,
                           user_habits=user_habits, scored_habits=scored)


@user_bp.route('/challenges/<int:ch_id>/leave', methods=['POST'])
@login_required
def leave_challenge(ch_id):
    uc = UserChallenge.query.filter_by(user_id=current_user.id,
                                       challenge_id=ch_id).first_or_404()
    if uc.is_complete:
        flash('Cannot leave a completed challenge.', 'warning')
        return redirect(url_for('user.challenges'))
    db.session.delete(uc)
    db.session.commit()
    flash('Left the challenge.', 'info')
    return redirect(url_for('user.challenges'))


@user_bp.route('/challenges/<int:ch_id>/progress')
@login_required
def challenge_progress(ch_id):
    """API endpoint — returns live progress for a challenge participation."""
    uc = UserChallenge.query.filter_by(
        user_id=current_user.id, challenge_id=ch_id).first_or_404()
    ch = uc.challenge
    if ch.target_unit == 'weeks':
        progress = uc.calculate_weekly_progress()
    else:
        progress = uc.calculate_progress()
    if progress != uc.progress:
        uc.progress = progress
        db.session.commit()
    return jsonify({
        'progress':    progress,
        'target':      ch.target_count,
        'target_unit': ch.target_unit,
        'is_complete': uc.is_complete,
        'percent':     min(100, int(progress / max(1, ch.target_count) * 100)),
    })


# ═══════════════════════════════════════════════════════════════════════════════
# 5. ACHIEVEMENTS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/achievements')
@login_required
def achievements():
    earned_map   = {ub.badge_id: ub for ub in current_user.badges.all()}
    # Active badges + any inactive badges the user has already earned
    all_badges   = Badge.query.filter(
        (Badge.is_active == True) | (Badge.id.in_(list(earned_map.keys()) or [-1]))
    ).all()
    all_levels   = Level.query.filter_by(is_active=True).order_by(Level.min_xp.asc()).all()
    completed_ch = UserChallenge.query.filter_by(
                       user_id=current_user.id, is_complete=True).count()
    return render_template('user/achievements.html',
                           all_badges=all_badges, earned_map=earned_map,
                           all_levels=all_levels, completed_challenges=completed_ch)


# ═══════════════════════════════════════════════════════════════════════════════
# 6. ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/analytics')
@login_required
def analytics():
    # ── Date range filter ─────────────────────────────────────────────────────
    period = request.args.get('period', '7')
    custom_start_str = request.args.get('start', '')
    custom_end_str   = request.args.get('end', '')
    today = date.today()

    if period == 'custom' and custom_start_str and custom_end_str:
        try:
            range_start = datetime.strptime(custom_start_str, '%Y-%m-%d').date()
            range_end   = datetime.strptime(custom_end_str,   '%Y-%m-%d').date()
            if range_end < range_start:
                range_end = range_start
        except ValueError:
            range_start, range_end = today - timedelta(days=6), today
    elif period == '30':
        range_start, range_end = today - timedelta(days=29), today
    elif period == 'month':
        range_start = today.replace(day=1)
        range_end   = today
    elif period == '90':
        range_start, range_end = today - timedelta(days=89), today
    else:  # default 7
        period = '7'
        range_start, range_end = today - timedelta(days=6), today

    days_in_range = (range_end - range_start).days + 1

    # ── Per-day completion + XP data ─────────────────────────────────────────
    labels, counts, xp_data = [], [], []
    current_d = range_start
    while current_d <= range_end:
        labels.append(current_d.strftime('%b %d') if days_in_range > 7 else current_d.strftime('%a'))
        counts.append(HabitLog.query.filter_by(user_id=current_user.id,
                                               completed_at=current_d).count())
        xp_total = db.session.query(db.func.sum(XPLog.amount)).filter(
            XPLog.user_id == current_user.id,
            db.func.date(XPLog.created_at) == current_d,
            XPLog.amount > 0
        ).scalar() or 0
        xp_data.append(xp_total)
        current_d += timedelta(days=1)

    # Mood trend (always last 7 days for readability)
    mood_scores, mood_labels = [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        me = MoodEntry.query.filter_by(user_id=current_user.id, entry_date=d).first()
        mood_labels.append(d.strftime('%a'))
        mood_scores.append(me.mood_score if me else None)

    # Stats for the selected range
    from app.services.habit_service import get_completion_rate
    completion_rate   = get_completion_rate(current_user, days=days_in_range)
    total_completions = HabitLog.query.filter(
        HabitLog.user_id == current_user.id,
        HabitLog.completed_at >= range_start,
        HabitLog.completed_at <= range_end
    ).count()
    total_habits  = Habit.query.filter_by(user_id=current_user.id, is_active=True).count()
    total_focus   = db.session.query(db.func.sum(FocusSession.work_minutes)).filter(
        FocusSession.user_id == current_user.id,
        db.func.date(FocusSession.started_at) >= range_start,
        db.func.date(FocusSession.started_at) <= range_end,
    ).scalar() or 0

    return render_template('user/analytics.html',
        labels=labels, counts=counts, xp_data=xp_data,
        mood_labels=mood_labels, mood_scores=mood_scores,
        completion_rate=completion_rate, total_completions=total_completions,
        total_habits=total_habits, total_focus=total_focus,
        period=period, range_start=range_start, range_end=range_end,
        custom_start=custom_start_str, custom_end=custom_end_str)


# ═══════════════════════════════════════════════════════════════════════════════
# 7. STREAK CENTER
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/streaks')
@login_required
def streaks():
    habits = Habit.query.filter_by(user_id=current_user.id, is_active=True).all()
    today = date.today()
    habit_streaks = []
    for h in habits:
        # Walk backwards day by day counting consecutive scheduled+completed days
        streak = 0
        d = today
        while True:
            # Only count days the habit was actually scheduled
            if not h.is_scheduled_on(d):
                d -= timedelta(days=1)
                # Stop walking back past the habit's start
                effective_start = h.start_date or h.created_at.date()
                if d < effective_start:
                    break
                continue
            if h.logs.filter(HabitLog.completed_at == d).first():
                streak += 1
                d -= timedelta(days=1)
                effective_start = h.start_date or h.created_at.date()
                if d < effective_start:
                    break
            else:
                break  # streak broken
        habit_streaks.append({'habit': h, 'streak': streak})
    habit_streaks.sort(key=lambda x: x['streak'], reverse=True)

    # 30-day history for heatmap
    history = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        cnt = HabitLog.query.filter_by(user_id=current_user.id, completed_at=d).count()
        history.append({'date': str(d), 'count': cnt})

    return render_template('user/streaks.html',
                           habit_streaks=habit_streaks, history=history)


# ═══════════════════════════════════════════════════════════════════════════════
# 8. REWARDS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/rewards')
@login_required
def rewards():
    from datetime import date as dt_date
    today = dt_date.today()
    # Only show rewards that are active and within date window (but may be out of stock — show disabled)
    available = Reward.query.filter_by(is_active=True).order_by(Reward.xp_cost.asc()).all()
    my_rewards = UserReward.query.filter_by(user_id=current_user.id)\
                    .order_by(UserReward.redeemed_at.desc()).all()
    return render_template('user/rewards.html',
                           available=available, my_rewards=my_rewards, today=today)


@user_bp.route('/rewards/<int:reward_id>/redeem', methods=['POST'])
@login_required
def redeem_reward(reward_id):
    reward = Reward.query.get_or_404(reward_id)

    # Full availability check on the backend
    if not reward.is_available:
        flash('This reward is not currently available.', 'danger')
        return redirect(url_for('user.rewards'))

    if current_user.xp < reward.xp_cost:
        flash(f'Not enough XP. You need {reward.xp_cost} XP.', 'danger')
        return redirect(url_for('user.rewards'))

    # Deduct XP, record redemption, decrement stock
    current_user.xp -= reward.xp_cost
    if reward.stock > 0:
        reward.stock -= 1
    ur = UserReward(user_id=current_user.id, reward_id=reward.id, xp_spent=reward.xp_cost)
    db.session.add(ur)
    db.session.commit()
    flash(f'Redeemed "{reward.name}" for {reward.xp_cost} XP!', 'success')
    return redirect(url_for('user.rewards'))


# ═══════════════════════════════════════════════════════════════════════════════
# 9. HABIT LIBRARY
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/library')
@login_required
def library():
    q        = request.args.get('q', '').strip()
    cat      = request.args.get('cat', '')
    diff     = request.args.get('diff', '')
    query    = HabitTemplate.query.filter_by(is_published=True)
    if q:    query = query.filter(HabitTemplate.title.ilike(f'%{q}%'))
    if cat:  query = query.filter_by(category=cat)
    if diff: query = query.filter_by(difficulty=diff)
    templates  = query.order_by(HabitTemplate.is_featured.desc(),
                                HabitTemplate.clone_count.desc()).all()
    categories = db.session.query(HabitTemplate.category)\
                   .filter_by(is_published=True).distinct().all()
    categories = sorted([c[0] for c in categories])
    return render_template('user/library.html',
                           templates=templates, categories=categories, q=q)


@user_bp.route('/library/<int:tmpl_id>/customize', methods=['GET', 'POST'])
@login_required
def customize_template(tmpl_id):
    """Show a pre-filled HabitForm so the user can customize before adding."""
    tmpl = HabitTemplate.query.filter_by(id=tmpl_id, is_published=True).first_or_404()
    categories = HabitCategory.query.all()
    form = HabitForm()
    form.category_id.choices = [(0, 'None')] + [(c.id, c.name) for c in categories]

    if request.method == 'GET':
        # Pre-fill from template
        form.title.data       = tmpl.title
        form.description.data = tmpl.description
        form.frequency.data   = tmpl.frequency
        form.xp_reward.data   = tmpl.xp_reward
        # Try to match template category to DB category
        matched_cat = HabitCategory.query.filter_by(name=tmpl.category).first()
        form.category_id.data = matched_cat.id if matched_cat else 0

    if form.validate_on_submit():
        weekdays_str = ','.join(form.weekdays.data) if form.weekdays.data else ''
        habit = Habit(
            user_id=current_user.id,
            title=form.title.data,
            description=form.description.data,
            category_id=form.category_id.data if form.category_id.data != 0 else None,
            frequency=form.frequency.data,
            weekdays=weekdays_str,
            xp_reward=form.xp_reward.data,
            start_date=form.start_date.data or date.today(),
            end_date=form.end_date.data or None,
        )
        db.session.add(habit)
        tmpl.clone_count += 1
        db.session.commit()
        flash(f'"{habit.title}" added to your habits!', 'success')
        return redirect(url_for('user.habits'))

    return render_template('user/habit_form.html', form=form,
                           title=f'Add from Library: {tmpl.title}', template=tmpl)


@user_bp.route('/library/<int:tmpl_id>/clone', methods=['POST'])
@login_required
def clone_template(tmpl_id):
    """Quick-add without customization (direct clone)."""
    tmpl = HabitTemplate.query.filter_by(id=tmpl_id, is_published=True).first_or_404()
    cat = HabitCategory.query.filter_by(name=tmpl.category).first()
    habit = Habit(user_id=current_user.id, title=tmpl.title,
                  description=tmpl.description,
                  category_id=cat.id if cat else None,
                  frequency=tmpl.frequency, xp_reward=tmpl.xp_reward,
                  start_date=date.today())
    db.session.add(habit)
    tmpl.clone_count += 1
    db.session.commit()
    flash(f'"{tmpl.title}" added to your habits!', 'success')
    return redirect(url_for('user.habits'))


# ═══════════════════════════════════════════════════════════════════════════════
# 10. FOCUS MODE  (Pomodoro timer — page + log session)
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/focus', methods=['GET', 'POST'])
@login_required
def focus():
    settings = _get_or_create_settings(current_user.id)
    form     = FocusSessionForm()
    form.habit_id.choices = [(0, '— None —')] + [
        (h.id, h.title) for h in
        Habit.query.filter_by(user_id=current_user.id, is_active=True).all()
    ]
    if form.validate_on_submit():
        total_work_mins = form.work_minutes.data * form.sessions_done.data
        ended   = datetime.utcnow()
        started = ended - timedelta(minutes=total_work_mins)
        fs = FocusSession(
            user_id       = current_user.id,
            habit_id      = form.habit_id.data if form.habit_id.data != 0 else None,
            work_minutes  = form.work_minutes.data,
            sessions_done = form.sessions_done.data,
            note          = form.note.data,
            started_at    = started,
            ended_at      = ended,
        )
        db.session.add(fs)
        xp_earned = 5 * form.sessions_done.data
        award_xp(current_user, xp_earned, reason='Focus session completed')
        db.session.commit()
        flash(f'Focus session logged! +{xp_earned} XP', 'success')
        # Pass the new session id so the page can offer habit completion
        return redirect(url_for('user.focus', new_session=fs.id))

    today = date.today()
    recent = FocusSession.query.filter_by(user_id=current_user.id)\
                .order_by(FocusSession.started_at.desc()).limit(10).all()
    today_mins = db.session.query(db.func.sum(FocusSession.work_minutes)).filter(
        FocusSession.user_id == current_user.id,
        db.func.date(FocusSession.started_at) == today
    ).scalar() or 0
    total_mins = db.session.query(db.func.sum(FocusSession.work_minutes))\
                    .filter_by(user_id=current_user.id).scalar() or 0
    # Weekly focus summary
    week_focus = []
    from app.utils.helpers import get_week_dates
    for d in get_week_dates():
        mins = db.session.query(db.func.sum(FocusSession.work_minutes)).filter(
            FocusSession.user_id == current_user.id,
            db.func.date(FocusSession.started_at) == d
        ).scalar() or 0
        week_focus.append({'label': d.strftime('%a'), 'mins': mins})

    # Today's completed habits for the "done today" panel
    today_logs = HabitLog.query.filter_by(
        user_id=current_user.id, completed_at=today
    ).order_by(HabitLog.created_at.desc()).all()
    today_habits = []
    for log in today_logs:
        h = Habit.query.get(log.habit_id)
        if h:
            today_habits.append({'habit': h, 'log': log})

    return render_template('user/focus.html', form=form, settings=settings,
                           recent=recent, total_mins=total_mins,
                           today_mins=today_mins, week_focus=week_focus,
                           new_session_id=request.args.get('new_session', type=int),
                           today_logs=today_logs, today_habits=today_habits)


# ═══════════════════════════════════════════════════════════════════════════════
# 11. JOURNAL
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/journal')
@login_required
def journal():
    # Redirect plain /journal to the search/filter view
    return redirect(url_for('user.journal_search'))


@user_bp.route('/journal/new', methods=['GET', 'POST'])
@login_required
def journal_new():
    form = JournalForm()
    if form.validate_on_submit():
        entry = JournalEntry(user_id=current_user.id, title=form.title.data,
                             content=form.content.data, mood=form.mood.data,
                             tags=form.tags.data)
        db.session.add(entry)
        db.session.commit()
        flash('Journal entry saved!', 'success')
        return redirect(url_for('user.journal'))
    return render_template('user/journal_form.html', form=form, title='New Entry')


@user_bp.route('/journal/<int:entry_id>/edit', methods=['GET', 'POST'])
@login_required
def journal_edit(entry_id):
    entry = JournalEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    form  = JournalForm(obj=entry)
    if form.validate_on_submit():
        entry.title   = form.title.data
        entry.content = form.content.data
        entry.mood    = form.mood.data
        entry.tags    = form.tags.data
        db.session.commit()
        flash('Entry updated!', 'success')
        return redirect(url_for('user.journal'))
    return render_template('user/journal_form.html', form=form, title='Edit Entry', entry=entry)


@user_bp.route('/journal/<int:entry_id>/delete', methods=['POST'])
@login_required
def journal_delete(entry_id):
    entry = JournalEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    db.session.delete(entry)
    db.session.commit()
    flash('Entry deleted.', 'info')
    return redirect(url_for('user.journal'))


# ═══════════════════════════════════════════════════════════════════════════════
# 12. MOOD TRACKER
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/mood', methods=['GET', 'POST'])
@login_required
def mood():
    form = MoodForm()
    if form.validate_on_submit():
        existing = MoodEntry.query.filter_by(
            user_id=current_user.id, entry_date=date.today()).first()
        if existing:
            existing.mood       = form.mood.data
            existing.mood_score = form.mood_score.data
            existing.note       = form.note.data
        else:
            me = MoodEntry(user_id=current_user.id, mood=form.mood.data,
                           mood_score=form.mood_score.data, note=form.note.data)
            db.session.add(me)
        db.session.commit()
        flash('Mood logged!', 'success')
        return redirect(url_for('user.mood'))

    entries = MoodEntry.query.filter_by(user_id=current_user.id)\
                .order_by(MoodEntry.entry_date.desc()).limit(30).all()
    labels  = [str(e.entry_date) for e in reversed(entries)]
    scores  = [e.mood_score      for e in reversed(entries)]
    today_mood = MoodEntry.query.filter_by(
        user_id=current_user.id, entry_date=date.today()).first()
    return render_template('user/mood.html', form=form, entries=entries,
                           labels=labels, scores=scores, today_mood=today_mood)


# ═══════════════════════════════════════════════════════════════════════════════
# 13. NOTIFICATIONS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/notifications')
@login_required
def notifications():
    current_user.notifications.filter_by(is_read=False).update({'is_read': True})
    db.session.commit()
    all_notifs = current_user.notifications\
                    .order_by(Notification.created_at.desc()).all()
    from app.utils.helpers import timeago
    return render_template('user/notifications.html',
                           notifications=all_notifs, timeago=timeago)


@user_bp.route('/notifications/<int:nid>/delete', methods=['POST'])
@login_required
def delete_notification(nid):
    n = Notification.query.filter_by(id=nid, user_id=current_user.id).first_or_404()
    db.session.delete(n)
    db.session.commit()
    return redirect(url_for('user.notifications'))


# ═══════════════════════════════════════════════════════════════════════════════
# 14. REPORTS  (summary + PDF export)
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/reports')
@login_required
def reports():
    period = request.args.get('period', '30')
    try:    days = int(period)
    except: days = 30
    days = max(7, min(days, 365))

    today = today_user(current_user)
    start = today - timedelta(days=days - 1)
    logs  = HabitLog.query.filter(
                HabitLog.user_id == current_user.id,
                HabitLog.completed_at >= start).all()

    # per-habit breakdown
    habit_stats = {}
    for log in logs:
        hid = log.habit_id
        if hid not in habit_stats:
            habit_stats[hid] = {'habit': log.habit, 'count': 0, 'xp': 0}
        habit_stats[hid]['count'] += 1
        habit_stats[hid]['xp']   += log.xp_earned
    habit_stats = sorted(habit_stats.values(),
                         key=lambda x: x['count'], reverse=True)

    total_xp_period = sum(h['xp'] for h in habit_stats)
    total_comp      = sum(h['count'] for h in habit_stats)

    # daily counts for mini-chart
    daily = []
    for i in range(days - 1, -1, -1):
        d   = today - timedelta(days=i)
        cnt = sum(1 for l in logs if l.completed_at == d)
        daily.append({'date': d.strftime('%b %d'), 'count': cnt})

    return render_template('user/reports.html',
        habit_stats=habit_stats, days=days, start=start,
        total_xp_period=total_xp_period, total_comp=total_comp,
        daily=daily)


@user_bp.route('/reports/export')
@login_required
def reports_export():
    """Plain-text CSV export (PDF requires reportlab; CSV works everywhere)."""
    import csv, io
    period = request.args.get('period', '30')
    try:    days = int(period)
    except: days = 30
    today = today_user(current_user)
    start = today - timedelta(days=days - 1)
    logs  = HabitLog.query.filter(
                HabitLog.user_id == current_user.id,
                HabitLog.completed_at >= start)\
            .order_by(HabitLog.completed_at.asc()).all()

    si  = io.StringIO()
    cw  = csv.writer(si)
    cw.writerow(['Date', 'Habit', 'XP Earned', 'Notes'])
    for log in logs:
        habit_title = log.habit.title if log.habit else 'Unknown'
        cw.writerow([log.completed_at, habit_title, log.xp_earned, log.notes])

    output   = make_response(si.getvalue())
    filename = f"habithero_report_{today}.csv"
    output.headers['Content-Disposition'] = f'attachment; filename={filename}'
    output.headers['Content-Type']        = 'text/csv'
    return output


# ═══════════════════════════════════════════════════════════════════════════════
# 15. PROFILE
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    # Populate text fields from the model but NOT the FileField —
    # pre-filling FileField with a string causes AttributeError in save_avatar.
    form    = ProfileForm(
        username=current_user.username,
        email=current_user.email,
        bio=current_user.bio,
    )
    pw_form = ChangePasswordForm()
    if form.validate_on_submit() and 'update_profile' in request.form:
        existing = User.query.filter_by(username=form.username.data).first()
        if existing and existing.id != current_user.id:
            flash('Username taken.', 'danger')
            return redirect(url_for('user.profile'))
        existing_email = User.query.filter_by(email=form.email.data).first()
        if existing_email and existing_email.id != current_user.id:
            flash('Email already in use.', 'danger')
            return redirect(url_for('user.profile'))
        current_user.username = form.username.data
        current_user.email    = form.email.data
        current_user.bio      = form.bio.data
        # Only save avatar if a real file was uploaded
        from werkzeug.datastructures import FileStorage
        if isinstance(form.avatar.data, FileStorage) and form.avatar.data.filename:
            filename = save_avatar(form.avatar.data)
            if filename:
                current_user.avatar = filename
        db.session.commit()
        flash('Profile updated!', 'success')
        return redirect(url_for('user.profile'))
    return render_template('user/profile.html', form=form, pw_form=pw_form)


@user_bp.route('/profile/change-password', methods=['POST'])
@login_required
def change_password():
    pw_form = ChangePasswordForm()
    if pw_form.validate_on_submit():
        if not current_user.check_password(pw_form.current_password.data):
            flash('Current password is incorrect.', 'danger')
        else:
            current_user.set_password(pw_form.new_password.data)
            db.session.commit()
            flash('Password changed!', 'success')
    else:
        flash('Please fill all fields correctly.', 'danger')
    return redirect(url_for('user.profile'))


# ═══════════════════════════════════════════════════════════════════════════════
# 16. SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    s    = _get_or_create_settings(current_user.id)
    form = UserSettingsForm(obj=s)
    if form.validate_on_submit():
        s.theme               = form.theme.data
        s.email_notifications = form.email_notifications.data
        s.daily_reminder      = form.daily_reminder.data
        s.reminder_time       = form.reminder_time.data
        s.pomodoro_work_mins  = form.pomodoro_work_mins.data
        s.pomodoro_break_mins = form.pomodoro_break_mins.data
        s.pomodoro_long_break = form.pomodoro_long_break.data
        s.timezone            = form.timezone.data
        s.show_xp_bar         = form.show_xp_bar.data
        s.public_profile      = form.public_profile.data
        db.session.commit()
        flash('Settings saved!', 'success')
        return redirect(url_for('user.settings'))
    return render_template('user/settings.html', form=form, settings=s)


# ═══════════════════════════════════════════════════════════════════════════════
# 17. SUPPORT
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/support', methods=['GET', 'POST'])
@login_required
def support():
    form = SupportForm()
    if form.validate_on_submit():
        msg = ContactMessage(
            name    = current_user.username,
            email   = current_user.email,
            subject = f'[{form.category.data.upper()}] {form.subject.data}',
            message = form.message.data
        )
        db.session.add(msg)
        db.session.commit()
        flash('Support ticket submitted! We will respond within 24 hours.', 'success')
        return redirect(url_for('user.support'))
    return render_template('user/support.html', form=form)


# ═══════════════════════════════════════════════════════════════════════════════
# 18. HABIT GARDEN 🌱
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/garden')
@login_required
def garden():
    """
    Virtual Habit Garden.
    Displays plants growing through 5 stages based on actual habit completions.
    """
    garden_data = get_garden_stats(current_user)
    return render_template('user/garden.html', garden=garden_data)


@user_bp.route('/garden/<int:plant_id>/water', methods=['POST'])
@login_required
def garden_water(plant_id):
    """
    Nurture/water a specific plant from the garden view.
    If the habit is not yet completed today, marks habit as completed.
    If already completed today, provides an affectionate extra watering animation and records water count.
    """
    plant = GardenPlant.query.filter_by(id=plant_id, user_id=current_user.id).first_or_404()
    habit = Habit.query.filter_by(id=plant.habit_id, user_id=current_user.id).first_or_404()

    today = date.today()
    already_done = HabitLog.query.filter_by(
        user_id=current_user.id,
        habit_id=habit.id,
        completed_at=today
    ).first()

    if not already_done:
        success, message = complete_habit(current_user, habit)
        db.session.refresh(plant)
        if request.is_json:
            return jsonify({
                'success': True,
                'message': message,
                'growth_points': plant.growth_points,
                'stage': plant.stage,
                'stage_name': plant.stage_name,
                'water_count': plant.water_count,
                'xp': current_user.xp
            })
        flash(message, 'success')
    else:
        # Extra nurturing care
        plant.water_count = (plant.water_count or 0) + 1
        plant.last_watered_at = datetime.utcnow()
        plant.health_status = 'thriving'
        db.session.commit()
        msg = f"💧 You lovingly watered your {plant.species}! It's glowing with health."
        if request.is_json:
            return jsonify({
                'success': True,
                'message': msg,
                'growth_points': plant.growth_points,
                'stage': plant.stage,
                'stage_name': plant.stage_name,
                'water_count': plant.water_count,
                'xp': current_user.xp
            })
        flash(msg, 'info')

    return redirect(url_for('user.garden'))


# ═══════════════════════════════════════════════════════════════════════════════
# 19. HABIT RECOVERY MODE 💚
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/recovery')
@login_required
def recovery():
    """
    Habit Recovery Hub.
    Helps users gracefully restart missed habits with micro-steps and zero guilt.
    """
    recovery_data = get_recovery_stats(current_user)
    return render_template('user/recovery.html', recovery=recovery_data)


@user_bp.route('/recovery/<int:recovery_id>/accept', methods=['POST'])
@login_required
def recovery_accept(recovery_id):
    """
    Accepts a recovery micro-step suggestion.
    Changes status to 'in_progress'. Crucially DOES NOT complete the original habit.
    """
    success, message = accept_recovery(recovery_id, current_user)
    if request.is_json:
        return jsonify({'success': success, 'message': message})
    flash(message, 'success' if success else 'warning')
    return redirect(url_for('user.recovery'))


@user_bp.route('/recovery/<int:recovery_id>/complete', methods=['POST'])
@login_required
def recovery_complete(recovery_id):
    """
    Completes the recovery action.
    Records completion, awards recovery XP, and preserves streaks.
    """
    success, message = complete_recovery(recovery_id, current_user)
    if request.is_json:
        return jsonify({'success': success, 'message': message, 'xp': current_user.xp})
    flash(message, 'success' if success else 'warning')
    return redirect(url_for('user.recovery'))


@user_bp.route('/recovery/<int:recovery_id>/dismiss', methods=['POST'])
@login_required
def recovery_dismiss(recovery_id):
    """
    Dismisses a recovery suggestion without guilt or negative penalty.
    """
    success, message = dismiss_recovery(recovery_id, current_user)
    if request.is_json:
        return jsonify({'success': success, 'message': message})
    flash(message, 'info' if success else 'warning')
    return redirect(url_for('user.recovery'))


@user_bp.route('/recovery/check', methods=['POST'])
@login_required
def recovery_check():
    """
    Explicitly triggers detection for newly missed habits.
    """
    count = detect_and_create_missed_habits(current_user)
    if count > 0:
        flash(f"Found {count} habit(s) you can easily restart with gentle micro-steps!", 'info')
    else:
        flash("All your active habits are up to date! Great job staying consistent.", 'success')
    return redirect(url_for('user.recovery'))



# ═══════════════════════════════════════════════════════════════════════════════
# NEW FEATURE 1 — ONBOARDING (3-step flow for new users)
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/onboarding/step1', methods=['GET', 'POST'])
@login_required
def onboarding_step1():
    settings = _get_or_create_settings(current_user.id)
    # Already onboarded — go to dashboard
    if settings.onboarding_completed:
        return redirect(url_for('user.dashboard'))

    # Popular templates (featured first, then by clone count)
    templates = (HabitTemplate.query
                 .filter_by(is_published=True)
                 .order_by(HabitTemplate.is_featured.desc(), HabitTemplate.clone_count.desc())
                 .limit(18).all())

    if request.method == 'POST':
        selected_ids = request.form.getlist('template_ids')
        # Store selection in session for step 2
        from flask import session as flask_session
        flask_session['onboarding_templates'] = [int(i) for i in selected_ids if i.isdigit()]
        return redirect(url_for('user.onboarding_step2'))

    from flask import session as flask_session
    selected = flask_session.get('onboarding_templates', [])
    return render_template('user/onboarding_step1.html',
                           templates=templates, selected=selected)


@user_bp.route('/onboarding/step2', methods=['GET', 'POST'])
@login_required
def onboarding_step2():
    settings = _get_or_create_settings(current_user.id)
    if settings.onboarding_completed:
        return redirect(url_for('user.dashboard'))

    if request.method == 'POST':
        reminder_enabled = request.form.get('reminder_enabled') == '1'
        reminder_time    = request.form.get('reminder_time', '08:00').strip() or '08:00'
        settings.daily_reminder = reminder_enabled
        settings.reminder_time  = reminder_time
        db.session.commit()
        return redirect(url_for('user.onboarding_step3'))

    return render_template('user/onboarding_step2.html', settings=settings)


@user_bp.route('/onboarding/step3', methods=['GET', 'POST'])
@login_required
def onboarding_step3():
    settings = _get_or_create_settings(current_user.id)
    if settings.onboarding_completed:
        return redirect(url_for('user.dashboard'))

    from flask import session as flask_session
    selected_ids = flask_session.get('onboarding_templates', [])
    selected_templates = HabitTemplate.query.filter(
        HabitTemplate.id.in_(selected_ids), HabitTemplate.is_published == True
    ).all() if selected_ids else []

    if request.method == 'POST':
        # Create habits from selected templates (avoid duplicates)
        created = 0
        for tmpl in selected_templates:
            existing = Habit.query.filter_by(
                user_id=current_user.id, title=tmpl.title, is_active=True
            ).first()
            if not existing:
                cat = HabitCategory.query.filter_by(name=tmpl.category).first()
                habit = Habit(
                    user_id=current_user.id, title=tmpl.title,
                    description=tmpl.description,
                    category_id=cat.id if cat else None,
                    frequency=tmpl.frequency, xp_reward=tmpl.xp_reward,
                    start_date=date.today(),
                )
                db.session.add(habit)
                tmpl.clone_count += 1
                created += 1

        # Mark onboarding complete
        settings.onboarding_completed = True
        db.session.commit()

        # Clear session data
        flask_session.pop('onboarding_templates', None)

        # Welcome notification
        from app.models.system import Notification as NotifModel
        notif = NotifModel(
            user_id=current_user.id,
            message=f'Welcome to HabitHero, {current_user.username}! '
                    f'{"You started with " + str(created) + " habit(s). Keep it up!" if created else "You can browse the Habit Library anytime to add habits."}',
            icon='fa-party-horn',
            link='/user/habits',
        )
        db.session.add(notif)
        db.session.commit()

        flash('Welcome to HabitHero! Your journey starts now. 🎉', 'success')
        return redirect(url_for('user.dashboard'))

    return render_template('user/onboarding_step3.html',
                           settings=settings, selected_templates=selected_templates)


@user_bp.route('/onboarding/skip', methods=['POST'])
@login_required
def onboarding_skip():
    """Mark onboarding as completed without adding any habits."""
    settings = _get_or_create_settings(current_user.id)
    settings.onboarding_completed = True
    db.session.commit()
    from flask import session as flask_session
    flask_session.pop('onboarding_templates', None)
    flash('Onboarding skipped. You can add habits from My Habits or the Library anytime.', 'info')
    return redirect(url_for('user.dashboard'))


# ═══════════════════════════════════════════════════════════════════════════════
# NEW FEATURE 2 — LIBRARY: JSON search API for live filtering
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/library/search')
@login_required
def library_search():
    """JSON endpoint: returns filtered habit templates."""
    q        = request.args.get('q', '').strip()
    cat      = request.args.get('cat', '').strip()
    diff     = request.args.get('diff', '').strip()
    freq     = request.args.get('freq', '').strip()
    featured = request.args.get('featured', '').strip()
    sort     = request.args.get('sort', 'popular').strip()

    query = HabitTemplate.query.filter_by(is_published=True)

    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(
                HabitTemplate.title.ilike(like),
                HabitTemplate.description.ilike(like),
                HabitTemplate.category.ilike(like),
                HabitTemplate.tags.ilike(like),
            )
        )
    if cat:
        query = query.filter(HabitTemplate.category == cat)
    if diff:
        query = query.filter_by(difficulty=diff)
    if freq:
        query = query.filter_by(frequency=freq)
    if featured == '1':
        query = query.filter_by(is_featured=True)

    if sort == 'alpha':
        query = query.order_by(HabitTemplate.title.asc())
    elif sort == 'newest':
        query = query.order_by(HabitTemplate.created_at.desc())
    elif sort == 'featured':
        query = query.order_by(HabitTemplate.is_featured.desc(), HabitTemplate.clone_count.desc())
    else:  # popular (default)
        query = query.order_by(HabitTemplate.clone_count.desc(), HabitTemplate.is_featured.desc())

    templates = query.limit(100).all()

    csrf_val = ''
    try:
        from flask_wtf.csrf import generate_csrf
        csrf_val = generate_csrf()
    except Exception:
        pass

    results = []
    for t in templates:
        results.append({
            'id':          t.id,
            'title':       t.title,
            'description': t.description[:100] + ('…' if len(t.description) > 100 else ''),
            'category':    t.category,
            'icon':        t.icon,
            'color':       t.color,
            'frequency':   t.frequency,
            'difficulty':  t.difficulty,
            'xp_reward':   t.xp_reward,
            'clone_count': t.clone_count,
            'is_featured': t.is_featured,
            'customize_url': url_for('user.customize_template', tmpl_id=t.id),
            'clone_url':     url_for('user.clone_template',     tmpl_id=t.id),
        })

    # Categories list for sidebar
    all_cats = db.session.query(HabitTemplate.category).filter_by(is_published=True).distinct().all()
    categories = sorted([c[0] for c in all_cats])

    return jsonify({'templates': results, 'total': len(results),
                    'categories': categories, 'csrf_token': csrf_val})


# ═══════════════════════════════════════════════════════════════════════════════
# NEW FEATURE 3 — JOURNAL: search + mood + date filters
# (replaces the basic journal() route — same URL, now accepts filters)
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/journal/search')
@login_required
def journal_search():
    """Replace the plain journal listing with search+filter support."""
    q         = request.args.get('q', '').strip()
    mood      = request.args.get('mood', '').strip()
    date_range = request.args.get('range', '').strip()
    start_str  = request.args.get('start', '').strip()
    end_str    = request.args.get('end', '').strip()
    sort       = request.args.get('sort', 'newest').strip()
    page       = request.args.get('page', 1, type=int)

    today = date.today()
    query = JournalEntry.query.filter_by(user_id=current_user.id)

    # Text search
    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(
                JournalEntry.title.ilike(like),
                JournalEntry.content.ilike(like),
                JournalEntry.tags.ilike(like),
            )
        )

    # Mood filter
    if mood:
        query = query.filter_by(mood=mood)

    # Date range filter
    if date_range == 'today':
        query = query.filter(JournalEntry.entry_date == today)
    elif date_range == '7':
        query = query.filter(JournalEntry.entry_date >= today - timedelta(days=6))
    elif date_range == '30':
        query = query.filter(JournalEntry.entry_date >= today - timedelta(days=29))
    elif date_range == 'custom' and start_str and end_str:
        try:
            rs = datetime.strptime(start_str, '%Y-%m-%d').date()
            re_d = datetime.strptime(end_str, '%Y-%m-%d').date()
            query = query.filter(JournalEntry.entry_date >= rs,
                                 JournalEntry.entry_date <= re_d)
        except ValueError:
            pass

    # Sort
    if sort == 'oldest':
        query = query.order_by(JournalEntry.entry_date.asc())
    else:
        query = query.order_by(JournalEntry.entry_date.desc())

    # Pagination
    PER_PAGE = 12
    total = query.count()
    entries = query.offset((page - 1) * PER_PAGE).limit(PER_PAGE).all()
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)

    # Mood counts for the filter sidebar
    mood_values = ['happy', 'good', 'neutral', 'sad', 'stressed']
    mood_counts = {}
    for mv in mood_values:
        mood_counts[mv] = JournalEntry.query.filter_by(
            user_id=current_user.id, mood=mv).count()

    if 'application/json' in request.headers.get('Accept', ''):
        return jsonify({
            'total': total,
            'page': page,
            'total_pages': total_pages,
            'entries': [{
                'id':         e.id,
                'title':      e.title or '',
                'content':    e.content[:150] + ('…' if len(e.content) > 150 else ''),
                'mood':       e.mood,
                'tags':       e.tags,
                'entry_date': e.entry_date.isoformat(),
                'edit_url':   url_for('user.journal_edit',   entry_id=e.id),
            } for e in entries]
        })

    return render_template('user/journal.html',
                           entries=entries, q=q, mood=mood,
                           date_range=date_range, start_str=start_str, end_str=end_str,
                           sort=sort, page=page, total=total, total_pages=total_pages,
                           mood_counts=mood_counts)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW FEATURE 4 — FOCUS: complete linked habit after session
# ═══════════════════════════════════════════════════════════════════════════════

@user_bp.route('/focus/<int:session_id>/complete-habit', methods=['POST'])
@login_required
def focus_complete_habit(session_id):
    """Mark the habit linked to a focus session as completed for today."""
    fs = FocusSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()

    today = today_user(current_user)

    if not fs.habit_id:
        return jsonify({'success': False, 'message': 'This session has no linked habit.'})

    habit = Habit.query.filter_by(id=fs.habit_id, user_id=current_user.id).first()
    if not habit:
        return jsonify({'success': False, 'message': 'Linked habit not found.'})

    if not habit.is_scheduled_on(today):
        return jsonify({
            'success': False,
            'message': f'"{habit.title}" is not scheduled for today.',
            'already_done': False,
            'not_scheduled': True,
        })

    # Check if already completed
    existing = HabitLog.query.filter_by(
        user_id=current_user.id, habit_id=habit.id, completed_at=today
    ).first()
    if existing:
        return jsonify({
            'success': False,
            'message': f'"{habit.title}" is already completed for today.',
            'already_done': True,
        })

    # Complete the habit using existing service
    from app.services.habit_service import complete_habit
    success, message = complete_habit(current_user, habit, target_date=today,
                                      note=f'Completed via focus session ({fs.work_minutes}m × {fs.sessions_done})')
    if success:
        fs.habit_completed = True
        db.session.commit()

    return jsonify({
        'success': success,
        'message': message,
        'xp':  current_user.xp,
        'habit_title': habit.title,
        'already_done': False,
    })
