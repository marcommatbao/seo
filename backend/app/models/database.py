import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Lấy DATABASE_URL từ biến môi trường, dùng SQLite tạm nếu không có PostgreSQL
# URL chuẩn PostgreSQL: "postgresql://user:password@localhost:5432/genseo"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./genseo_local.db")
# Nền tảng (Vibe Host, Heroku-style) có thể tiêm "postgres://" — SQLAlchemy 2 chỉ nhận
# "postgresql://" (Phase 7: bản template tự chạy với CSDL do nền tảng cấp).
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

# Nếu dùng SQLite cho tiện test, cần check_same_thread=False. Với PostgreSQL thì bỏ đi.
connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

# Khởi tạo engine — pool_pre_ping checks connection health before use,
# preventing "server closed connection" errors on long async gaps requests.
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

# Tạo Session
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class cho các model SQLAlchemy
Base = declarative_base()

# Dependency dùng cho FastAPI
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
