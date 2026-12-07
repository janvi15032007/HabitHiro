# 🦸 HabitHero

**HabitHero** is a full-stack habit-tracking web application built as an MCA Final Year Project. It combines psychology-backed habit formation techniques with gamification — XP points, levels, streaks, badges, and a virtual garden — to make building lasting habits engaging and measurable.

---

## 👩‍💻 Team

| Name | Role |
|---|---|
| **Khushi Narsidani** | Full Stack Developer · MCA Final Year |
| **Janvi Rathod** | Full Stack Developer · MCA Final Year |
| **Pankaj Yadav** | Project Guide & Faculty Mentor |

---

## ✨ Features

### User Features
- **Habit Management** — Create, edit, and archive habits with daily / weekly / selected-weekday / date-range scheduling
- **Interactive Calendar** — Per-habit monthly calendar with per-date completion tracking; each date is independently completable
- **Gamification** — XP points, 10 levels (Novice → Transcendent), 10 badges, streaks, and longest-streak tracking
- **Virtual Garden** — Each habit grows a plant through 5 stages based on completion count
- **Challenges** — Join admin-created challenges (streak, total-completions, weekly, focus-minutes) with smart habit recommendation
- **Habit Library** — 85+ published habit templates across 12 categories with live search, category tabs, and sort/filter
- **Journal** — Daily journal entries with mood tagging, full-text search, date filters, and pagination
- **Mood Tracker** — Log daily mood (1–5 scale) with trend chart
- **Analytics** — Completion charts, XP earned over time, mood trend — 7 / 30 / 90-day and custom date ranges
- **Focus Mode** — Pomodoro timer with custom duration (1–180 min), session logging, and habit-completion prompt after session ends
- **Habit Recovery** — Detects missed habits and suggests micro-step recovery actions
- **Rewards** — Redeem XP for rewards created by the admin
- **Streaks Page** — Per-habit streak breakdown with 30-day completion heatmap
- **Notifications** — In-app notification bell
- **Profile** — Avatar upload, bio, username / email / password management
- **Settings** — Theme (light/dark), timezone, reminder time, Pomodoro durations

### Admin Features
- **Dashboard** — User activity and retention analytics, 4 charts (registrations, completions, logins, category popularity), popular habits with completion rates, week-over-week change, date-range filter (7 / 30 / 90 days / all time / custom)
- **User Management** — View, edit, suspend/activate, delete users
- **Habit Management** — View all user habits with filters
- **Category Management** — Create, edit, activate/deactivate categories
- **Badge & Level Management** — Full CRUD with activate/deactivate
- **Challenge Management** — Create and manage challenges with start/end dates, types, targets
- **Reward Management** — Create XP-cost rewards with stock limits and date windows
- **Habit Library** — Manage 85+ templates; publish/unpublish; mark as featured
- **Journal Moderation** — View all user journal entries with search and mood filter
- **Contact Messages** — Read and reply to user contact form submissions
- **Reports** — Date-range completion reports with chart and top-users table
- **Site Settings** — Site name, contact details, footer text

### Technical
- **3-step onboarding** for new users — habit selection, reminder setup, journey start
- **Dark mode** — full CSS variable system with 132 override rules
- **Responsive design** — works on desktop, tablet, and mobile
- **CSRF protection** on all forms and AJAX requests
- **User timezone** support (Asia/Kolkata fallback)
- **Last-login tracking** for admin retention analytics

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3, Flask 3.0 |
| **ORM** | Flask-SQLAlchemy 3.1 |
| **Database** | MySQL (via PyMySQL) |
| **Auth** | Flask-Login, Flask-WTF (CSRF) |
| **Frontend** | Bootstrap 5.3, Font Awesome 6.4 |
| **Charts** | Chart.js 4.4 |
| **Email** | Flask-Mail (Gmail SMTP) |
| **Environment** | python-dotenv |

---

## 📁 Project Structure

```
HABIT/
├── app/
│   ├── models/          # SQLAlchemy models
│   │   ├── user.py
│   │   ├── habit.py
│   │   ├── gamification.py
│   │   ├── extras.py    # Challenges, Rewards, Journal, Focus, etc.
│   │   ├── garden.py
│   │   ├── recovery.py
│   │   └── system.py
│   ├── routes/          # Flask Blueprints
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── admin.py
│   │   └── public.py
│   ├── services/        # Business logic
│   │   ├── habit_service.py
│   │   ├── gamification_service.py
│   │   ├── garden_service.py
│   │   └── recovery_service.py
│   ├── templates/       # Jinja2 HTML templates
│   │   ├── admin/
│   │   ├── auth/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── public/
│   │   └── user/
│   ├── static/
│   │   ├── css/custom.css
│   │   └── js/main.js
│   ├── utils/
│   │   ├── helpers.py
│   │   ├── decorators.py
│   │   └── email.py
│   ├── forms.py
│   └── __init__.py
├── tests/               # Test suite
├── app.py               # Application entry point
├── config.py            # Configuration classes
├── seed.py              # Initial database seed
├── seed_full.py         # Full development seed (users, habits, badges, etc.)
├── migrate.py           # Database migration scripts
├── requirements.txt
├── .env.example         # Environment variable template
└── .gitignore
```

