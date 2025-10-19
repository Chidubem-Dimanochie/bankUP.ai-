from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import select, func, and_, text
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, From
from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import SessionLocal, SIM_START_YEAR, SIM_END_YEAR
from models import (
    Session as SimSession,
    RuntimeState,
    User,
    Transaction,
    PortfolioHistory,
    CashSeed,   # immutable per-session seed
)

# ------------------ Jinja env ------------------
env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html"]),
)

# ------------------ email config ------------------
FROM_EMAIL = os.getenv("STATEMENT_FROM_EMAIL", "noreply@example.com")
FROM_NAME  = os.getenv("STATEMENT_FROM_NAME", "SafeBank AI (Demo)")
SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")

def send_statement_email(to_email: str, to_name: str, html_body: str, subject: str | None = None) -> bool:
    """
    Send one statement email to one recipient.
    Returns True on 2xx; False on any failure. Never raises.
    """
    if not to_email or "@" not in to_email:
        print(f"WARN: invalid recipient email: {to_email!r}")
        return False
    if not SENDGRID_API_KEY:
        print(f"WARN: SENDGRID_API_KEY not set; would have sent to {to_email}")
        return False

    subj = subject or "Your SafeBank AI Simulation Statement"
    try:
        sg = SendGridAPIClient(SENDGRID_API_KEY)
        msg = Mail(
            from_email=From(FROM_EMAIL, FROM_NAME),
            to_emails=[to_email],  # do NOT reuse across recipients
            subject=subj,
            html_content=html_body,
        )
        resp = sg.send(msg)
        print(f"Sent statement to {to_email}: {getattr(resp, 'status_code', 'unknown')}")
        return 200 <= getattr(resp, "status_code", 0) < 300
    except Exception as e:
        status = getattr(e, "status_code", None)
        body   = getattr(e, "body", None)
        print(f"ERROR sending to {to_email}: {type(e).__name__} status={status} body={body}")
        return False

# ------------------ helpers ------------------
def _fmt_money(n: float) -> str:
    return f"{n:,.0f}"

def _valid_email(addr: str | None) -> bool:
    return bool(addr and "@" in addr)

def _str_between(col, lo, hi):
    # date_key is 'YYYY-MM', so lexicographic compare works
    return and_(col >= lo, col <= hi)

def pick(obj, *names, default=None):
    """Return the first existing, non-None attribute on obj; else default."""
    for n in names:
        if hasattr(obj, n):
            v = getattr(obj, n)
            if v is not None:
                return v
    return default

# ------------------ statement payload builder ------------------
def build_statement_dict(db, session, user, st) -> dict:
    # ---- immutable starting cash from CashSeed (must exist for this session) ----
    cs = db.execute(
        select(CashSeed).where(CashSeed.session_id == session.id, CashSeed.user_id == user.id)
    ).scalars().first()
    if not cs:
        # Skip emailing this user if there is no seed — prevents wrong numbers
        raise ValueError(f"No CashSeed for user {user.id} in session {session.id}")

    cash_given_val = float(cs.amount)

    # ---- current unit value and ending total value (cash + units * unit_price) ----
    pool = float(pick(st, "pool_value", "portfolio_value", default=0.0) or 0.0)
    units_total = float(pick(st, "total_units", "totalUnits", default=0.0) or 0.0)
    unit_val = (pool / units_total) if units_total > 0 else 0.0

    user_cash  = float(pick(user, "cash", default=0.0) or 0.0)
    user_units = float(pick(user, "units", default=0.0) or 0.0)
    ending_value = round(user_cash + user_units * unit_val, 2)

    # ---- Total Gain = (cash_remaining + portfolio) - original seed ----
    gain_dollars_val = ending_value - cash_given_val
    gain_dollars = round(gain_dollars_val, 2)
    gain_pct = round((gain_dollars_val / cash_given_val) * 100, 2) if cash_given_val > 0 else 0.0

    # ---- principal (informational)
    start_principal = round(float(pick(user, "total_deposited", "totalDeposited", default=0.0) or 0.0), 2)

    # ---- transactions for tables ----
    txs = db.execute(
        select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.id.asc())
    ).scalars().all()

    def _fmt(n): return f"{n:,.0f}"
    deposits, withdrawals = [], []
    for t in txs:
        dk = pick(
            t, "date_key", "dateKey",
            default=f"{int(pick(st, 'current_year', default=0)):04d}-{int(pick(st, 'current_month', default=1)):02d}"
        )
        amount = float(getattr(t, "amount", 0) or 0)
        reason = "Manual Deposit" if amount > 0 else "Manual Withdraw"
        line = {"date_key": dk, "amount": _fmt(abs(amount)), "reason": reason}
        (deposits if amount > 0 else withdrawals).append(line)

    # ---- AI yearly gains (global) ----
    ai_yearly = compute_ai_yearly_gains(db, session)

    # ---- end key (last history row) ----
    ph_last = db.execute(
        select(PortfolioHistory)
        .where(PortfolioHistory.session_id == session.id)
        .order_by(PortfolioHistory.id.desc())
    ).scalars().first()
    end_key = pick(ph_last, "date_key", "dateKey", default=f"{SIM_END_YEAR}-12") if ph_last else f"{SIM_END_YEAR}-12"

    # ---- start display date ----
    start_year = int(pick(user, "start_year", "startYear", default=pick(session, "start_year", default=0)) or 0)
    start_display_key = (
        f"{start_year:04d}-01"
        if start_year > 0
        else f"{pick(st, 'current_year', default=0):04d}-{int(pick(st, 'current_month', default=1)):02d}"
    )

    # Months active (safe)
    def _month_span_safe(user_start_year: int, current_end_key: str) -> int:
        try:
            y, m = map(int, current_end_key.split("-"))
        except Exception:
            return 0
        start_y = max(int(user_start_year or SIM_START_YEAR), SIM_START_YEAR)
        return (y - start_y) * 12 + m

    return {
        "session_start": f"{SIM_START_YEAR}-01",
        "session_end": end_key,
        "user": {"name": user.name, "start_year": start_year, "email": user.email},
        "cash_given": _fmt_money(round(cash_given_val, 2)),   # from CashSeed
        "cash_given_when": start_display_key,
        "ending_total_value": _fmt_money(ending_value),
        "start_principal": _fmt_money(start_principal),
        "gain_dollars": _fmt_money(gain_dollars),             # ending - seed
        "gain_pct": gain_pct,
        "months_active": _month_span_safe(start_year, end_key),
        "deposits": deposits,
        "withdrawals": withdrawals,
        "ai_yearly": ai_yearly,
    }

