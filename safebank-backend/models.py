from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, UniqueConstraint, Index, func
from sqlalchemy import Boolean, DateTime
from datetime import datetime

class Base(DeclarativeBase): pass


# models.py (add imports if missing)
from sqlalchemy import (
    Column, Integer, Float, DateTime, ForeignKey, UniqueConstraint, func
)
from sqlalchemy.orm import relationship

# ... your existing Base/other models ...

class CashSeed(Base):
    __tablename__ = "cash_seeds"
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    user_id    = Column(Integer, ForeignKey("users.id",    ondelete="CASCADE"), nullable=False)
    amount     = Column(Float, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("session_id", "user_id", name="uq_cashseed_session_user"),
    )

class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    state = relationship("RuntimeState", back_populates="session", uselist=False)
    history = relationship("PortfolioHistory", back_populates="session", cascade="all,delete-orphan")
    users = relationship("User", back_populates="session", cascade="all,delete-orphan")

class RuntimeState(Base):
    __tablename__ = "runtime_state"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), unique=True)
    current_year: Mapped[int] = mapped_column(Integer)
    current_month: Mapped[int] = mapped_column(Integer)  # 1..12
    total_deposits: Mapped[float] = mapped_column(Float, default=0.0)
    pool_value: Mapped[float] = mapped_column(Float, default=0.0)
    total_units: Mapped[float] = mapped_column(Float, default=0.0)
    is_running: Mapped[int] = mapped_column(Integer, default=0)
    session = relationship("Session", back_populates="state")

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255))  # NEW
    password: Mapped[str] = mapped_column(String(100), default="pass")  # demo
    start_year: Mapped[int] = mapped_column(Integer)
    cash: Mapped[float] = mapped_column(Float, default=0.0)
    total_deposited: Mapped[float] = mapped_column(Float, default=0.0)
    units: Mapped[float] = mapped_column(Float, default=0.0)
    session = relationship("Session", back_populates="users")

Index("ix_users_session", User.session_id)

class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))  # deposit|withdraw
    amount: Mapped[float] = mapped_column(Float)
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())

class PortfolioHistory(Base):
    __tablename__ = "portfolio_history"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    date_key: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    portfolio_value: Mapped[float] = mapped_column(Float, default=0.0)
    market_value: Mapped[float] = mapped_column(Float, default=0.0)
    session = relationship("Session", back_populates="history")
    __table_args__ = (UniqueConstraint("session_id", "date_key", name="uq_hist_month"),)


class Prompt(Base):
    __tablename__ = "prompts"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))  # 'withdraw' | 'deposit'
    percent: Mapped[float | None] = mapped_column(Float, nullable=True)  # e.g., 0.5, 0.2 ; null for 'all cash'
    all_cash: Mapped[bool] = mapped_column(Boolean, default=False)       # deposit all cash
    ask_year: Mapped[int] = mapped_column(Integer)
    ask_month: Mapped[int] = mapped_column(Integer)
    execute_year: Mapped[int] = mapped_column(Integer)
    execute_month: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(String(400))
    icon: Mapped[str] = mapped_column(String(64), default="🏦")
    asked: Mapped[bool] = mapped_column(Boolean, default=False)
    decision: Mapped[str | None] = mapped_column(String(10), nullable=True)  # 'yes' | 'no' | null
    executed: Mapped[bool] = mapped_column(Boolean, default=False)

class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    date_key: Mapped[str] = mapped_column(String(7))   # 'YYYY-MM'
    message: Mapped[str] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)