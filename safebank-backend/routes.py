from flask import Blueprint, jsonify, request, abort
from sqlalchemy import select, delete
import random
from config import SessionLocal, SIM_START_YEAR, SIM_END_YEAR
from models import Session as SimSession, RuntimeState, User, PortfolioHistory, Transaction
from services.simulation import deposit, withdraw_safe
from utils import serialize_full_state
from sockets import socketio

bp = Blueprint("api", __name__, url_prefix="/api")

@bp.get("/session")
def get_or_create_session():
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        if not s:
            s = SimSession(code="DEMO"); db.add(s); db.flush()
            st = RuntimeState(session_id=s.id, current_year=SIM_START_YEAR, current_month=1,
                              total_deposits=0.0, pool_value=0.0, total_units=0.0, is_running=0)
            db.add(st); db.commit()
        return jsonify(serialize_full_state(db, s))
    finally:
        db.close()

@bp.post("/users")
def add_user():
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        name = data.get("name","").strip()
        email = data.get("email","").strip().lower()
        password = data.get("password","pass")
        if not name or not email:
            abort(400, "name and email required")

        s = db.execute(select(SimSession)).scalars().first()

        # Randomize starting cash + start year (server-authoritative)
        cash = random.randint(3000, 15000)
        start_year = random.randint(SIM_START_YEAR, SIM_END_YEAR)

        u = User(session_id=s.id, name=name, email=email, password=password,
                 start_year=start_year, cash=float(cash),
                 total_deposited=0.0, units=0.0)
        db.add(u); db.commit()

        # broadcast updated state (so leaderboard/admin update)
        socketio.emit("state_update", serialize_full_state(db, s))

        return jsonify({"ok": True, "userId": u.id, "cash": u.cash, "startYear": u.start_year})
    finally:
        db.close()

@bp.post("/login")
def login():
    db = SessionLocal()
    try:
        data = request.get_json(force=True)
        name = data.get("name","").strip()
        password = data.get("password","")
        s = db.execute(select(SimSession)).scalars().first()
        u = db.execute(select(User).where(User.session_id==s.id, User.name==name)).scalars().first()
        if not u or u.password != password:
            return jsonify({"ok": False, "reason": "invalid"}), 401
        return jsonify({"ok": True, "userId": u.id})
    finally:
        db.close()

@bp.get("/portfolio/<int:user_id>")
def portfolio_user(user_id: int):
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        full = serialize_full_state(db, s)
        # return only the one user + shared context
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
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
        u = db.get(User, user_id)
        # deposit allowed once sim reaches user's start_year
        if st.current_year < u.start_year:
            return jsonify({"ok": False, "reason": "not_started"}), 400
        before_cash = u.cash
        deposit(db, u, st, amount)
        # deposit() reduces user.cash by the amount actually deposited.
        actually_deposited = max(0.0, before_cash - u.cash)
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
        s = db.execute(select(SimSession)).scalars().first()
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
    """Reset: new random cash/start_year for all users, clear tx/history, reset state & chart."""
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()

        # Clear transactions & history
        db.execute(delete(Transaction).where(Transaction.id >= 0))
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
        for u in users:
            u.cash = float(random.randint(3000, 15000))
            u.start_year = random.randint(SIM_START_YEAR, SIM_END_YEAR)
            u.total_deposited = 0.0
            u.units = 0.0

        # Seed first history row
        first_key = f"{SIM_START_YEAR:04d}-01"
        db.add(PortfolioHistory(session_id=s.id, date_key=first_key, portfolio_value=0.0, market_value=0.0))

        db.commit()
        socketio.emit("running", {"isRunning": False})
        socketio.emit("state_update", serialize_full_state(db, s))
        return jsonify({"ok": True})
    finally:
        db.close()
