# services/seeding.py
import random
from sqlalchemy import select
from models import CashSeed, User

def ensure_cash_seed(db, session_id: int, user_id: int, *, amount: float | None = None) -> float:
    """Upsert the immutable starting-cash for (session,user). Returns the amount."""
    cs = db.execute(
        select(CashSeed).where(CashSeed.session_id == session_id, CashSeed.user_id == user_id)
    ).scalars().first()
    if cs:
        return float(cs.amount)

    amt = float(amount if amount is not None else random.randint(5000, 20000))
    cs = CashSeed(session_id=session_id, user_id=user_id, amount=amt)
    db.add(cs)
    return amt

def regenerate_cash_seeds_for_session(db, session_id: int) -> None:
    """
    For ALL users in this session, generate a fresh random seed and
    reset their live balances to match (units=0, total_deposited=0, cash=seed).
    """
    users = db.execute(
        select(User).where(User.session_id == session_id)
    ).scalars().all()

    for u in users:
        amt = float(random.randint(5000, 20000))
        # upsert: update if exists, else insert
        existing = db.execute(
            select(CashSeed).where(CashSeed.session_id == session_id, CashSeed.user_id == u.id)
        ).scalars().first()
        if existing:
            existing.amount = amt
        else:
            db.add(CashSeed(session_id=session_id, user_id=u.id, amount=amt))

        # reset live balances
        u.cash = amt
        u.units = 0.0
        u.total_deposited = 0.0
