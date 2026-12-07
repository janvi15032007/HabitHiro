"""
Safe database migration #2 — admin rewards + library improvements.
Run: python migrate2.py
"""
from app import create_app, db
from sqlalchemy import text

app = create_app('development')


def run():
    with app.app_context():
        with db.engine.connect() as conn:
            steps = [
                # HabitTemplate: add is_published flag
                ("habit_templates.is_published",
                 "ALTER TABLE habit_templates ADD COLUMN is_published TINYINT(1) NOT NULL DEFAULT 1"),
                # HabitTemplate: add updated_at
                ("habit_templates.updated_at",
                 "ALTER TABLE habit_templates ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
                # Reward: add category field
                ("rewards.category",
                 "ALTER TABLE rewards ADD COLUMN category VARCHAR(50) NOT NULL DEFAULT 'General'"),
                # Reward: add updated_at
                ("rewards.updated_at",
                 "ALTER TABLE rewards ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
                # Reward: add start_date / end_date for time-limited rewards
                ("rewards.start_date",
                 "ALTER TABLE rewards ADD COLUMN start_date DATE NULL DEFAULT NULL"),
                ("rewards.end_date",
                 "ALTER TABLE rewards ADD COLUMN end_date DATE NULL DEFAULT NULL"),
                # UserReward: unique constraint — one redemption per user per reward (one-time rewards)
                # We do NOT add this because some rewards may be consumable/repeatable.
                # Stock enforcement is done in the route.
            ]
            for label, sql in steps:
                try:
                    conn.execute(text(sql))
                    print(f"[OK]   {label}")
                except Exception as e:
                    print(f"[SKIP] {label}: {e}")
            conn.commit()
            print("\nMigration 2 complete!")


if __name__ == '__main__':
    run()
