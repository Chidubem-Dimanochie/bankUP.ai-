from services.seeding import regenerate_cash_seeds_for_session
from services.seeding import ensure_cash_seed
from flask import Blueprint, jsonify, request, abort
from sqlalchemy import select, delete
import random
from config import SessionLocal, SIM_START_YEAR, SIM_END_YEAR
from models import Session as SimSession, RuntimeState, User, PortfolioHistory, Transaction
from services.simulation import deposit, withdraw_safe
from utils import serialize_full_state
from sockets import socketio
from models import Prompt, Notification
from prompts import month_key
from prompts import schedule_next_after_answer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


bp = Blueprint("api", __name__, url_prefix="/api")

ADMIN_USER = "admin"
ADMIN_PASS = "admin"
ADMIN_EMAIL = "admin@local"

def ensure_session(db):
    s = db.execute(select(SimSession)).scalars().first()
    if not s:
        s = SimSession(code="DEMO"); db.add(s); db.flush()
        st = RuntimeState(session_id=s.id, current_year=SIM_START_YEAR, current_month=1,
                          total_deposits=0.0, pool_value=0.0, total_units=0.0, is_running=0)
        db.add(st); db.commit()
    return s

@bp.get("/session")
def get_or_create_session():
    db = SessionLocal()
    try:
        s = ensure_session(db)
        return jsonify(serialize_full_state(db, s))
    finally:
        db.close()



@bp.post("/users")
def add_user():
    """Register: username + email + password. If email exists in this session, behave like login."""
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        name = str(data.get("name","")).strip()
        email = str(data.get("email","")).strip().lower()
        password = str(data.get("password",""))
        if not name or not email or not password:
            abort(400, "name, email, password required")

        s = ensure_session(db)

        # Check if email already exists for this session
        existing = db.execute(
            select(User).where(User.session_id==s.id, User.email==email)
        ).scalars().first()

        if existing:
            # If password matches, treat as login (return same shape used by /login)
            if existing.password == password:
                is_admin = (existing.name == ADMIN_USER and existing.password == ADMIN_PASS)
                return jsonify({"ok": True, "userId": existing.id, "isAdmin": is_admin})
            # Otherwise tell the client it's already taken (could prompt to login)
            return jsonify({"ok": False, "reason": "email_in_use"}), 409

        # Create new user (random cash, random start_year)
        import random
        cash = float(random.randint(3000, 15000))
        start_year = random.randint(SIM_START_YEAR, SIM_END_YEAR)

        u = User(session_id=s.id, name=name, email=email, password=password,
                 start_year=start_year, cash=cash, total_deposited=0.0, units=0.0)
        db.add(u)
        seed_amt = ensure_cash_seed(db, s.id, u.id)  # creates if missing, or returns existing
        u.cash = seed_amt
        u.units = 0.0
        u.total_deposited = 0.0
        db.commit()

        is_admin = (name == ADMIN_USER and password == ADMIN_PASS)

        socketio.emit("state_update", serialize_full_state(db, s))
        return jsonify({"ok": True, "userId": u.id, "isAdmin": is_admin})
    finally:
        db.close()

@bp.get("/portfolio/<int:user_id>")
def portfolio_user(user_id: int):
    """Return full state but with only the requested user in users[]."""
    db = SessionLocal()
    try:
        s = ensure_session(db)
        full = serialize_full_state(db, s)
        users = [u for u in full["users"] if u["id"] == user_id]
        if not users:
            return jsonify({"ok": False, "reason":"not_found"}), 404
        full["users"] = users
        return jsonify(full)
    finally:
        db.close()

@bp.post("/deposit")
def api_deposit():
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        user_id = int(data["userId"]); amount = float(data["amount"])
        s = ensure_session(db)
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
        u = db.get(User, user_id)
        if st.current_year < u.start_year:
            return jsonify({"ok": False, "reason": "not_started"}), 400
        before_cash = u.cash
        deposit(db, u, st, amount)
        actually_deposited = max(0.0, before_cash - u.cash)  # what really went in
        st.total_deposits += actually_deposited
        db.commit()
        socketio.emit("state_update", serialize_full_state(db, s))
        return jsonify({"ok": True})
    finally:
        db.close()

@bp.post("/withdraw")
def api_withdraw():
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        user_id = int(data["userId"]); amount = float(data["amount"])
        s = ensure_session(db)
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
        u = db.get(User, user_id)
        before = u.total_deposited
        withdraw_safe(db, u, st, amount)
        principal_reduced = max(0.0, before - u.total_deposited)
        st.total_deposits -= principal_reduced
        db.commit()
        socketio.emit("state_update", serialize_full_state(db, s))
        return jsonify({"ok": True})
    finally:
        db.close()

@bp.post("/reset")
def reset_all():
    """Reset everything — only allowed for admin/admin."""
    db = SessionLocal()
    try:
        data = request.get_json(silent=True) or {}
        name = str(data.get("name",""))
        password = str(data.get("password",""))
        if not (name == ADMIN_USER and password == ADMIN_PASS):
            return jsonify({"ok": False, "reason": "forbidden"}), 403

        s = ensure_session(db)
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()

        # Clear transactions & history
        db.execute(delete(Transaction))
        db.execute(delete(PortfolioHistory).where(PortfolioHistory.session_id == s.id))

        # Reset runtime state
        st.current_year = SIM_START_YEAR
        st.current_month = 1
        st.total_deposits = 0.0
        st.pool_value = 0.0
        st.total_units = 0.0
        st.is_running = 0

        # Re-randomize users
        users = db.execute(select(User).where(User.session_id==s.id)).scalars().all()
        db.execute(delete(Prompt))
        db.execute(delete(Notification))
        for u in users:
            u.cash = float(random.randint(3000, 15000))
            u.start_year = random.randint(SIM_START_YEAR, SIM_END_YEAR)
            u.total_deposited = 0.0
            u.units = 0.0

        # Seed first history row
        first_key = f"{SIM_START_YEAR:04d}-01"
        db.add(PortfolioHistory(session_id=s.id, date_key=first_key, portfolio_value=0.0, market_value=0.0))

        regenerate_cash_seeds_for_session(db, s.id)
        db.commit()
        socketio.emit("running", {"isRunning": False})
        socketio.emit("state_update", serialize_full_state(db, s))
        return jsonify({"ok": True})
    finally:
        db.close()

@bp.post("/prompts/respond")
def respond_prompt():
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        prompt_id = int(data["promptId"])
        decision = str(data["decision"]).lower()  # 'yes' | 'no'

        p = db.get(Prompt, prompt_id)
        if not p:
            return jsonify({"ok": False, "reason": "not_found"}), 404
        if p.decision is not None:
            return jsonify({"ok": True})  # already answered

        p.decision = "yes" if decision == "yes" else "no"
        db.commit()

        # Schedule NEXT prompt for this user exactly 1 year later (if they still need more)
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id == s.id)).scalars().one()


        schedule_next_after_answer(db, s, st, p.user_id, target_count=3)

        return jsonify({"ok": True})
    finally:
        db.close()

