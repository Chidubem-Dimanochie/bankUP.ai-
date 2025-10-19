import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()
SECRET_KEY   = os.getenv("SECRET_KEY", "dev-secret")
DATABASE_URL = os.getenv("DATABASE_URL")
SIM_SPEED_MS = int(os.getenv("SIM_SPEED_MS", "250"))
SIM_START_YEAR = int(os.getenv("SIM_START_YEAR", "1990"))
SIM_END_YEAR   = int(os.getenv("SIM_END_YEAR", "2026"))

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
