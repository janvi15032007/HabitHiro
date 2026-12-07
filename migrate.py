"""
Safe database migration script.
Run once: python migrate.py
"""
from app import create_app, db
from sqlalchemy import text

app = create_app('development')


def run_migration():
    with app.app_context():
        with db.engine.connect() as conn:

            # ── habits table ────────────────────────────────────────────────
            steps = [
                ("habits.start_date",
                 "ALTER TABLE habits ADD COLUMN start_date DATE NULL DEFAULT NULL"),
                ("habits.end_date",
                 "ALTER TABLE habits ADD COLUMN end_date DATE NULL DEFAULT NULL"),
                ("habits.weekdays",
                 "ALTER TABLE habits ADD COLUMN weekdays VARCHAR(20) NOT NULL DEFAULT ''"),

                # ── challenges table ───────────────────────────────────────
                ("challenges.challenge_type",
                 "ALTER TABLE challenges ADD COLUMN challenge_type VARCHAR(40) NOT NULL DEFAULT 'completions'"),
                ("challenges.target_unit",
                 "ALTER TABLE challenges ADD COLUMN target_unit VARCHAR(30) NOT NULL DEFAULT 'completions'"),
                ("challenges.start_date",
                 "ALTER TABLE challenges ADD COLUMN start_date DATE NULL DEFAULT NULL"),
                ("challenges.end_date",
                 "ALTER TABLE challenges ADD COLUMN end_date DATE NULL DEFAULT NULL"),

                # ── user_challenges table ──────────────────────────────────
                ("user_challenges.habit_id",
                 "ALTER TABLE user_challenges ADD COLUMN habit_id INT NULL DEFAULT NULL"),
                ("user_challenges.reward_claimed",
                 "ALTER TABLE user_challenges ADD COLUMN reward_claimed TINYINT(1) NOT NULL DEFAULT 0"),
            ]

            for label, sql in steps:
                try:
                    conn.execute(text(sql))
                    print(f"[OK]   Added {label}")
                except Exception as e:
                    print(f"[SKIP] {label}: {e}")

            # Unique constraints (safe to fail if already exists)
            constraints = [
                ("habit_logs unique per day",
                 "ALTER TABLE habit_logs ADD UNIQUE KEY uq_user_habit_date (user_id, habit_id, completed_at)"),
                ("user_challenges unique join",
                 "ALTER TABLE user_challenges ADD UNIQUE KEY uq_user_challenge (user_id, challenge_id)"),
            ]
            for label, sql in constraints:
                try:
                    conn.execute(text(sql))
                    print(f"[OK]   {label}")
                except Exception as e:
                    print(f"[SKIP] {label}: {e}")

            # Foreign key for user_challenges.habit_id
            try:
                conn.execute(text(
                    "ALTER TABLE user_challenges "
                    "ADD CONSTRAINT fk_uc_habit_id "
                    "FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE SET NULL"
                ))
                print("[OK]   user_challenges.habit_id FK")
            except Exception as e:
                print(f"[SKIP] user_challenges FK: {e}")

            conn.commit()
            print("\nMigration complete!")


if __name__ == '__main__':
    run_migration()
