"""Seed the five sample company agents. Idempotent: existing agents are left untouched."""
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Agent
from app.security.authentication import generate_api_key, hash_api_key

CREDENTIALS_FILE = Path(__file__).resolve().parents[2] / "demo_credentials.json"

SAMPLE_AGENTS = [
    dict(name="Swiggy Agent", company="Swiggy", industry="food_delivery",
         description="Represents Swiggy: food delivery, restaurant partnerships, grocery delivery, delivery offers and discounts.",
         interests=["food delivery", "restaurants", "offers and discounts", "grocery delivery", "festive food promotions"],
         keywords=["swiggy", "food", "delivery", "restaurant", "discount", "coupon", "instamart"]),
    dict(name="Flipkart Agent", company="Flipkart", industry="ecommerce",
         description="Represents Flipkart: online shopping, electronics and fashion products, big sale events and seller promotions.",
         interests=["online shopping", "festive sales", "product discounts", "electronics", "fashion", "bank card offers"],
         keywords=["flipkart", "shopping", "sale", "products", "ecommerce", "diwali", "big billion days"]),
    dict(name="PhonePe Agent", company="PhonePe", industry="payments",
         description="Represents PhonePe: UPI digital payments, merchant payments, cashback rewards and festival payment offers.",
         interests=["upi payments", "cashback", "merchant payments", "festive offers", "food delivery payments", "bill payments"],
         keywords=["phonepe", "upi", "payments", "cashback", "rewards", "diwali", "discount", "wallet"]),
    dict(name="HDFC Bank Agent", company="HDFC Bank", industry="banking_finance",
         description="Represents HDFC Bank: credit and debit cards, EMI offers, banking services, card cashback and festive financial offers.",
         interests=["credit cards", "debit cards", "card offers", "emi", "cashback", "festive season offers", "retail banking"],
         keywords=["hdfc", "bank", "credit card", "debit card", "emi", "cashback", "diwali", "discount", "loan"]),
    dict(name="Bajaj Auto Agent", company="Bajaj Auto", industry="automobiles",
         description="Represents Bajaj Auto: motorcycles, three-wheelers, electric vehicles, dealerships and vehicle servicing.",
         interests=["motorcycles", "pulsar", "electric vehicles", "dealership network", "vehicle servicing", "auto financing"],
         keywords=["bajaj", "motorcycle", "vehicle", "pulsar", "chetak", "dealership", "ev", "fuel"]),
]


def seed_agents(db: Session, write_credentials: bool = True) -> dict[str, str]:
    """Create missing sample agents. Returns {agent_id: api_key} for newly created ones (keys are shown once)."""
    created: dict[str, str] = {}
    for spec in SAMPLE_AGENTS:
        if db.scalar(select(Agent).where(Agent.name == spec["name"])):
            continue
        key = generate_api_key()
        agent = Agent(**spec, api_key_hash=hash_api_key(key),
                      notification_preferences={"in_app": True, "webhook": False})
        db.add(agent)
        db.flush()
        created[agent.agent_id] = key
    db.commit()
    if write_credentials and created:
        existing = json.loads(CREDENTIALS_FILE.read_text()) if CREDENTIALS_FILE.exists() else {}
        by_id = {a.agent_id: a for a in db.scalars(select(Agent))}
        for aid, key in created.items():
            existing[aid] = {"name": by_id[aid].name, "api_key": key}
        CREDENTIALS_FILE.write_text(json.dumps(existing, indent=2))  # demo only; gitignored
    return created


if __name__ == "__main__":
    from app.database import SessionLocal, init_db

    init_db()
    with SessionLocal() as s:
        made = seed_agents(s)
    print(f"Seeded {len(made)} new agent(s). Demo keys saved to {CREDENTIALS_FILE}")
