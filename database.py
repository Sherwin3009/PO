import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, DateTime, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://sher:postgres@localhost:5432/po_automation"
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class POTracking(Base):
    __tablename__ = "po_tracking"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(100), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    file_hash = Column(String(64), unique=True, index=True, nullable=False)
    file_path = Column(Text, nullable=False)
    status = Column(String(50), default="PENDING", nullable=False)
    vendor_name = Column(String(255), nullable=True)
    po_number = Column(String(100), nullable=True)
    extracted_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class EmailTracking(Base):
    __tablename__ = "email_tracking"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(100), unique=True, index=True, nullable=False)
    total_files = Column(Integer, default=0)
    processed_files = Column(Integer, default=0)
    email_sent = Column(String(10), default="NO")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class VendorMemory(Base):
    __tablename__ = "vendor_memory"

    id = Column(Integer, primary_key=True, index=True)
    vendor_name = Column(String(255), unique=True, index=True, nullable=False)
    correction_notes = Column(Text, nullable=False)
    sample_json = Column(JSON, nullable=True)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


def init_db():
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Database tables initialized successfully.")