from sqlalchemy import select, func
import random
from typing import List, Dict, Tuple, Optional
from models import Prompt, User, RuntimeState
from services.simulation import deposit, withdraw_safe

# ---------- helpers ----------
def month_add(y: int, m: int, delta_months: int) -> Tuple[int, int]:
    total = (y * 12 + (m - 1)) + delta_months
    ny = total // 12
    nm = (total % 12) + 1
    return ny, nm

def month_key(y: int, m: int) -> str:
    return f"{y:04d}-{m:02d}"

# ---------- prompt templates ----------
# 2 withdraw (percent of current portfolio value), 3 deposit (percent of cash at execution time)
TEMPLATES: List[Dict] = [
    # Withdrawals
    {
        "kind": "withdraw",
        "title": "Withdraw 50% for a House",
        "message": "In 2 years, withdraw 50% to help buy a house?",
        "icon": "🏠",
        "percent": 0.50,     # % of current portfolio value at execution
        "all_cash": False,
        "exec_months": 24,
    },
    {
        "kind": "withdraw",
        "title": "Withdraw 20% for a Car",
        "message": "In 1 year, withdraw 20% to buy a car?",
        "icon": "🚗",
        "percent": 0.20,     # % of current portfolio value at execution
        "all_cash": False,
        "exec_months": 12,
    },

    # Deposits — use % of cash the user has when the execution month arrives
    {
        "kind": "deposit",
        "title": "Deposit 80% for Retirement",
        "message": "In 1 year, deposit 80% of your savings to grow a retirement nest egg?",
        "icon": "👵",
        "percent": 0.80,     # % of cash at execution
        "all_cash": False,
        "exec_months": 12,
    },
    {
        "kind": "deposit",
        "title": "Deposit 95% — You Trust the Bank",
        "message": "In 6 months, deposit 95% of your savings because you trust this bank’s long-term strategy?",
        "icon": "🏦",
        "percent": 0.95,     # % of cash at execution
        "all_cash": False,
        "exec_months": 6,
    },
    {
        "kind": "deposit",
        "title": "Deposit 60% for College Fund",
        "message": "In 1 year, deposit 60% of your savings to build a college fund?",
        "icon": "🎓",
        "percent": 0.60,     # % of cash at execution
        "all_cash": False,
        "exec_months": 12,
    },
]

def _template_key(t: Dict) -> str:
    """Unique identity per template. Using title is stable and human-readable."""
    return t["title"]

def _used_keys_for_user(db, session_id: int, user_id: int) -> set:
    prompts: List[Prompt] = db.execute(
        select(Prompt).where(Prompt.session_id == session_id, Prompt.user_id == user_id)
    ).scalars().all()
    return {p.title for p in prompts}

def _pick_next_template_for_user(db, session_id: int, user_id: int) -> Optional[Dict]:
    used = _used_keys_for_user(db, session_id, user_id)
    remaining = [t for t in TEMPLATES if _template_key(t) not in used]
    if not remaining:
        return None
    random.shuffle(remaining)
    return remaining[0]

# ---------- public API ----------
def ensure_prompt_pipeline(db, session, state: RuntimeState, target_count: int = 3) -> None:
    """
    Create the FIRST prompt for each eligible user (start_year reached) if they have none.
    Do NOT pre-create all 3 — next prompts are scheduled AFTER each answer (1-year gap).
    """
    users = db.execute(select(User).where(User.session_id == session.id)).scalars().all()
    for u in users:
        if state.current_year < u.start_year:
            continue

        total: int = db.execute(
            select(func.count()).select_from(Prompt).where(
                Prompt.session_id == session.id, Prompt.user_id == u.id
            )
        ).scalar_one()

        if total > 0:
            continue  # already have a pipeline started

        t = _pick_next_template_for_user(db, session.id, u.id)
        if not t:
            continue

        # Ask immediately (this month); execution per template
        ask_y, ask_m = state.current_year, state.current_month
        ex_y, ex_m = month_add(ask_y, ask_m, int(t["exec_months"]))

        db.add(Prompt(
            session_id=session.id, user_id=u.id,
            kind=t["kind"], percent=t["percent"], all_cash=bool(t["all_cash"]),
            ask_year=ask_y, ask_month=ask_m, execute_year=ex_y, execute_month=ex_m,
            title=t["title"], message=t["message"], icon=t["icon"],
            asked=False, decision=None, executed=False
        ))

    db.commit()

