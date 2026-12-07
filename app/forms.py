from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    StringField, PasswordField, BooleanField, SelectField,
    TextAreaField, SubmitField, IntegerField, HiddenField,
    DateField, SelectMultipleField
)
from wtforms.validators import (
    DataRequired, Email, Length, EqualTo, ValidationError,
    Optional, NumberRange, URL
)
from wtforms.widgets import CheckboxInput, ListWidget
from app.models import User


# ─── Auth Forms ──────────────────────────────────────────────────────────────

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Log In')


class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Create Account')

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('That username is already taken.')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('That email is already registered.')


class ForgotPasswordForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Send Reset Link')


class ResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Reset Password')


# ─── Habit Forms ──────────────────────────────────────────────────────────────

class MultiCheckboxField(SelectMultipleField):
    """Multi-checkbox field for weekday selection."""
    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class HabitForm(FlaskForm):
    title = StringField('Habit Title', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('Description', validators=[Optional(), Length(max=500)])
    category_id = SelectField('Category', coerce=int, validators=[Optional()])
    frequency = SelectField('Frequency', choices=[
        ('daily', 'Daily'),
        ('weekly', 'Weekly (once per week)'),
        ('weekdays', 'Selected Days of the Week'),
    ], validators=[DataRequired()])
    weekdays = MultiCheckboxField('Days of the Week', choices=[
        ('0', 'Mon'), ('1', 'Tue'), ('2', 'Wed'),
        ('3', 'Thu'), ('4', 'Fri'), ('5', 'Sat'), ('6', 'Sun'),
    ], validators=[Optional()])
    start_date = DateField('Start Date', validators=[Optional()], format='%Y-%m-%d')
    end_date   = DateField('End Date',   validators=[Optional()], format='%Y-%m-%d')
    xp_reward = IntegerField('XP Reward', validators=[NumberRange(min=1, max=100)], default=10)
    submit = SubmitField('Save Habit')

    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date cannot be earlier than start date.')

    def validate_start_date(self, field):
        """
        Only block past start dates on creation (new habit).
        When editing an existing habit the start_date may already be in the past
        and should not be re-validated unless the user actively changes it.
        The route passes habit_id=None for new habits and habit_id=<int> for edits.
        """
        from datetime import date as _date
        # allow_past is set by the route for edit mode
        if getattr(self, '_allow_past_start', False):
            return
        if field.data and field.data < _date.today():
            raise ValidationError('Start date cannot be in the past.')


# ─── Profile Forms ────────────────────────────────────────────────────────────

class ProfileForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    bio = TextAreaField('Bio', validators=[Optional(), Length(max=300)])
    avatar = FileField('Profile Photo', validators=[
        Optional(),
        FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'webp'], 'Images only.')
    ])
    submit = SubmitField('Update Profile')


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('Change Password')


# ─── Contact Form ─────────────────────────────────────────────────────────────

class ContactForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired(), Length(max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    subject = StringField('Subject', validators=[Optional(), Length(max=255)])
    message = TextAreaField('Message', validators=[DataRequired(), Length(min=10, max=2000)])
    submit = SubmitField('Send Message')


# ─── Admin Forms ──────────────────────────────────────────────────────────────

class AdminUserForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[Optional(), Length(min=6)])
    role = SelectField('Role', choices=[('user', 'User'), ('admin', 'Admin')])
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save')


class AdminHabitCategoryForm(FlaskForm):
    name = StringField('Category Name', validators=[DataRequired(), Length(max=50)])
    icon = StringField('Font Awesome Icon Class', validators=[DataRequired()], default='fa-star')
    color = StringField('Color (hex)', validators=[DataRequired()], default='#6366f1')
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save Category')


