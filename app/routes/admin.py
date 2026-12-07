from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, send_file, make_response
from flask_login import login_required, current_user
from app import db
from app.models import User
from app.models.habit import Habit, HabitCategory, HabitLog
from app.models.gamification import Level, Badge, UserBadge, XPLog
from app.models.system import ContactMessage, SiteSetting, Notification
from app.models.extras import JournalEntry, Challenge, UserChallenge, Reward, UserReward, HabitTemplate
from app.forms import (
    AdminUserForm, AdminHabitCategoryForm, AdminBadgeForm,
    AdminLevelForm, SiteSettingForm, AdminReplyForm, AdminChallengeForm,
    AdminRewardForm, AdminHabitTemplateForm
)
from app.utils.decorators import admin_required
from app.utils.helpers import paginate_query, today_user
from datetime import date, timedelta, datetime

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def get_or_create_settings():
    settings = SiteSetting.query.first()
    if not settings:
        settings = SiteSetting()
        db.session.add(settings)
        db.session.commit()
    return settings


# ─── Dashboard ────────────────────────────────────────────────────────────────

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    today = date.today()

    # ── Date range filter ──────────────────────────────────────────────────────
    period     = request.args.get('period', '30')
    start_str  = request.args.get('start', '').strip()
    end_str    = request.args.get('end', '').strip()

    if period == 'custom' and start_str and end_str:
        try:
            range_start = datetime.strptime(start_str, '%Y-%m-%d').date()
            range_end   = datetime.strptime(end_str,   '%Y-%m-%d').date()
        except ValueError:
            range_start, range_end = today - timedelta(days=29), today
    elif period == '7':
        range_start, range_end = today - timedelta(days=6),  today
    elif period == '90':
        range_start, range_end = today - timedelta(days=89), today
    elif period == 'all':
        first = db.session.query(db.func.min(User.created_at)).scalar()
        range_start = first.date() if first else today - timedelta(days=365)
        range_end   = today
    else:  # 30 days (default)
        period = '30'
        range_start, range_end = today - timedelta(days=29), today

    # ── Top-level counts ───────────────────────────────────────────────────────
    total_users       = User.query.filter_by(role='user').count()
    total_habits      = Habit.query.count()
    completed_habits  = HabitLog.query.count()
    active_users      = User.query.filter_by(is_active=True, role='user').count()
    unread_messages   = ContactMessage.query.filter_by(is_read=False).count()

    # ── Week boundaries (Mon–Sun) ──────────────────────────────────────────────
    this_week_start = today - timedelta(days=today.weekday())          # Monday
    last_week_start = this_week_start - timedelta(weeks=1)
    last_week_end   = this_week_start - timedelta(days=1)

    # Users who logged in this week (last_login IS tracked since migration)
    active_this_week = User.query.filter(
        User.role == 'user',
        User.last_login >= datetime.combine(this_week_start, datetime.min.time())
    ).count()

    active_last_week = User.query.filter(
        User.role == 'user',
        User.last_login >= datetime.combine(last_week_start, datetime.min.time()),
        User.last_login <  datetime.combine(this_week_start, datetime.min.time()),
    ).count()

    # New registrations
    new_this_week = User.query.filter(
        User.role == 'user',
        db.func.date(User.created_at) >= this_week_start,
    ).count()
    new_last_week = User.query.filter(
        User.role == 'user',
        db.func.date(User.created_at) >= last_week_start,
        db.func.date(User.created_at) <  this_week_start,
    ).count()

    # Week-over-week activity change %
    wow_change = None
    if active_last_week > 0:
        wow_change = round((active_this_week - active_last_week) / active_last_week * 100)
    elif active_this_week > 0:
        wow_change = 100

    # Retention: users who were active last week AND this week
    # Simple definition: logged in both weeks
    if active_last_week > 0:
        retained = User.query.filter(
            User.role == 'user',
            User.last_login >= datetime.combine(this_week_start, datetime.min.time()),
            # They must also have been active last week — proxy: habit_logs last week
            User.id.in_(
                db.session.query(HabitLog.user_id).filter(
                    HabitLog.completed_at >= last_week_start,
                    HabitLog.completed_at <= last_week_end,
                ).distinct()
            )
        ).count()
        retention_pct = round(retained / active_last_week * 100) if active_last_week > 0 else 0
    else:
        retention_pct = 0

    # ── Charts: registrations + completions over range ─────────────────────────
    days_in_range = (range_end - range_start).days + 1

    # Batch queries
    reg_by_date = dict(db.session.query(
        db.func.date(User.created_at),
        db.func.count(User.id)
    ).filter(
        User.role == 'user',
        db.func.date(User.created_at) >= range_start,
        db.func.date(User.created_at) <= range_end,
    ).group_by(db.func.date(User.created_at)).all())

    comp_by_date = dict(db.session.query(
        HabitLog.completed_at,
        db.func.count(HabitLog.id)
    ).filter(
        HabitLog.completed_at >= range_start,
        HabitLog.completed_at <= range_end,
    ).group_by(HabitLog.completed_at).all())

    login_by_date = dict(db.session.query(
        db.func.date(User.last_login),
        db.func.count(User.id)
    ).filter(
        User.role == 'user',
        User.last_login.isnot(None),
        db.func.date(User.last_login) >= range_start,
        db.func.date(User.last_login) <= range_end,
    ).group_by(db.func.date(User.last_login)).all())

    chart_labels, reg_counts, comp_counts, login_counts = [], [], [], []
    d = range_start
    while d <= range_end:
        if days_in_range > 60:
            chart_labels.append(d.strftime('%b %d'))
        elif days_in_range > 14:
            chart_labels.append(d.strftime('%b %d'))
        else:
            chart_labels.append(d.strftime('%a %d'))
        reg_counts.append(reg_by_date.get(d, 0))
        comp_counts.append(comp_by_date.get(d, 0))
        login_counts.append(login_by_date.get(d, 0))
        d += timedelta(days=1)

    # ── Popular habits ─────────────────────────────────────────────────────────
    # Top 5 most created
    top_created_rows = db.session.query(
        Habit.title,
        db.func.count(Habit.id).label('cnt')
    ).group_by(Habit.title).order_by(db.func.count(Habit.id).desc()).limit(5).all()
    top_created = [{'title': r.title, 'count': r.cnt} for r in top_created_rows]

    # Most popular categories (by number of habits)
    from app.models.habit import HabitCategory
    cat_rows = db.session.query(
        HabitCategory.name, HabitCategory.color,
        db.func.count(Habit.id).label('cnt')
    ).join(Habit, Habit.category_id == HabitCategory.id, isouter=True)\
     .group_by(HabitCategory.id)\
     .order_by(db.func.count(Habit.id).desc()).limit(8).all()
    popular_categories = [{'name': r.name, 'color': r.color, 'count': r.cnt} for r in cat_rows]

    # Top 5 most completed habits
    top_comp_rows = db.session.query(
        Habit.title,
        db.func.count(HabitLog.id).label('cnt')
    ).join(HabitLog, HabitLog.habit_id == Habit.id)\
     .filter(HabitLog.completed_at >= range_start, HabitLog.completed_at <= range_end)\
     .group_by(Habit.id, Habit.title)\
     .order_by(db.func.count(HabitLog.id).desc()).limit(5).all()
    top_completed = [{'title': r.title, 'count': r.cnt} for r in top_comp_rows]

    # Completion rate per habit (eligible = past scheduled days, completed = logs count)
    # Efficient: get all active daily habits and their log counts in range
    habit_rate_rows = db.session.query(
        Habit.id, Habit.title, Habit.frequency,
        Habit.start_date, Habit.end_date,
        db.func.count(HabitLog.id).label('log_count')
    ).outerjoin(
        HabitLog,
        db.and_(HabitLog.habit_id == Habit.id,
                HabitLog.completed_at >= range_start,
                HabitLog.completed_at <= range_end)
    ).filter(
        Habit.is_active == True,
        Habit.frequency == 'daily',   # simplify to daily habits for rate calc
    ).group_by(Habit.id).limit(100).all()

    habit_rates = []
    for row in habit_rate_rows:
        # Eligible days = number of days in range where habit was active
        h_start = row.start_date or range_start
        h_end   = row.end_date   or range_end
        eligible_start = max(range_start, h_start)
        eligible_end   = min(range_end,   h_end)
        eligible = max(0, (eligible_end - eligible_start).days + 1) if eligible_end >= eligible_start else 0
        rate = round(row.log_count / eligible * 100) if eligible > 0 else 0
        habit_rates.append({
            'title': row.title,
            'rate':  rate,
            'completions': row.log_count,
            'eligible': eligible,
        })
    habit_rates.sort(key=lambda x: x['rate'], reverse=True)
    top_rate_habits    = habit_rates[:5]
    bottom_rate_habits = [h for h in reversed(habit_rates) if h['eligible'] >= 3][:5]

    # ── Recent activity ────────────────────────────────────────────────────────
    recent_users = User.query.filter_by(role='user').order_by(User.created_at.desc()).limit(5).all()
    recent_logs  = HabitLog.query.order_by(HabitLog.created_at.desc()).limit(10).all()

    return render_template('admin/dashboard.html',
        # counts
        total_users=total_users, total_habits=total_habits,
        completed_habits=completed_habits, active_users=active_users,
        unread_messages=unread_messages,
        # retention
        active_this_week=active_this_week, active_last_week=active_last_week,
        new_this_week=new_this_week, new_last_week=new_last_week,
        wow_change=wow_change, retention_pct=retention_pct,
        # charts
        chart_labels=chart_labels, reg_counts=reg_counts,
        comp_counts=comp_counts, login_counts=login_counts,
        # popular habits
        top_created=top_created, popular_categories=popular_categories,
        top_completed=top_completed,
        top_rate_habits=top_rate_habits, bottom_rate_habits=bottom_rate_habits,
        # range
        period=period, range_start=range_start, range_end=range_end,
        start_str=start_str, end_str=end_str,
        # recent
        recent_users=recent_users, recent_logs=recent_logs,
    )


