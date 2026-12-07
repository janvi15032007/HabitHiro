from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models import User
from app.models.gamification import Level
from app.forms import LoginForm, RegistrationForm, ForgotPasswordForm, ResetPasswordForm
from app.utils.email import send_password_reset_email
from datetime import datetime, timedelta
import secrets

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Invalid username or password.', 'danger')
            return redirect(url_for('auth.login'))
        if not user.is_active:
            flash('Your account has been suspended. Please contact support.', 'danger')
            return redirect(url_for('auth.login'))
        login_user(user, remember=form.remember.data)
        # Track last login for analytics
        user.last_login = datetime.utcnow()
        db.session.commit()
        next_page = request.args.get('next')
        flash(f'Welcome back, {user.username}!', 'success')
        if user.is_admin():
            return redirect(next_page or url_for('admin.dashboard'))
        return redirect(next_page or url_for('user.dashboard'))
    return render_template('auth/login.html', form=form)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))
    form = RegistrationForm()
    if form.validate_on_submit():
        # Assign starting level
        starter_level = Level.query.order_by(Level.min_xp.asc()).first()
        user = User(
            username=form.username.data,
            email=form.email.data,
            level_id=starter_level.id if starter_level else None
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Account created! Let\'s set up your habits.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        submitted_email = form.email.data.strip().lower()
        user = User.query.filter(db.func.lower(User.email) == submitted_email).first()
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expiry = datetime.utcnow() + timedelta(hours=1)
            db.session.commit()

            reset_url = url_for('auth.reset_password', token=token, _external=True)

            # Send real email delivery synchronously to catch and report delivery status
            sent, msg = send_password_reset_email(user, reset_url, sync=True)
            if sent:
                flash(f'A password reset link has been sent to {user.email}! Please check your inbox (and spam folder).', 'success')
            else:
                flash(f'Could not deliver email: {msg} Temporary Direct Link: {reset_url}', 'warning')
        else:
            flash(f'No account found with email "{form.email.data}". Please verify your registered email address, or create a new account.', 'warning')
        return redirect(url_for('auth.forgot_password'))
    return render_template('auth/forgot_password.html', form=form)


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))
    user = User.query.filter_by(reset_token=token).first()
    if not user or user.reset_token_expiry < datetime.utcnow():
        flash('That reset link is invalid or has expired.', 'danger')
        return redirect(url_for('auth.forgot_password'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.reset_token = None
        user.reset_token_expiry = None
        db.session.commit()
        flash('Your password has been reset. Please log in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/reset_password.html', form=form, token=token)
