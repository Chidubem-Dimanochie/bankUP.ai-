from config import SessionLocal, SIM_START_YEAR
from sqlalchemy import select
from models import Session as SimSession, RuntimeState, PortfolioHistory

def main():
    db = SessionLocal()
    try:
        s = db.execute(select(SimSession)).scalars().first()
        if not s:
            print("Run GET /api/session once to initialize."); return
        st = db.execute(select(RuntimeState).where(RuntimeState.session_id==s.id)).scalars().one()
        first_key = f"{SIM_START_YEAR:04d}-01"
        exists = db.execute(select(PortfolioHistory).where(
            (PortfolioHistory.session_id==s.id) & (PortfolioHistory.date_key==first_key)
        )).scalars().first()
        if not exists:
            db.add(PortfolioHistory(session_id=s.id, date_key=first_key, portfolio_value=0.0, market_value=0.0))
            db.commit(); print("Seeded initial history.")
        else:
            print("History already seeded.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