# ─── Users ────────────────────────────────────────────────────────────────────

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    q = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    query = User.query.filter_by(role='user')
    if q:
        query = query.filter(
            (User.username.ilike(f'%{q}%')) | (User.email.ilike(f'%{q}%'))
        )
    pagination = paginate_query(query.order_by(User.created_at.desc()), page)
    return render_template('admin/users.html', users=pagination.items, pagination=pagination, q=q)


@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    form = AdminUserForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data, role=form.role.data)
        user.set_password(form.password.data)
        user.is_active = form.is_active.data
        db.session.add(user)
        db.session.commit()
        flash('User created.', 'success')
        return redirect(url_for('admin.users'))
    return render_template('admin/user_form.html', form=form, title='Add User')


@admin_bp.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = AdminUserForm(obj=user)
    if form.validate_on_submit():
        user.username = form.username.data
        user.email = form.email.data
        user.role = form.role.data
        user.is_active = form.is_active.data
        if form.password.data:
            user.set_password(form.password.data)
        db.session.commit()
        flash('User updated.', 'success')
        return redirect(url_for('admin.users'))
    return render_template('admin/user_form.html', form=form, title='Edit User', user=user)


@admin_bp.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash('User deleted.', 'info')
    return redirect(url_for('admin.users'))


