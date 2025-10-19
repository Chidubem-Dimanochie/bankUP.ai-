from sqlalchemy import select
from models import User, PortfolioHistory
from services.simulation import unit_value

def serialize_full_state(db, s):
    st = s.state
    users = db.execute(select(User).where(User.session_id==s.id)).scalars().all()
    uv = unit_value(st)

    users_json = []
    for u in users:
        current_value = u.units * uv
        safe_value = max(current_value, u.total_deposited)
        gain = ((current_value - u.total_deposited)/u.total_deposited*100) if u.total_deposited>0 else 0
        users_json.append({
            "id": u.id, "name": u.name,
            "startYear": u.start_year,
            "cash": round(u.cash,2),
            "totalDeposited": round(u.total_deposited,2),
            "units": u.units,
            "currentValue": round(current_value,2),
            "safeValue": round(safe_value,2),
            "gainPct": round(gain,2),
        })

    hist = db.execute(
        select(PortfolioHistory).where(PortfolioHistory.session_id==s.id).order_by(PortfolioHistory.id.asc())
    ).scalars().all()

    return {
        "sessionId": s.id,
        "currentDate": f"{st.current_year:04d}-{st.current_month:02d}",
        "totalDeposits": round(st.total_deposits,2),
        "currentPoolValue": round(st.pool_value,2),
        "totalUnits": st.total_units,
        "portfolioHistory": [
            {"date": h.date_key, "portfolioValue": round(h.portfolio_value,2), "marketValue": round(h.market_value,2)}
            for h in hist
        ],
        "users": users_json
    }
