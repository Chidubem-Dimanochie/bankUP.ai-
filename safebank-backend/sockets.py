from prompts import ensure_prompt_pipeline, ask_due_prompts, execute_due_prompts
from flask_socketio import SocketIO, emit
from sqlalchemy import select
from config import SessionLocal, SIM_SPEED_MS, SIM_END_YEAR
from models import Session as SimSession, RuntimeState, PortfolioHistory, User
from services.simulation import monthly_tick
from utils import serialize_full_state




# Admin creds (must match routes.py)
ADMIN_USER = "admin"
ADMIN_PASS = "admin"

socketio = SocketIO(cors_allowed_origins="*")

def broadcast_state():
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        socketio.emit("state_update", serialize_full_state(db, s))
    finally:
        db.close()

@socketio.on("connect")
def on_connect():
    emit("connected", {"ok": True})

@socketio.on("toggle_run")
def toggle_run(data):
    # Enforce admin here too
    name = str(data.get("name", ""))
    password = str(data.get("password", ""))
    if not (name == ADMIN_USER and password == ADMIN_PASS):
        emit("error", {"message": "forbidden (admin only)"})
        return

    run = bool(data.get("run", False))
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id == s.id)).scalars().one()
        st.is_running = 1 if run else 0
        db.commit()
        # Broadcast running state (all clients)
        socketio.emit("running", {"isRunning": bool(st.is_running)})
        if st.is_running:
            socketio.start_background_task(sim_loop)
    finally:
        db.close()

def sim_loop():
    """Run the month-by-month simulation with prompts asked/executed BEFORE time advances."""
    while True:
        db = SessionLocal()
        try:
            s = db.execute(select(SimSession)).scalars().first()
            st = db.execute(
                select(RuntimeState).where(RuntimeState.session_id == s.id)
            ).scalars().one()

            # stop if paused
            if not st.is_running:
                break

            # stop at end (Dec of SIM_END_YEAR)
            if st.current_year >= SIM_END_YEAR and st.current_month >= 12:
                st.is_running = 0
                db.commit()
                socketio.emit("running", {"isRunning": False})
                from emailing import send_statements_for_current_session
                socketio.start_background_task(send_statements_for_current_session)
                break

            # 1) make sure each eligible user has their pipeline started (first prompt)
            ensure_prompt_pipeline(db, s, st)

            # 2) for the CURRENT month, ask due prompts (so they show immediately)
            prompt_events = ask_due_prompts(db, s, st)
            for ev in prompt_events:
                socketio.emit("prompt", ev)

            # 3) execute any accepted prompts whose execute date is THIS month
            changed, notifications = execute_due_prompts(db, s, st)
            for note in notifications:
                socketio.emit("notify", note)

            # if portfolio changed due to scheduled actions, push a full-state update
            if changed:
                socketio.emit("state_update", serialize_full_state(db, s))

            # 4) now advance one month and emit the tick for charts
            last = db.execute(
                select(PortfolioHistory)
                .where(PortfolioHistory.session_id == s.id)
                .order_by(PortfolioHistory.id.desc())
            ).scalars().first()
            last_market = last.market_value if last else 0.0

            res = monthly_tick(db, st, last_market)
            db.commit()

            # light tick for chart
            socketio.emit("tick", {
                "date": res.date_key,
                "portfolioValue": round(res.pool_value, 2),
                "marketValue": round(res.market_value, 2),
            })

            # full state after the month advances so leaderboard/portfolio refresh
            socketio.emit("state_update", serialize_full_state(db, s))

        finally:
            db.close()

        socketio.sleep(SIM_SPEED_MS / 1000.0)

@socketio.on("add_user")
def add_user(data):
    name = str(data.get("name", "")).strip()
    password = str(data.get("password", "pass"))
    cash = float(data.get("cash", 5000))
    start_year = int(data.get("startYear", 2015))
    if not name:
        emit("error", {"message": "name required"})
        return
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        u = User(session_id=s.id, name=name, password=password, start_year=start_year, cash=cash)
        db.add(u)
        db.commit()
        socketio.emit("user_added", {"id": u.id, "name": u.name})
        broadcast_state()
    finally:
        db.close()