@admin_bp.route('/users/<int:user_id>/suspend', methods=['POST'])
@login_required
@admin_required
def suspend_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    state = 'activated' if user.is_active else 'suspended'
    flash(f'User {state}.', 'info')
    return redirect(url_for('admin.users'))


# ─── Habits ───────────────────────────────────────────────────────────────────

@admin_bp.route('/habits')
@login_required
@admin_required
def habits():
    page       = request.args.get('page', 1, type=int)
    q          = request.args.get('q', '').strip()
    cat_filter = request.args.get('category', type=int)
    freq_filter = request.args.get('frequency', '').strip()
    user_filter = request.args.get('user_id', type=int)
    status_filter = request.args.get('status', '').strip()

    query = Habit.query
    if q:
        query = query.filter(Habit.title.ilike(f'%{q}%'))
    if cat_filter:
        query = query.filter_by(category_id=cat_filter)
    if freq_filter:
        query = query.filter_by(frequency=freq_filter)
    if user_filter:
        query = query.filter_by(user_id=user_filter)
    if status_filter == 'active':
        query = query.filter_by(is_active=True)
    elif status_filter == 'inactive':
        query = query.filter_by(is_active=False)

    pagination = paginate_query(query.order_by(Habit.created_at.desc()), page)
    categories = HabitCategory.query.order_by(HabitCategory.name).all()
    all_users  = User.query.filter_by(role='user').order_by(User.username).all()
    return render_template('admin/habits.html',
        habits=pagination.items, pagination=pagination,
        q=q, cat_filter=cat_filter, freq_filter=freq_filter,
        user_filter=user_filter, status_filter=status_filter,
        categories=categories, all_users=all_users)