def schedule_next_after_answer(db, session, state: RuntimeState, user_id: int, target_count: int = 3) -> Optional[int]:
    """
    After a prompt is answered (yes/no), schedule the NEXT prompt exactly +12 months later,
    up to 'target_count' per user. Only if there isn't already a pending asked-but-unanswered.
    """
    total: int = db.execute(
        select(func.count()).select_from(Prompt).where(
            Prompt.session_id == session.id, Prompt.user_id == user_id
        )
    ).scalar_one()
    if total >= target_count:
        return None

    # Do not create if an asked-but-unanswered prompt exists
    pending = db.execute(
        select(Prompt).where(
            Prompt.session_id == session.id,
            Prompt.user_id == user_id,
            Prompt.asked == True,
            Prompt.decision.is_(None),
            Prompt.executed == False,
        )
    ).first()
    if pending:
        return None

    t = _pick_next_template_for_user(db, session.id, user_id)
    if not t:
        return None

    ask_y, ask_m = month_add(state.current_year, state.current_month, 12)  # 1-year gap
    ex_y, ex_m = month_add(ask_y, ask_m, int(t["exec_months"]))

    newp = Prompt(
        session_id=session.id, user_id=user_id,
        kind=t["kind"], percent=t["percent"], all_cash=bool(t["all_cash"]),
        ask_year=ask_y, ask_month=ask_m, execute_year=ex_y, execute_month=ex_m,
        title=t["title"], message=t["message"], icon=t["icon"],
        asked=False, decision=None, executed=False
    )
    db.add(newp)
    db.commit()
    return newp.id

def ask_due_prompts(db, session, state: RuntimeState) -> List[Dict]:
    """
    Return prompt events to emit for THIS month.
    Guarantee: at most ONE active prompt per user.
    If multiple are due, defer extras by +1 month.
    """
    due = db.execute(
        select(Prompt).where(
            Prompt.session_id == session.id,
            Prompt.ask_year == state.current_year,
            Prompt.ask_month == state.current_month,
            Prompt.asked == False,
        )
    ).scalars().all()

    # Users with an open (asked but not answered) prompt
    pending_asked_user_ids = {
        p.user_id
        for p in db.execute(
            select(Prompt).where(
                Prompt.session_id == session.id,
                Prompt.asked == True,
                Prompt.decision.is_(None),
                Prompt.executed == False,
            )
        ).scalars().all()
    }

    # Group due prompts by user
    by_user: Dict[int, List[Prompt]] = {}
    for p in due:
        by_user.setdefault(p.user_id, []).append(p)

    events: List[Dict] = []
    for uid, prompts in by_user.items():
        if uid in pending_asked_user_ids:
            # Already have an open question → defer all by +1 month
            for p in prompts:
                p.ask_year, p.ask_month = month_add(p.ask_year, p.ask_month, 1)
            continue

        prompts.sort(key=lambda x: x.id)
        first = True
        for p in prompts:
            if first:
                events.append({
                    "promptId": p.id,
                    "userId": p.user_id,
                    "title": p.title,
                    "message": p.message,
                    "icon": p.icon,
                    "kind": p.kind,
                    "percent": p.percent,
                    "allCash": p.all_cash,
                    "executeDate": month_key(p.execute_year, p.execute_month),
                })
                p.asked = True
                first = False
            else:
                # Defer any extra due prompts by +1 month
                p.ask_year, p.ask_month = month_add(p.ask_year, p.ask_month, 1)

    if due:
        db.commit()

    return events

def execute_due_prompts(db, session, state: RuntimeState):
    """
    Execute YES-decided prompts whose execute date has arrived.
    - Withdraw: percent of current portfolio value
    - Deposit: percent of available cash (or all cash if all_cash=True)
    Returns: (changed: bool, notifications: list[dict])
    """
    due = db.execute(
        select(Prompt).where(
            Prompt.session_id == session.id,
            Prompt.decision == "yes",
            Prompt.executed == False,
            Prompt.execute_year == state.current_year,
            Prompt.execute_month == state.current_month,
        )
    ).scalars().all()

    if not due:
        return False, []

    changed = False
    notifications: List[Dict] = []

    for p in due:
        u = db.get(User, p.user_id)
        if not u:
            p.executed = True
            continue

        if p.kind == "deposit":
            if p.all_cash:
                amt = max(0.0, u.cash)
            else:
                pct = float(p.percent or 0.0)
                amt = max(0.0, u.cash * pct)
            if amt > 0:
                before_cash = u.cash
                deposit(db, u, state, amt)
                actually = max(0.0, before_cash - u.cash)
                state.total_deposits += actually
                changed = True

        elif p.kind == "withdraw":
            pct = float(p.percent or 0.0)
            unit_val = (state.pool_value / state.total_units) if state.total_units > 0 else 0.0
            current_value = u.units * unit_val
            target = max(0.0, current_value * pct)
            if target > 0:
                before_principal = u.total_deposited
                withdraw_safe(db, u, state, target)
                principal_reduced = max(0.0, before_principal - u.total_deposited)
                state.total_deposits -= principal_reduced
                changed = True

        notifications.append({
            "userId": p.user_id,
            "message": f"{p.title}: executing now ({month_key(state.current_year, state.current_month)}).",
        })
        p.executed = True

    db.commit()
    return changed, notifications
