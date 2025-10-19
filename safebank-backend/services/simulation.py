# services/simulation.py
from __future__ import annotations

from math import isclose
from typing import Optional
from sqlalchemy import select

from models import (
    RuntimeState,
    PortfolioHistory,
    Transaction,
)

# ----------------- small helpers -----------------

def _month_key(y: int, m: int) -> str:
    return f"{y:04d}-{m:02d}"

def _safe_setattr(obj, attr, value):
    """Only set mapped attributes that actually exist on the model."""
    if hasattr(obj, attr):
        setattr(obj, attr, value)

def unit_value(state: RuntimeState) -> float:
    """
    Current unit price of the AI portfolio.
    0.0 if there are no units yet.
    """
    total_units = float(state.total_units or 0.0)
    pool_value = float(state.pool_value or 0.0)
    return (pool_value / total_units) if total_units > 0 else 0.0

def _deterministic_growth(year: int, month: int) -> tuple[float, float]:
    """
    Return (ai_monthly_return, market_monthly_return) for this YYYY-MM.
    Deterministic pseudo-noise so runs are repeatable.
    Example: ~0.5% avg AI vs ~0.35% market with mild variance.
    """
    seed = (year * 100 + month)
    wiggle = (((seed * 9301 + 49297) % 233280) / 233280.0) - 0.5  # [-0.5..0.5]
    ai = 0.005 + wiggle * 0.003     # ~0.5% ±0.15%
    mkt = 0.0035 + wiggle * 0.002   # ~0.35% ±0.1%
    return ai, mkt

# ----------------- public API used by routes/sockets/utils -----------------

def deposit(db, user, state: RuntimeState, amount: float, prompt_id: Optional[int] = None):
    """
    Move user's CASH -> portfolio; mint units at current unit price.
    Updates: user.units, user.cash, user.total_deposited, state.total_units, state.total_deposits, state.pool_value
    Logs a Transaction with date fields if present on the model.
    """
    amt = float(amount or 0)
    if amt <= 0:
        return

    # Clamp to available cash
    cash_avail = float(user.cash or 0.0)
    if cash_avail <= 0:
        return
    amt = min(amt, cash_avail)

    # Unit price now (if no units, define price as 1.0 to mint directly)
    up = unit_value(state) or 1.0

    # Mint units
    units = amt / up if up > 0 else 0.0
    user.units = float(user.units or 0.0) + units
    user.cash = cash_avail - amt
    user.total_deposited = float(user.total_deposited or 0.0) + amt

    state.total_units = float(state.total_units or 0.0) + units
    state.total_deposits = float(state.total_deposits or 0.0) + amt
    state.pool_value = float(state.pool_value or 0.0) + amt

    # Log transaction (no session_id kwarg since your model doesn't have it)
    t = Transaction(user_id=user.id, amount=amt)
    _safe_setattr(t, "date_year",  state.current_year)
    _safe_setattr(t, "date_month", state.current_month)
    _safe_setattr(t, "date_key",   _month_key(state.current_year, state.current_month))
    _safe_setattr(t, "kind",       "deposit")
    # If you later add an FK:
    # _safe_setattr(t, "prompt_id", prompt_id)
    db.add(t)


def withdraw_safe(db, user, state: RuntimeState, target_amount: float, prompt_id: Optional[int] = None):
    """
    Sell enough units to pay `target_amount` into CASH, but never let the user's display value
    drop below principal (total_deposited). Implements the "safe bank" behavior.
    """
    want = float(target_amount or 0)
    if want <= 0:
        return

    up = unit_value(state)
    if up <= 0:
        return

    current_value = float(user.units or 0.0) * up
    principal = float(user.total_deposited or 0.0)
    min_display_value = max(principal, 0.0)

    max_withdrawable = max(0.0, current_value - min_display_value)
    pay = min(want, max_withdrawable)

    if pay <= 0 or isclose(pay, 0.0, rel_tol=1e-9, abs_tol=1e-9):
        return

    # Burn units to realize 'pay'
    burn_units = pay / up
    user.units = float(user.units or 0.0) - burn_units
    state.total_units = float(state.total_units or 0.0) - burn_units

    # Move cash out of pool
    user.cash = float(user.cash or 0.0) + pay
    state.pool_value = float(state.pool_value or 0.0) - pay

    # principal (total_deposited) is NOT reduced; it's used as the floor

    # Log transaction
    t = Transaction(user_id=user.id, amount=-pay)
    _safe_setattr(t, "date_year",  state.current_year)
    _safe_setattr(t, "date_month", state.current_month)
    _safe_setattr(t, "date_key",   _month_key(state.current_year, state.current_month))
    _safe_setattr(t, "kind",       "withdraw")
    # _safe_setattr(t, "prompt_id", prompt_id)
    db.add(t)


from sqlalchemy import select

def monthly_tick(db, state: RuntimeState, last_market_value: float) -> PortfolioHistory:
    """
    Advance one month and upsert PortfolioHistory for this (session_id, date_key).
    Ensures the returned object always has .pool_value, .portfolio_value, .market_value
    so sockets.py can read them regardless of DB column naming.
    """
    y, m = int(state.current_year), int(state.current_month)
    date_key = _month_key(y, m)

    # --- compute new values ---
    prev_pool = float(state.pool_value or 0.0)
    ai_ret, mkt_ret = _deterministic_growth(y, m)
    new_pool_value = prev_pool * (1.0 + ai_ret)

    market_prev = float(last_market_value or 0.0)
    if market_prev <= 0:
        market_prev = float(state.total_deposits or 0.0) or new_pool_value
    new_market_value = market_prev * (1.0 + mkt_ret)

    # --- UPSERT portfolio_history for this month ---
    existing = db.execute(
        select(PortfolioHistory).where(
            PortfolioHistory.session_id == state.session_id,
            PortfolioHistory.date_key == date_key,
        )
    ).scalars().first()

    if existing:
        ph = existing
    else:
        ph = PortfolioHistory()
        # set mapped keys if present
        _safe_setattr(ph, "session_id", getattr(state, "session_id", None))
        _safe_setattr(ph, "date_key", date_key)
        db.add(ph)

    # Always set these Python attributes for sockets.py emissions
    # (If a name is mapped in your model, it will also be persisted)
    ph.pool_value = new_pool_value
    ph.portfolio_value = new_pool_value
    ph.market_value = new_market_value

    # Persist (mapped attrs, if any) and advance month
    state.pool_value = new_pool_value
    if m >= 12:
        state.current_month = 1
        state.current_year = y + 1
    else:
        state.current_month = m + 1

    db.commit()
    return ph