class AdminBadgeForm(FlaskForm):
    name = StringField('Badge Name', validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('Description', validators=[Optional()])
    icon = StringField('Icon Class', validators=[DataRequired()], default='fa-award')
    color = StringField('Color (hex)', default='#f59e0b')
    condition_type = SelectField('Condition Type', choices=[
        ('streak', 'Streak Days'),
        ('completions', 'Total Completions'),
        ('level', 'Reached Level'),
        ('xp', 'Total XP')
    ])
    condition_value = IntegerField('Condition Value', validators=[NumberRange(min=1)])
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save Badge')


class AdminLevelForm(FlaskForm):
    name = StringField('Level Name', validators=[DataRequired(), Length(max=50)])
    min_xp = IntegerField('Min XP', validators=[NumberRange(min=0)])
    max_xp = IntegerField('Max XP', validators=[NumberRange(min=1)])
    badge_icon = StringField('Icon Class', default='fa-star')
    color = StringField('Color (hex)', default='#6366f1')
    is_active = BooleanField('Active', default=True)
    submit = SubmitField('Save Level')


class SiteSettingForm(FlaskForm):
    site_name = StringField('Site Name', validators=[DataRequired(), Length(max=100)])
    contact_email = StringField('Contact Email', validators=[DataRequired(), Email()])
    contact_phone = StringField('Contact Phone', validators=[Optional(), Length(max=20)])
    contact_address = TextAreaField('Address', validators=[Optional()])
    footer_text = TextAreaField('Footer Text', validators=[Optional()])
    submit = SubmitField('Save Settings')


class AdminReplyForm(FlaskForm):
    reply_text = TextAreaField('Reply', validators=[DataRequired()])
    submit = SubmitField('Send Reply')


# ─── Journal Form ─────────────────────────────────────────────────────────────

class JournalForm(FlaskForm):
    title   = StringField('Title', validators=[Optional(), Length(max=150)])
    content = TextAreaField('Content', validators=[DataRequired(), Length(min=1, max=5000)])
    mood    = SelectField('Mood', choices=[
        ('happy',   '😄 Happy'),
        ('good',    '🙂 Good'),
        ('neutral', '😐 Neutral'),
        ('sad',     '😔 Sad'),
        ('stressed','😤 Stressed'),
    ])
    tags    = StringField('Tags', validators=[Optional(), Length(max=255)])
    submit  = SubmitField('Save Entry')


# ─── Mood Tracker Form ────────────────────────────────────────────────────────

class MoodForm(FlaskForm):
    mood = SelectField('How are you feeling?', choices=[
        ('great', '😄 Great'),
        ('good',  '🙂 Good'),
        ('okay',  '😐 Okay'),
        ('bad',   '😔 Bad'),
        ('awful', '😣 Awful'),
    ])
    mood_score = SelectField('Score', choices=[
        ('5','5 – Excellent'), ('4','4 – Good'), ('3','3 – Okay'),
        ('2','2 – Bad'), ('1','1 – Awful')
    ], coerce=int)
    note   = StringField('Note (optional)', validators=[Optional(), Length(max=255)])
    submit = SubmitField('Log Mood')


# ─── User Settings Form ───────────────────────────────────────────────────────

class UserSettingsForm(FlaskForm):
    theme               = SelectField('Theme', choices=[('light','Light'),('dark','Dark'),('auto','Auto')])
    email_notifications = BooleanField('Email Notifications')
    daily_reminder      = BooleanField('Daily Reminder')
    reminder_time       = StringField('Reminder Time', validators=[Optional()])
    pomodoro_work_mins  = IntegerField('Focus Duration (mins)',  validators=[NumberRange(min=5, max=90)],  default=25)
    pomodoro_break_mins = IntegerField('Short Break (mins)',     validators=[NumberRange(min=1, max=30)],  default=5)
    pomodoro_long_break = IntegerField('Long Break (mins)',      validators=[NumberRange(min=5, max=60)],  default=15)
    timezone            = StringField('Timezone', validators=[Optional(), Length(max=60)])
    show_xp_bar         = BooleanField('Show XP Bar in Sidebar')
    public_profile      = BooleanField('Public Profile')
    submit              = SubmitField('Save Settings')


# ─── Focus / Pomodoro Form ────────────────────────────────────────────────────

class FocusSessionForm(FlaskForm):
    habit_id      = SelectField('Link to Habit (optional)', coerce=int, validators=[Optional()])
    work_minutes  = IntegerField('Work Duration (mins)', validators=[NumberRange(min=5, max=120)], default=25)
    sessions_done = IntegerField('Sessions Completed',   validators=[NumberRange(min=1, max=20)],  default=1)
    note          = StringField('Note', validators=[Optional(), Length(max=255)])
    submit        = SubmitField('Log Session')


# ─── Challenge Form (admin-style, reused in user view) ───────────────────────

class ChallengeJoinForm(FlaskForm):
    habit_id = SelectField('Select your habit for this challenge', coerce=int,
                           validators=[DataRequired(message='Please select a habit.')])
    submit = SubmitField('Join Challenge')


class AdminChallengeForm(FlaskForm):
    title          = StringField('Title', validators=[DataRequired(), Length(max=120)])
    description    = TextAreaField('Description', validators=[Optional()])
    icon           = StringField('Icon Class', default='fa-trophy', validators=[Optional()])
    color          = StringField('Color (hex)', default='#6366f1', validators=[Optional()])
    challenge_type = SelectField('Challenge Type', choices=[
        ('completions', 'Habit Completions'),
        ('streak',      'Consecutive Streak Days'),
        ('minutes',     'Total Focus Minutes'),
    ])
    target_count   = IntegerField('Target Count', validators=[NumberRange(min=1, max=9999)], default=7)
    target_unit    = SelectField('Target Unit', choices=[
        ('completions', 'completions'),
        ('days',        'days'),
        ('minutes',     'minutes'),
    ])
    xp_reward      = IntegerField('XP Reward', validators=[NumberRange(min=1, max=9999)], default=50)
    start_date     = DateField('Start Date', validators=[Optional()], format='%Y-%m-%d')
    end_date       = DateField('End Date',   validators=[Optional()], format='%Y-%m-%d')
    is_active      = BooleanField('Active', default=True)
    submit         = SubmitField('Save Challenge')

    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date cannot be before start date.')


# ─── Support / Ticket Form ────────────────────────────────────────────────────

class SupportForm(FlaskForm):
    subject  = StringField('Subject',  validators=[DataRequired(), Length(max=255)])
    category = SelectField('Category', choices=[
        ('bug',      'Bug Report'),
        ('feature',  'Feature Request'),
        ('account',  'Account Issue'),
        ('billing',  'Billing'),
        ('other',    'Other'),
    ])
    message  = TextAreaField('Message', validators=[DataRequired(), Length(min=20, max=3000)])
    submit   = SubmitField('Send Message')


# ─── Admin Reward Form ────────────────────────────────────────────────────────

class AdminRewardForm(FlaskForm):
    name        = StringField('Reward Name',  validators=[DataRequired(), Length(max=100)])
    description = TextAreaField('Description', validators=[Optional()])
    icon        = StringField('Icon Class',    default='fa-gift',   validators=[Optional()])
    color       = StringField('Color (hex)',   default='#f59e0b',   validators=[Optional()])
    category    = StringField('Category',      default='General',   validators=[Optional(), Length(max=50)])
    xp_cost     = IntegerField('XP Cost',      validators=[NumberRange(min=1, max=99999)], default=100)
    stock       = IntegerField('Stock (-1 = unlimited)', validators=[NumberRange(min=-1, max=99999)], default=-1)
    start_date  = DateField('Available From', validators=[Optional()], format='%Y-%m-%d')
    end_date    = DateField('Available Until', validators=[Optional()], format='%Y-%m-%d')
    is_active   = BooleanField('Active', default=True)
    submit      = SubmitField('Save Reward')

    def validate_end_date(self, field):
        if field.data and self.start_date.data and field.data < self.start_date.data:
            raise ValidationError('End date cannot be before start date.')


# ─── Admin Habit Template Form ────────────────────────────────────────────────

class AdminHabitTemplateForm(FlaskForm):
    title        = StringField('Title',       validators=[DataRequired(), Length(max=100)])
    description  = TextAreaField('Description', validators=[Optional()])
    category     = StringField('Category',    default='General', validators=[DataRequired(), Length(max=50)])
    icon         = StringField('Icon Class',  default='fa-star', validators=[Optional()])
    color        = StringField('Color (hex)', default='#6366f1', validators=[Optional()])
    frequency    = SelectField('Frequency',   choices=[
        ('daily',    'Daily'),
        ('weekly',   'Weekly'),
        ('weekdays', 'Selected Days'),
    ])
    xp_reward    = IntegerField('XP Reward',  validators=[NumberRange(min=1, max=100)], default=10)
    difficulty   = SelectField('Difficulty',  choices=[
        ('easy',   'Easy'),
        ('medium', 'Medium'),
        ('hard',   'Hard'),
    ])
    tags         = StringField('Tags (comma-separated)', validators=[Optional(), Length(max=255)])
    is_featured  = BooleanField('Featured')
    is_published = BooleanField('Published (visible in library)', default=True)
    submit       = SubmitField('Save Template')
