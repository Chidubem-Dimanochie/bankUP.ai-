from flask_socketio import SocketIO, emit
from config import SessionLocal, SIM_SPEED_MS, SIM_START_YEAR, SIM_END_YEAR
from sqlalchemy import select
from models import Session as SimSession, RuntimeState, PortfolioHistory, User
from services.simulation import monthly_tick
from utils import serialize_full_state



socketio = SocketIO(cors_allowed_origins="*")

def summary(db, s):
    st = s.state
    last = db.execute(
        select(PortfolioHistory).where(PortfolioHistory.session_id==s.id).order_by(PortfolioHistory.id.desc())
    ).scalars().first()
    mk = last.market_value if last else 0.0
    return {
        "currentDate": f"{st.current_year:04d}-{st.current_month:02d}",
        "totalDeposits": round(st.total_deposits,2),
        "currentPoolValue": round(st.pool_value,2),
        "totalUnits": st.total_units,
        "lastMarketValue": mk
    }

def broadcast_state():
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        socketio.emit("state_update", serialize_full_state(db, s))  # FULL state now
    finally:
        db.close()

@socketio.on("connect")
def on_connect():
    emit("connected", {"ok": True})

@socketio.on("toggle_run")
def toggle_run(data):
    run = bool(data.get("run", False))
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
        st.is_running = 1 if run else 0
        db.commit()
        socketio.emit("running", {"isRunning": bool(st.is_running)})
        if st.is_running:
            socketio.start_background_task(sim_loop)
    finally:
        db.close()

def sim_loop():
    while True:
        db = SessionLocal()
        try:
            s = db.execute(select(SimSession)).scalars().first()
            st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
            if not st.is_running or (st.current_year >= SIM_END_YEAR and st.current_month >= 12):
                break
            last = db.execute(
                select(PortfolioHistory).where(PortfolioHistory.session_id==s.id).order_by(PortfolioHistory.id.desc())
            ).scalars().first()
            last_market = last.market_value if last else 0.0
            res = monthly_tick(db, st, last_market)
            db.commit()
            socketio.emit("tick", {"date": res.date_key,
                                   "portfolioValue": round(res.pool_value,2),
                                   "marketValue": round(res.market_value,2)})
            broadcast_state()
        finally:
            db.close()
        socketio.sleep(SIM_SPEED_MS/1000.0)

@socketio.on("add_user")
def add_user(data):
    name = str(data.get("name","")).strip()
    password = str(data.get("password","pass"))
    cash = float(data.get("cash", 5000))
    start_year = int(data.get("startYear", SIM_START_YEAR))
    if not name: emit("error", {"message": "name required"}); return
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        u = User(session_id=s.id, name=name, password=password, start_year=start_year, cash=cash)
        db.add(u); db.commit()
        socketio.emit("user_added", {"id": u.id, "name": u.name})
        broadcast_state()
    finally:
        db.close()
