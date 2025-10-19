from dataclasses import dataclass
from typing import Tuple
from sqlalchemy.orm import Session
from models import RuntimeState, PortfolioHistory, User, Transaction
from services.market import ai_monthly_growth, market_monthly_growth

@dataclass
class TickResult:
    date_key: str
    pool_value: float
    market_value: float

def date_to_key(y: int, m: int) -> str: return f"{y:04d}-{m:02d}"
def next_month(y: int, m: int) -> Tuple[int,int]:
    m += 1
    return (y+1, 1) if m > 12 else (y, m)

def unit_value(state: RuntimeState) -> float:
    return (state.pool_value / state.total_units) if state.total_units > 0 else 1.0

def deposit(db: Session, user: User, state: RuntimeState, amount: float):
    if state.current_year < user.start_year:
        return
    if amount <= 0 or amount > user.cash:
        return
    uv = unit_value(state)
    units = amount / uv
    user.cash -= amount
    user.total_deposited += amount
    user.units += units
    state.pool_value += amount
    state.total_units += units
    db.add(Transaction(user_id=user.id, kind="deposit", amount=amount))

def withdraw_safe(db: Session, user: User, state: RuntimeState, amount: float):
    if amount <= 0 or state.total_units <= 0 or user.units <= 0: return
    uv = unit_value(state)
    user_value = user.units * uv
    amt = min(amount, user_value)
    if amt <= 0: return
    units_to_redeem = amt / uv
    proportion = units_to_redeem / user.units
    principal_portion = user.total_deposited * proportion
    payout = max(amt, principal_portion)   # SAFE BANK
    state.pool_value -= payout
    state.total_units -= units_to_redeem
    user.cash += payout
    user.total_deposited -= principal_portion
    user.units -= units_to_redeem
    db.add(Transaction(user_id=user.id, kind="withdraw", amount=payout))

def monthly_tick(db: Session, state: RuntimeState, last_market_value: float) -> TickResult:
    y, m = next_month(state.current_year, state.current_month)
    state.current_year, state.current_month = y, m
    date_key = date_to_key(y, m)
    ai_g = ai_monthly_growth(date_key)
    mk_g = market_monthly_growth(date_key)
    new_pool = state.pool_value * (1.0 + ai_g)
    new_mkt = last_market_value * (1.0 + mk_g)
    state.pool_value = new_pool
    db.add(PortfolioHistory(session_id=state.session_id, date_key=date_key,
                            portfolio_value=new_pool, market_value=new_mkt))
    return TickResult(date_key, new_pool, new_mkt)