# ------------------ email sending ------------------
def send_statements_for_current_session():
    """
    Email statements only to users who participated in the *current* session:
      - user.session_id == current_session.id
      - AND user has at least one row in transactions with date_key in [min_key, max_key]
        (uses raw SQL text to avoid ORM column mapping issues)
      - If the date_key filter fails (column not mapped or NULLs), we fall back to 'any tx exists'.
    """
    db = SessionLocal()
    try:
        # Current session and runtime state
        s: SimSession | None = db.execute(
            select(SimSession).order_by(SimSession.id.desc())
        ).scalars().first()
        if not s:
            print("No session found; nothing to email.")
            return False

        st: RuntimeState | None = db.execute(
            select(RuntimeState).where(RuntimeState.session_id == s.id)
        ).scalars().first()
        if not st:
            print("No runtime state; aborting email send.")
            return False

        # Determine the date window for this session from portfolio_history
        min_key, max_key = db.execute(
            select(
                func.min(PortfolioHistory.date_key),
                func.max(PortfolioHistory.date_key),
            ).where(PortfolioHistory.session_id == s.id)
        ).first() or (None, None)

        # If there is no history yet, narrow to current sim month (avoids pulling stale tx)
        if not min_key or not max_key:
            cur_key = f"{int(pick(st, 'current_year', default=SIM_START_YEAR)):04d}-{int(pick(st, 'current_month', default=1)):02d}"
            min_key = max_key = cur_key

        # All users in this session (we'll filter them in Python with raw SQL checks)
        users_in_session = db.execute(
            select(User).where(User.session_id == s.id)
        ).scalars().all()

        participants: list[User] = []
        for u in users_in_session:
            # Try strict participation: tx with date_key in window
            strict = db.execute(
                text("""
                    SELECT 1
                    FROM transactions
                    WHERE user_id = :uid
                      AND date_key >= :kmin
                      AND date_key <= :kmax
                    LIMIT 1
                """),
                {"uid": u.id, "kmin": min_key, "kmax": max_key},
            ).first()

            if strict:
                participants.append(u)
                continue

            # Fallback: include users who have *any* transaction row at all
            any_tx = db.execute(
                text("SELECT 1 FROM transactions WHERE user_id = :uid LIMIT 1"),
                {"uid": u.id},
            ).first()
            if any_tx:
                participants.append(u)

        if not participants:
            print(f"No participants for session {s.id} in {min_key}..{max_key}.")
            return False

        print(f"Emailing {len(participants)} participant(s) for session {s.id}…")

        tmpl = env.get_template("statement_email.html")

        # Send a fresh, per-user email
        for u in participants:
            if not _valid_email(u.email):
                continue
            try:
                # build_statement_dict must pull cash_given from CashSeed
                data = build_statement_dict(db, s, u, st)
            except Exception as ex:
                print(f"Skipping user {u.id} ({u.email}) — {ex}")
                continue

            html = tmpl.render(**data)
            ok = send_statement_email(u.email, u.name, html)
            if not ok:
                # Already logged; continue with others
                continue

        return True

    finally:
        db.close()

# ------------------ yearly gains ------------------
def compute_ai_yearly_gains(db, session) -> list[dict]:
    """Return [{year, end_value, pct_change}] using PortfolioHistory.(portfolio_value|pool_value)."""
    rows = db.execute(
        select(PortfolioHistory)
        .where(PortfolioHistory.session_id == session.id)
        .order_by(PortfolioHistory.id.asc())
    ).scalars().all()

    last_by_year = {}
    for r in rows:
        y = int(r.date_key.split("-")[0])
        end_val = getattr(r, "pool_value", None) or getattr(r, "portfolio_value", None) or 0.0
        last_by_year[y] = end_val

    out = []
    prev = None
    for y in sorted(last_by_year.keys()):
        val = last_by_year[y]
        if prev is None or prev <= 0:
            pct = 0.0
        else:
            pct = ((val - prev) / prev) * 100.0
        out.append({"year": y, "end_value": round(val, 2), "pct_change": round(pct, 2)})
        prev = val
    return out
