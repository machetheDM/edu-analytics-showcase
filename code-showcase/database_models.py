"""
EduAnalytics Database Models — Architecture Excerpt
==================================================
From database.py (35KB full file)

Shows the SQLAlchemy ORM design, authentication, and RBAC seeding.
Sensitive data (default account passwords) has been replaced with
placeholder comments.
"""
from __future__ import annotations

from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, DateTime, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker, make_transient
from datetime import datetime
import binascii
import hashlib
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "eduanalytics.db")

Base = declarative_base()


class Learner(Base):
    """Learner information matching Excel structure"""
    __tablename__ = "learners"
    
    id = Column(Integer, primary_key=True)
    surname = Column(String(100), nullable=False)
    gender = Column(String(10))  # M, F
    grade = Column(String(10))
    learner_number = Column(String(20), unique=True)
    is_active = Column(Boolean, default=True)
    is_progressed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    marks = relationship("Mark", back_populates="learner")
    
    def __repr__(self):
        return f"<Learner(id={self.id}, surname='{self.surname}', grade='{self.grad}')>"


class Subject(Base):
    """Subjects matching Excel columns"""
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    is_core = Column(Boolean, default=False)
    exclude_from_aps = Column(Boolean, default=False)
    max_mark = Column(Integer, default=100)
    is_active = Column(Boolean, default=True)
    
    marks = relationship("Mark", back_populates="subject")


class Mark(Base):
    """Individual learner marks per subject"""
    __tablename__ = "marks"
    
    id = Column(Integer, primary_key=True)
    learner_id = Column(Integer, ForeignKey("learners.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    academic_term_id = Column(Integer, ForeignKey("academic_terms.id"), nullable=False)
    
    mark_value = Column(Integer)  # 0-100
    mark_status = Column(String(10))  # "L", "SL", or None
    level = Column(Integer)  # CAPS level 1-7
    points = Column(Integer)  # APS points
    
    entered_by = Column(String(100))
    entered_at = Column(DateTime, default=datetime.utcnow)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    learner = relationship("Learner", back_populates="marks")
    subject = relationship("Subject", back_populates="marks")


class User(Base):
    """Application users with role-based access"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100))
    role = Column(String(20), nullable=False)  # Admin, HOD, Teacher, Principal, Deputy
    department = Column(String(10))
    password_hash = Column(String(200), nullable=False)
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


# ── Password helpers ──────────────────────────────────────────────────────────

def _hash_password(password: str) -> str:
    """Return a salted PBKDF2-SHA256 hash string (salt:dk both hex-encoded)."""
    salt = os.urandom(16)
    dk   = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 10_000)
    return binascii.hexlify(salt).decode() + ":" + binascii.hexlify(dk).decode()


def _verify_password(password: str, stored: str) -> bool:
    """Verify a plaintext password against a stored hash from _hash_password."""
    try:
        salt_hex, dk_hex = stored.split(":", 1)
    except ValueError:
        return False
    salt = binascii.unhexlify(salt_hex)
    dk   = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 10_000)
    return binascii.hexlify(dk).decode() == dk_hex


def authenticate(username: str, password: str):
    """Return a detached User if credentials are valid, else None."""
    session = get_session()
    try:
        user = (session.query(User)
                .filter(User.username  == username.strip().lower(),
                        User.is_active.is_(True))
                .first())
        if user and _verify_password(password, user.password_hash):
            user.last_login = datetime.utcnow()
            session.commit()
            session.refresh(user)
            session.expunge(user)
            make_transient(user)
            return user
        return None
    finally:
        session.close()


# ── Default user accounts ─────────────────────────────────────────────────────
# Roles: Admin, HOD, Principal, Deputy, Teacher
# Passwords are hashed with PBKDF2-SHA256 at seed time.
# (Specific account list omitted for privacy)


def seed_users():
    """Create default Admin and HOD accounts if they do not exist yet.
    Also upgrades any legacy placeholder hashes.  Safe to call every launch."""
    session = get_session()
    try:
        # ... seeding logic ...
        session.commit()
    except Exception as exc:
        session.rollback()
        print(f"seed_users error: {exc}")
    finally:
        session.close()


def get_session():
    """Get database session"""
    engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()