@admin_bp.route('/habits/<int:habit_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_habit(habit_id):
    habit = Habit.query.get_or_404(habit_id)
    db.session.delete(habit)
    db.session.commit()
    flash('Habit deleted.', 'info')
    return redirect(url_for('admin.habits'))


# ─── Categories ───────────────────────────────────────────────────────────────

@admin_bp.route('/categories')
@login_required
@admin_required
def categories():
    cats = HabitCategory.query.all()
    form = AdminHabitCategoryForm()
    return render_template('admin/categories.html', categories=cats, form=form)


@admin_bp.route('/categories/add', methods=['POST'])
@login_required
@admin_required
def add_category():
    form = AdminHabitCategoryForm()
    if form.validate_on_submit():
        cat = HabitCategory(
            name=form.name.data,
            icon=form.icon.data,
            color=form.color.data,
            is_active=bool(form.is_active.data)
        )
        db.session.add(cat)
        db.session.commit()
        flash('Category added.', 'success')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/categories/<int:cat_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_category(cat_id):
    cat = HabitCategory.query.get_or_404(cat_id)
    # Check if any habits use this category
    if cat.habits.count() > 0:
        flash(f'Cannot delete: {cat.habits.count()} habit(s) use this category. Reassign them first.', 'danger')
        return redirect(url_for('admin.categories'))
    db.session.delete(cat)
    db.session.commit()
    flash('Category deleted.', 'info')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/categories/<int:cat_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_category(cat_id):
    cat  = HabitCategory.query.get_or_404(cat_id)
    form = AdminHabitCategoryForm()
    if form.validate_on_submit():
        # Check for duplicate name (excluding self)
        existing = HabitCategory.query.filter(
            HabitCategory.name == form.name.data,
            HabitCategory.id != cat_id
        ).first()
        if existing:
            flash(f'A category named "{form.name.data}" already exists.', 'danger')
            return redirect(url_for('admin.categories'))
        cat.name      = form.name.data
        cat.icon      = form.icon.data
        cat.color     = form.color.data
        cat.is_active = bool(form.is_active.data)
        db.session.commit()
        flash('Category updated.', 'success')
    else:
        flash('Fix form errors.', 'danger')
    return redirect(url_for('admin.categories'))


# ─── Badges ───────────────────────────────────────────────────────────────────

@admin_bp.route('/badges')
@login_required
@admin_required
def badges():
    all_badges = Badge.query.all()
    form = AdminBadgeForm()
    return render_template('admin/badges.html', badges=all_badges, form=form)


@admin_bp.route('/badges/add', methods=['POST'])
@login_required
@admin_required
def add_badge():
    form = AdminBadgeForm()
    if form.validate_on_submit():
        badge = Badge(
            name=form.name.data, description=form.description.data,
            icon=form.icon.data, color=form.color.data,
            condition_type=form.condition_type.data,
            condition_value=form.condition_value.data,
            is_active=bool(form.is_active.data)
        )
        db.session.add(badge)
        db.session.commit()
        flash('Badge created.', 'success')
    return redirect(url_for('admin.badges'))


@admin_bp.route('/badges/<int:badge_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_badge(badge_id):
    badge = Badge.query.get_or_404(badge_id)
    if badge.user_badges.count() > 0:
        flash(f'Cannot delete: {badge.user_badges.count()} user(s) have earned this badge. Earned history is preserved.', 'warning')
        return redirect(url_for('admin.badges'))
    db.session.delete(badge)
    db.session.commit()
    flash('Badge deleted.', 'info')
    return redirect(url_for('admin.badges'))


@admin_bp.route('/badges/<int:badge_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_badge(badge_id):
    badge = Badge.query.get_or_404(badge_id)
    form  = AdminBadgeForm(obj=badge)
    if form.validate_on_submit():
        badge.name            = form.name.data
        badge.description     = form.description.data
        badge.icon            = form.icon.data
        badge.color           = form.color.data
        badge.condition_type  = form.condition_type.data
        badge.condition_value = form.condition_value.data
        badge.is_active       = bool(form.is_active.data)
        db.session.commit()
        flash('Badge updated.', 'success')
        return redirect(url_for('admin.badges'))
    return render_template('admin/badge_edit.html', form=form, badge=badge)


# ─── Levels ───────────────────────────────────────────────────────────────────

@admin_bp.route('/levels')
@login_required
@admin_required
def levels():
    all_levels = Level.query.order_by(Level.min_xp.asc()).all()
    form = AdminLevelForm()
    return render_template('admin/levels.html', levels=all_levels, form=form)


@admin_bp.route('/levels/add', methods=['POST'])
@login_required
@admin_required
def add_level():
    form = AdminLevelForm()
    if form.validate_on_submit():
        level = Level(
            name=form.name.data, min_xp=form.min_xp.data,
            max_xp=form.max_xp.data, badge_icon=form.badge_icon.data,
            color=form.color.data,
            is_active=bool(form.is_active.data)
        )
        db.session.add(level)
        db.session.commit()
        flash('Level created.', 'success')
    return redirect(url_for('admin.levels'))


@admin_bp.route('/levels/<int:level_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_level(level_id):
    level = Level.query.get_or_404(level_id)
    if level.users.count() > 0:
        flash(f'Cannot delete: {level.users.count()} user(s) are at this level.', 'danger')
        return redirect(url_for('admin.levels'))
    db.session.delete(level)
    db.session.commit()
    flash('Level deleted.', 'info')
    return redirect(url_for('admin.levels'))


@admin_bp.route('/levels/<int:level_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_level(level_id):
    level = Level.query.get_or_404(level_id)
    form  = AdminLevelForm(obj=level)
    if form.validate_on_submit():
        if form.max_xp.data <= form.min_xp.data:
            flash('Max XP must be greater than Min XP.', 'danger')
            return redirect(url_for('admin.levels'))
        level.name       = form.name.data
        level.min_xp     = form.min_xp.data
        level.max_xp     = form.max_xp.data
        level.badge_icon = form.badge_icon.data
        level.color      = form.color.data
        level.is_active  = bool(form.is_active.data)
        db.session.commit()
        flash('Level updated.', 'success')
        return redirect(url_for('admin.levels'))
    return render_template('admin/level_edit.html', form=form, level=level)


# ─── Analytics ────────────────────────────────────────────────────────────────

@admin_bp.route('/analytics')
@login_required
@admin_required
def analytics():
    total_users = User.query.count()
    total_habits = Habit.query.count()
    total_completions = HabitLog.query.count()
    total_xp = db.session.query(db.func.sum(XPLog.amount)).scalar() or 0

    labels, reg_counts, comp_counts = [], [], []
    for i in range(29, -1, -1):
        d = date.today() - timedelta(days=i)
        labels.append(d.strftime('%b %d'))
        reg_counts.append(User.query.filter(db.func.date(User.created_at) == d).count())
        comp_counts.append(HabitLog.query.filter(db.func.date(HabitLog.created_at) == d).count())

    return render_template('admin/analytics.html',
        total_users=total_users, total_habits=total_habits,
        total_completions=total_completions, total_xp=total_xp,
        labels=labels, reg_counts=reg_counts, comp_counts=comp_counts
    )


# ─── Reports ──────────────────────────────────────────────────────────────────

@admin_bp.route('/reports')
@login_required
@admin_required
def reports():
    # Date range filter
    start_str = request.args.get('start', '').strip()
    end_str   = request.args.get('end', '').strip()
    today = today_user()
    try:
        range_start = datetime.strptime(start_str, '%Y-%m-%d').date() if start_str else today - timedelta(days=29)
        range_end   = datetime.strptime(end_str,   '%Y-%m-%d').date() if end_str   else today
        if range_end < range_start:
            range_end = range_start
    except ValueError:
        range_start, range_end = today - timedelta(days=29), today

    users = User.query.filter_by(role='user').all()

    # Query top users safely without group_by / only_full_group_by issues
    top_pairs = db.session.query(
        HabitLog.user_id,
        db.func.count(HabitLog.id).label('completions')
    ).filter(
        HabitLog.completed_at >= range_start,
        HabitLog.completed_at <= range_end
    ).group_by(HabitLog.user_id)\
     .order_by(db.func.count(HabitLog.id).desc())\
     .limit(10).all()

    user_ids = [uid for uid, _ in top_pairs]
    user_map = {u.id: u for u in User.query.filter(User.id.in_(user_ids), User.role == 'user').all()} if user_ids else {}
    top_users = [(user_map[uid], count) for uid, count in top_pairs if uid in user_map]

    # Daily completions for chart: fetch in a single grouped query
    counts_by_date = dict(
        db.session.query(
            HabitLog.completed_at,
            db.func.count(HabitLog.id)
        ).filter(
            HabitLog.completed_at >= range_start,
            HabitLog.completed_at <= range_end
        ).group_by(HabitLog.completed_at).all()
    )

    daily_labels, daily_counts = [], []
    d = range_start
    while d <= range_end:
        daily_labels.append(d.strftime('%b %d'))
        daily_counts.append(counts_by_date.get(d, 0))
        d += timedelta(days=1)

    return render_template('admin/reports.html',
        users=users, top_users=top_users,
        range_start=range_start, range_end=range_end,
        daily_labels=daily_labels, daily_counts=daily_counts,
        preset_urls=[
            ('7d',  url_for('admin.reports', start=(today - timedelta(days=6)).isoformat(),  end=today.isoformat())),
            ('30d', url_for('admin.reports', start=(today - timedelta(days=29)).isoformat(), end=today.isoformat())),
            ('90d', url_for('admin.reports', start=(today - timedelta(days=89)).isoformat(), end=today.isoformat())),
        ])


@admin_bp.route('/reports/export')
@login_required
@admin_required
def reports_export():
    """Export habit completion report data as CSV."""
    import csv, io
    start_str = request.args.get('start', '').strip()
    end_str   = request.args.get('end', '').strip()
    today = today_user()
    try:
        range_start = datetime.strptime(start_str, '%Y-%m-%d').date() if start_str else today - timedelta(days=29)
        range_end   = datetime.strptime(end_str,   '%Y-%m-%d').date() if end_str   else today
    except ValueError:
        range_start, range_end = today - timedelta(days=29), today

    logs = HabitLog.query.filter(
        HabitLog.completed_at >= range_start,
        HabitLog.completed_at <= range_end
    ).order_by(HabitLog.completed_at.desc()).all()

    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['Date', 'User', 'Email', 'Habit', 'XP Earned', 'Notes'])
    for log in logs:
        username = log.user.username if log.user else 'Unknown'
        email = log.user.email if log.user else ''
        habit_title = log.habit.title if log.habit else 'Unknown'
        cw.writerow([log.completed_at, username, email, habit_title, log.xp_earned, log.notes])

    output = make_response(si.getvalue())
    filename = f"admin_report_{range_start}_to_{range_end}.csv"
    output.headers['Content-Disposition'] = f'attachment; filename={filename}'
    output.headers['Content-Type'] = 'text/csv'
    return output


# ─── Contact Messages ─────────────────────────────────────────────────────────

@admin_bp.route('/messages')
@login_required
@admin_required
def messages():
    page = request.args.get('page', 1, type=int)
    q = request.args.get('q', '')
    query = ContactMessage.query
    if q:
        query = query.filter(
            (ContactMessage.name.ilike(f'%{q}%')) |
            (ContactMessage.email.ilike(f'%{q}%')) |
            (ContactMessage.subject.ilike(f'%{q}%'))
        )
    pagination = paginate_query(query.order_by(ContactMessage.created_at.desc()), page)
    return render_template('admin/messages.html',
        messages=pagination.items, pagination=pagination, q=q)


@admin_bp.route('/messages/<int:msg_id>')
@login_required
@admin_required
def view_message(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    msg.is_read = True
    db.session.commit()
    form = AdminReplyForm()
    return render_template('admin/message_detail.html', msg=msg, form=form)


@admin_bp.route('/messages/<int:msg_id>/reply', methods=['POST'])
@login_required
@admin_required
def reply_message(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    form = AdminReplyForm()
    if form.validate_on_submit():
        msg.reply_text = form.reply_text.data
        msg.replied_at = datetime.utcnow()
        db.session.commit()
        flash('Reply saved.', 'success')
    return redirect(url_for('admin.view_message', msg_id=msg_id))


@admin_bp.route('/messages/<int:msg_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_message(msg_id):
    msg = ContactMessage.query.get_or_404(msg_id)
    db.session.delete(msg)
    db.session.commit()
    flash('Message deleted.', 'info')
    return redirect(url_for('admin.messages'))


# ─── Settings ─────────────────────────────────────────────────────────────────

@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def settings():
    setting = get_or_create_settings()
    form = SiteSettingForm(obj=setting)
    if form.validate_on_submit():
        setting.site_name = form.site_name.data
        setting.contact_email = form.contact_email.data
        setting.contact_phone = form.contact_phone.data
        setting.contact_address = form.contact_address.data
        setting.footer_text = form.footer_text.data
        db.session.commit()
        flash('Settings saved.', 'success')
        return redirect(url_for('admin.settings'))
    return render_template('admin/settings.html', form=form, setting=setting)


# ─── Admins ───────────────────────────────────────────────────────────────────

@admin_bp.route('/admins')
@login_required
@admin_required
def admins():
    all_admins = User.query.filter_by(role='admin').all()
    return render_template('admin/admins.html', admins=all_admins)


# ─── Journal ──────────────────────────────────────────────────────────────────

@admin_bp.route('/journals')
@login_required
@admin_required
def journals():
    page = request.args.get('page', 1, type=int)
    q    = request.args.get('q', '').strip()
    user_filter = request.args.get('user_id', type=int)
    mood_filter = request.args.get('mood', '').strip()

    query = JournalEntry.query.join(User, JournalEntry.user_id == User.id)

    if q:
        query = query.filter(
            JournalEntry.title.ilike(f'%{q}%') |
            JournalEntry.content.ilike(f'%{q}%') |
            JournalEntry.tags.ilike(f'%{q}%')
        )
    if user_filter:
        query = query.filter(JournalEntry.user_id == user_filter)
    if mood_filter:
        query = query.filter(JournalEntry.mood == mood_filter)

    pagination = paginate_query(
        query.order_by(JournalEntry.created_at.desc()), page
    )
    all_users = User.query.filter_by(role='user').order_by(User.username).all()

    # Stats
    total_entries  = JournalEntry.query.count()
    total_today    = JournalEntry.query.filter(
        db.func.date(JournalEntry.created_at) == date.today()
    ).count()
    mood_counts = db.session.query(
        JournalEntry.mood, db.func.count(JournalEntry.id)
    ).group_by(JournalEntry.mood).all()

    return render_template('admin/journals.html',
        entries=pagination.items,
        pagination=pagination,
        q=q,
        all_users=all_users,
        user_filter=user_filter,
        mood_filter=mood_filter,
        total_entries=total_entries,
        total_today=total_today,
        mood_counts=dict(mood_counts),
    )


@admin_bp.route('/journals/<int:entry_id>')
@login_required
@admin_required
def view_journal(entry_id):
    entry = JournalEntry.query.get_or_404(entry_id)
    return render_template('admin/journal_detail.html', entry=entry)


@admin_bp.route('/journals/<int:entry_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_journal(entry_id):
    entry = JournalEntry.query.get_or_404(entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash('Journal entry deleted.', 'info')
    return redirect(url_for('admin.journals'))


# ─── Challenges (Admin) ────────────────────────────────────────────────────────

@admin_bp.route('/challenges')
@login_required
@admin_required
def challenges():
    challenges = Challenge.query.order_by(Challenge.created_at.desc()).all()
    form = AdminChallengeForm()
    return render_template('admin/challenges.html', challenges=challenges, form=form)


@admin_bp.route('/challenges/add', methods=['POST'])
@login_required
@admin_required
def add_challenge():
    form = AdminChallengeForm()
    if form.validate_on_submit():
        ch = Challenge(
            title=form.title.data,
            description=form.description.data,
            icon=form.icon.data or 'fa-trophy',
            color=form.color.data or '#6366f1',
            challenge_type=form.challenge_type.data,
            target_count=form.target_count.data,
            target_unit=form.target_unit.data,
            xp_reward=form.xp_reward.data,
            start_date=form.start_date.data or None,
            end_date=form.end_date.data or None,
            is_active=form.is_active.data,
        )
        db.session.add(ch)
        db.session.commit()
        flash('Challenge created.', 'success')
    else:
        flash('Please fix form errors.', 'danger')
    return redirect(url_for('admin.challenges'))


@admin_bp.route('/challenges/<int:ch_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_challenge(ch_id):
    ch = Challenge.query.get_or_404(ch_id)
    form = AdminChallengeForm(obj=ch)
    if form.validate_on_submit():
        ch.title          = form.title.data
        ch.description    = form.description.data
        ch.icon           = form.icon.data or 'fa-trophy'
        ch.color          = form.color.data or '#6366f1'
        ch.challenge_type = form.challenge_type.data
        ch.target_count   = form.target_count.data
        ch.target_unit    = form.target_unit.data
        ch.xp_reward      = form.xp_reward.data
        ch.start_date     = form.start_date.data or None
        ch.end_date       = form.end_date.data or None
        ch.is_active      = form.is_active.data
        db.session.commit()
        flash('Challenge updated.', 'success')
        return redirect(url_for('admin.challenges'))
    return render_template('admin/challenge_form.html', form=form, challenge=ch)


@admin_bp.route('/challenges/<int:ch_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_challenge(ch_id):
    ch = Challenge.query.get_or_404(ch_id)
    ch.is_active = not ch.is_active
    db.session.commit()
    state = 'activated' if ch.is_active else 'deactivated'
    flash(f'Challenge {state}.', 'info')
    return redirect(url_for('admin.challenges'))


@admin_bp.route('/challenges/<int:ch_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_challenge(ch_id):
    ch = Challenge.query.get_or_404(ch_id)
    # Preserve: only allow deletion if no participants
    participant_count = ch.participants.count()
    if participant_count > 0:
        flash(f'Cannot delete: {participant_count} user(s) have joined. Deactivate instead.', 'danger')
        return redirect(url_for('admin.challenges'))
    db.session.delete(ch)
    db.session.commit()
    flash('Challenge deleted.', 'info')
    return redirect(url_for('admin.challenges'))


# ─── Rewards (Admin) ───────────────────────────────────────────────────────────

@admin_bp.route('/rewards')
@login_required
@admin_required
def rewards():
    q          = request.args.get('q', '').strip()
    cat_filter = request.args.get('category', '').strip()
    status     = request.args.get('status', '')
    page       = request.args.get('page', 1, type=int)

    query = Reward.query
    if q:          query = query.filter(Reward.name.ilike(f'%{q}%'))
    if cat_filter: query = query.filter_by(category=cat_filter)
    if status == 'active':   query = query.filter_by(is_active=True)
    if status == 'inactive': query = query.filter_by(is_active=False)

    pagination = paginate_query(query.order_by(Reward.created_at.desc()), page)
    categories = db.session.query(Reward.category).distinct().all()
    categories = sorted([c[0] for c in categories])
    form = AdminRewardForm()
    return render_template('admin/rewards.html',
                           rewards=pagination.items, pagination=pagination,
                           form=form, q=q, categories=categories,
                           cat_filter=cat_filter, status=status)


@admin_bp.route('/rewards/add', methods=['POST'])
@login_required
@admin_required
def add_reward():
    form = AdminRewardForm()
    if form.validate_on_submit():
        r = Reward(
            name=form.name.data,
            description=form.description.data,
            icon=form.icon.data or 'fa-gift',
            color=form.color.data or '#f59e0b',
            category=form.category.data or 'General',
            xp_cost=form.xp_cost.data,
            stock=form.stock.data,
            start_date=form.start_date.data or None,
            end_date=form.end_date.data or None,
            is_active=form.is_active.data,
        )
        db.session.add(r)
        db.session.commit()
        flash('Reward created.', 'success')
    else:
        flash('Fix the form errors.', 'danger')
    return redirect(url_for('admin.rewards'))


@admin_bp.route('/rewards/<int:reward_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_reward(reward_id):
    r    = Reward.query.get_or_404(reward_id)
    form = AdminRewardForm(obj=r)
    if form.validate_on_submit():
        r.name        = form.name.data
        r.description = form.description.data
        r.icon        = form.icon.data or 'fa-gift'
        r.color       = form.color.data or '#f59e0b'
        r.category    = form.category.data or 'General'
        r.xp_cost     = form.xp_cost.data
        r.stock       = form.stock.data
        r.start_date  = form.start_date.data or None
        r.end_date    = form.end_date.data or None
        r.is_active   = form.is_active.data
        db.session.commit()
        flash('Reward updated.', 'success')
        return redirect(url_for('admin.rewards'))
    return render_template('admin/reward_form.html', form=form, reward=r)


@admin_bp.route('/rewards/<int:reward_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_reward(reward_id):
    r = Reward.query.get_or_404(reward_id)
    r.is_active = not r.is_active
    db.session.commit()
    flash(f'Reward {"activated" if r.is_active else "deactivated"}.', 'info')
    return redirect(url_for('admin.rewards'))


@admin_bp.route('/rewards/<int:reward_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_reward(reward_id):
    r = Reward.query.get_or_404(reward_id)
    if r.redemptions.count() > 0:
        flash('Cannot delete: users have already redeemed this reward. Deactivate instead.', 'danger')
        return redirect(url_for('admin.rewards'))
    db.session.delete(r)
    db.session.commit()
    flash('Reward deleted.', 'info')
    return redirect(url_for('admin.rewards'))


@admin_bp.route('/rewards/<int:reward_id>/redemptions')
@login_required
@admin_required
def reward_redemptions(reward_id):
    r = Reward.query.get_or_404(reward_id)
    redemptions = UserReward.query.filter_by(reward_id=reward_id)\
                    .order_by(UserReward.redeemed_at.desc()).all()
    return render_template('admin/reward_redemptions.html', reward=r, redemptions=redemptions)


# ─── Habit Library (Admin) ─────────────────────────────────────────────────────

@admin_bp.route('/library')
@login_required
@admin_required
def library():
    q          = request.args.get('q', '').strip()
    cat_filter = request.args.get('category', '').strip()
    diff       = request.args.get('difficulty', '').strip()
    status     = request.args.get('status', '')
    page       = request.args.get('page', 1, type=int)

    query = HabitTemplate.query
    if q:          query = query.filter(HabitTemplate.title.ilike(f'%{q}%'))
    if cat_filter: query = query.filter_by(category=cat_filter)
    if diff:       query = query.filter_by(difficulty=diff)
    if status == 'published':   query = query.filter_by(is_published=True)
    if status == 'unpublished': query = query.filter_by(is_published=False)

    pagination = paginate_query(query.order_by(HabitTemplate.is_featured.desc(),
                                               HabitTemplate.clone_count.desc()), page)
    categories = db.session.query(HabitTemplate.category).distinct().all()
    categories = sorted([c[0] for c in categories])
    form = AdminHabitTemplateForm()
    return render_template('admin/library.html',
                           templates=pagination.items, pagination=pagination,
                           form=form, q=q, categories=categories,
                           cat_filter=cat_filter, diff=diff, status=status)


@admin_bp.route('/library/add', methods=['POST'])
@login_required
@admin_required
def add_template():
    form = AdminHabitTemplateForm()
    if form.validate_on_submit():
        t = HabitTemplate(
            title=form.title.data, description=form.description.data,
            category=form.category.data, icon=form.icon.data or 'fa-star',
            color=form.color.data or '#6366f1', frequency=form.frequency.data,
            xp_reward=form.xp_reward.data, difficulty=form.difficulty.data,
            tags=form.tags.data, is_featured=form.is_featured.data,
            is_published=form.is_published.data,
        )
        db.session.add(t)
        db.session.commit()
        flash('Template created.', 'success')
    else:
        flash('Fix form errors.', 'danger')
    return redirect(url_for('admin.library'))


@admin_bp.route('/library/<int:tmpl_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_template(tmpl_id):
    t    = HabitTemplate.query.get_or_404(tmpl_id)
    form = AdminHabitTemplateForm(obj=t)
    if form.validate_on_submit():
        t.title       = form.title.data
        t.description = form.description.data
        t.category    = form.category.data
        t.icon        = form.icon.data or 'fa-star'
        t.color       = form.color.data or '#6366f1'
        t.frequency   = form.frequency.data
        t.xp_reward   = form.xp_reward.data
        t.difficulty  = form.difficulty.data
        t.tags        = form.tags.data
        t.is_featured = form.is_featured.data
        t.is_published = form.is_published.data
        # NOTE: existing user habits cloned from this template are NOT modified
        db.session.commit()
        flash('Template updated.', 'success')
        return redirect(url_for('admin.library'))
    return render_template('admin/template_form.html', form=form, template=t)


@admin_bp.route('/library/<int:tmpl_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_template(tmpl_id):
    t = HabitTemplate.query.get_or_404(tmpl_id)
    t.is_published = not t.is_published
    db.session.commit()
    flash(f'Template {"published" if t.is_published else "unpublished"}.', 'info')
    return redirect(url_for('admin.library'))


@admin_bp.route('/library/<int:tmpl_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_template(tmpl_id):
    t = HabitTemplate.query.get_or_404(tmpl_id)
    db.session.delete(t)
    db.session.commit()
    flash('Template deleted.', 'info')
    return redirect(url_for('admin.library'))


# ─── Deactivate / Activate toggles ───────────────────────────────────────────

@admin_bp.route('/categories/<int:cat_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_category(cat_id):
    cat = HabitCategory.query.get_or_404(cat_id)
    cat.is_active = not cat.is_active
    db.session.commit()
    state = 'activated' if cat.is_active else 'deactivated'
    flash(f'Category "{cat.name}" {state}.', 'info')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/badges/<int:badge_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_badge(badge_id):
    badge = Badge.query.get_or_404(badge_id)
    badge.is_active = not badge.is_active
    db.session.commit()
    state = 'activated' if badge.is_active else 'deactivated'
    flash(f'Badge "{badge.name}" {state}. Existing earned badges are preserved.', 'info')
    return redirect(url_for('admin.badges'))


@admin_bp.route('/levels/<int:level_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_level(level_id):
    level = Level.query.get_or_404(level_id)
    level.is_active = not level.is_active
    db.session.commit()
    state = 'activated' if level.is_active else 'deactivated'
    flash(f'Level "{level.name}" {state}.', 'info')
    return redirect(url_for('admin.levels'))
