from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, From
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from datetime import datetime
from config import SessionLocal, SIM_START_YEAR, SIM_END_YEAR
from models import Session as SimSession, RuntimeState, User, Transaction, PortfolioHistory, Prompt
import os
from sqlalchemy import select
from datetime import datetime

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html"])
)

def _fmt_money(n: float) -> str:
    return f"{n:,.0f}"

def _month_span(user_start_year: int, current_end_key: str) -> int:
    y, m = map(int, current_end_key.split("-"))
    # Active months from max(user_start_year, SIM_START) to end
    start_y = max(user_start_year, SIM_START_YEAR)
    return (y - start_y) * 12 + m

from sqlalchemy import select

from sqlalchemy import select

def build_statement_dict(db, session, user, st) -> dict:
    def month_key(y: int, m: int) -> str:
        return f"{y:04d}-{m:02d}"

    # Try to produce a YYYY-MM for a Transaction, even if 'date_key' doesn't exist
    def tx_date_key(t) -> str:
        # 1) If model has date_key
        if hasattr(t, "date_key") and t.date_key:
            return t.date_key
        # 2) Common timestamp fields
        for fld in ("created_at", "created", "timestamp", "ts"):
            val = getattr(t, fld, None)
            if isinstance(val, datetime):
                return f"{val.year:04d}-{val.month:02d}"
            # Some ORMs store as string
            if isinstance(val, str) and len(val) >= 7:
                try:
                    dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
                    return f"{dt.year:04d}-{dt.month:02d}"
                except Exception:
                    pass
        # 3) Year / month numeric fields
        for yfld, mfld in (("year", "month"), ("y", "m"), ("tx_year", "tx_month")):
            y = getattr(t, yfld, None)
            m = getattr(t, mfld, None)
            if isinstance(y, int) and isinstance(m, int) and 1 <= m <= 12:
                return f"{y:04d}-{m:02d}"
        # 4) Fallback: current sim month (not ideal, but safe for display)
        return month_key(st.current_year, st.current_month)

    # Ending value
    unit_val = (st.pool_value / st.total_units) if st.total_units > 0 else 0.0
    ending_value = round(user.units * unit_val, 2)

    # Starting principal = total_deposited
    start_principal = round(user.total_deposited, 2)
    gain_dollars = round(ending_value - start_principal, 2)
    gain_pct = round((gain_dollars / start_principal) * 100, 2) if start_principal > 0 else 0.0

    # All transactions for this user
    txs = db.execute(
        select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.id.asc())
    ).scalars().all()

    # Executed prompts (to infer reasons by (execute YYYY-MM, kind))
    user_prompts = db.execute(
        select(Prompt).where(
            Prompt.user_id == user.id,
            Prompt.decision == "yes",
            Prompt.executed == True,
        )
    ).scalars().all()

    prompts_by_id = {p.id: p for p in user_prompts}
    prompts_by_date_kind = {}
    for p in user_prompts:
        dk = month_key(p.execute_year, p.execute_month)
        prompts_by_date_kind.setdefault((dk, p.kind), []).append(p.title)

    def _fmt_money(n: float) -> str:
        return f"{n:,.0f}"

    deposits, withdrawals = [], []

    for t in txs:
        kind = "deposit" if (t.amount or 0) > 0 else "withdraw"
        dk = tx_date_key(t)

        # Try direct link first (only if your model has prompt_id), else infer by date/kind
        prompt_title = None
        t_prompt_id = getattr(t, "prompt_id", None)
        if t_prompt_id and t_prompt_id in prompts_by_id:
            prompt_title = prompts_by_id[t_prompt_id].title
        else:
            titles = prompts_by_date_kind.get((dk, kind), [])
            if titles:
                prompt_title = titles.pop(0)

        reason = prompt_title or ("Manual Deposit" if kind == "deposit" else "Manual Withdraw")
        line = {"date_key": dk, "amount": _fmt_money(abs(t.amount)), "reason": reason}

        if kind == "deposit":
            deposits.append(line)
        else:
            withdrawals.append(line)

    # Session end for display
    ph_last = db.execute(
        select(PortfolioHistory)
        .where(PortfolioHistory.session_id == session.id)
        .order_by(PortfolioHistory.id.desc())
    ).scalars().first()
    end_key = ph_last.date_key if ph_last else f"{SIM_END_YEAR}-12"

    def _month_span(user_start_year: int, current_end_key: str) -> int:
        y, m = map(int, current_end_key.split("-"))
        start_y = max(user_start_year, SIM_START_YEAR)
        return (y - start_y) * 12 + m

    return {
        "session_start": f"{SIM_START_YEAR}-01",
        "session_end": end_key,
        "user": {"name": user.name, "start_year": user.start_year, "email": user.email},
        "start_principal": _fmt_money(start_principal),
        "ending_value": _fmt_money(ending_value),
        "gain_dollars": _fmt_money(gain_dollars),
        "gain_pct": gain_pct,
        "months_active": _month_span(user.start_year, end_key),
        "deposits": deposits,
        "withdrawals": withdrawals,
    }

def send_statement_email(to_email: str, to_name: str, html_body: str):
    sg = SendGridAPIClient(os.environ["SENDGRID_API_KEY"])
    msg = Mail(
        from_email=From(os.environ.get("STATEMENT_FROM_EMAIL", "noreply@example.com"),
                        os.environ.get("STATEMENT_FROM_NAME", "SafeBank AI")),
        to_emails=to_email,
        subject="Your SafeBank AI Simulation Statement",
        html_content=html_body,
    )
    sg.send(msg)

def send_statements_for_current_session():
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id == s.id)).scalars().one()
        users = db.execute(select(User).where(User.session_id == s.id)).scalars().all()

        tmpl = env.get_template("statement_email.html")

        for u in users:
            if not u.email:
                continue
            data = build_statement_dict(db, s, u, st)
            html = tmpl.render(**data)
            send_statement_email(u.email, u.name, html)
        return True
    finally:
        db.close()
