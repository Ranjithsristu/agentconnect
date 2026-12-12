"""Run from the project root:  python backend/seed_db.py   (creates tables + sample agents)."""
from app.database import SessionLocal, init_db
from app.seed.sample_data import CREDENTIALS_FILE, seed_agents

if __name__ == "__main__":
    init_db()
    with SessionLocal() as s:
        made = seed_agents(s)
    print(f"Database ready. Seeded {len(made)} new agent(s). Demo keys: {CREDENTIALS_FILE}")