---

## ⚡ Quick Start

### Prerequisites
- Python 3.10+
- MySQL (XAMPP recommended on Windows)
- pip

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/habithero.git
cd habithero
```

### 2. Create and activate a virtual environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
# Copy the example file
cp .env.example .env
```

Open `.env` and fill in your values:

```env
SECRET_KEY=your-random-secret-key-here
DATABASE_URL=mysql+pymysql://root:YOUR_PASSWORD@localhost/habithero_db

MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-gmail-app-password
```

> **Gmail App Password:** Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords), enable 2-Step Verification, then generate a 16-character App Password for HabitHero.

> **Secret key:** Generate a strong one with:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

### 5. Create the database

Start MySQL (via XAMPP or your system MySQL), then:

```bash
mysql -u root -e "CREATE DATABASE habithero_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

### 6. Initialise tables and seed data

```bash
# Create all tables
python app.py

# Seed initial levels, badges, categories, and an admin account
python seed.py

# (Optional) Seed full demo data — users, habits, challenges, rewards, journal entries, etc.
python seed_full.py
```

### 7. Run the application

```bash
python app.py
```

Open your browser at **http://127.0.0.1:5000**

---

## 🔑 Default Login Credentials

After running `seed.py`:

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | Admin |
| `demo` | `demo123` | User |

After running `seed_full.py` (additional demo accounts):

| Username | Password | Role |
|---|---|---|
| `alex_habits` | `Alex@1234` | User |
| `sara_grows` | `Sara@5678` | User |

> ⚠️ Change these passwords immediately if deploying to a production server.

---

## 🗄 Database Schema Overview

The application uses 23 tables across 6 model files:

| Table | Purpose |
|---|---|
| `users` | Registered users with XP, streak, level |
| `habits` | User-created habits with scheduling rules |
| `habit_logs` | One completion record per user × habit × date |
| `habit_categories` | 12 categories (Health, Learning, Finance, etc.) |
| `levels` | 10 XP levels from Novice to Transcendent |
| `badges` | 10 achievement badges with unlock conditions |
| `user_badges` | Earned badges per user |
| `xp_logs` | Full XP history (positive and reversal entries) |
| `challenges` | Admin-created challenges (streak / completions / minutes) |
| `user_challenges` | Challenge participation and progress per user |
| `habit_templates` | 85+ public habit library templates |
| `garden_plants` | Virtual plant per habit with growth stages |
| `habit_recoveries` | Missed-habit detection and micro-step suggestions |
| `journal_entries` | Daily journal with mood and tags |
| `mood_entries` | Separate mood tracker (1–5 scale) |
| `focus_sessions` | Pomodoro session logs |
| `rewards` | Redeemable XP rewards |
| `user_rewards` | Reward redemption history |
| `user_settings` | Per-user preferences (theme, timezone, reminders) |
| `notifications` | In-app notification queue |
| `site_settings` | Admin-editable site configuration |
| `password_resets` | Password reset tokens |
| `contact_messages` | Contact form submissions |

---

## 🧪 Running Tests

```bash
# Run the full test suite
pytest tests/

# Run a specific test file
pytest tests/test_habits.py -v
```

---

## 🌍 Environment Variables Reference

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | ✅ | Flask session signing key — use a long random string |
| `DATABASE_URL` | ✅ | SQLAlchemy connection string for MySQL |
| `MAIL_SERVER` | ✅ | SMTP server (default: `smtp.gmail.com`) |
| `MAIL_PORT` | ✅ | SMTP port (default: `587`) |
| `MAIL_USE_TLS` | ✅ | Enable TLS (default: `true`) |
| `MAIL_USERNAME` | ✅ | Your Gmail address |
| `MAIL_PASSWORD` | ✅ | Gmail App Password (not your regular password) |
| `MAIL_DEFAULT_SENDER` | — | Display name for outgoing emails |

---

## 📸 Screenshots

> _Add screenshots of your dashboard, habit calendar, and admin panel here._

---

## 📄 License

This project is submitted as an MCA Final Year academic project.  
© 2026 Khushi Narsidani & Janvi Rathod. All rights reserved.
