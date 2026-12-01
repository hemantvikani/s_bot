from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    username = Column(String(64), primary_key=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    date_of_birth = Column(Date, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    must_change_password = Column(Boolean, default=False, nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    chat_hits = relationship("ChatHit", back_populates="user", cascade="all, delete-orphan")
    feedbacks = relationship("ChatFeedback", back_populates="user", cascade="all, delete-orphan")


class BranchUser(Base):
    __tablename__ = "branch_users"

    branch_code = Column(String(32), primary_key=True, index=True, nullable=False)
    username = Column(String(64), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    branch_name = Column(String(255), nullable=False)
    city_name = Column(String(255), nullable=True)
    zone_name = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_username = Column(String(64), ForeignKey("users.username"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_activity_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="sessions")
    chat_hits = relationship("ChatHit", back_populates="session", cascade="all, delete-orphan")
    feedbacks = relationship("ChatFeedback", back_populates="session", cascade="all, delete-orphan")


class ChatHit(Base):
    __tablename__ = "chat_hits"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("user_sessions.id"), nullable=False)
    user_username = Column(String(64), ForeignKey("users.username"), nullable=False)
    query = Column(String(4000), nullable=False)
    answered = Column(Boolean, nullable=False)
    confidence = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("UserSession", back_populates="chat_hits")
    user = relationship("User", back_populates="chat_hits")


class ChatFeedback(Base):
    __tablename__ = "chat_feedback"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("user_sessions.id"), nullable=False)
    user_username = Column(String(64), ForeignKey("users.username"), nullable=False)
    is_positive = Column(Boolean, nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("UserSession", back_populates="feedbacks")
    user = relationship("User", back_populates="feedbacks")


class IncidentCase(Base):
    __tablename__ = "incident_cases"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String(64), unique=True, index=True, nullable=False)
    session_id = Column(Integer, ForeignKey("user_sessions.id"), nullable=False)
    user_username = Column(String(64), ForeignKey("users.username"), nullable=False)
    user_query = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    service_name = Column(String(255), nullable=True)
    form_data = Column(Text, nullable=False)
    status = Column(String(64), nullable=False, default="Submitted")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("UserSession")
    user = relationship("User")


class AgentWorkflowEvent(Base):
    __tablename__ = "agent_workflow_events"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(String(36), index=True, nullable=False)
    session_id = Column(Integer, ForeignKey("user_sessions.id"), index=True, nullable=False)
    event_type = Column(String(64), index=True, nullable=False)
    next_action = Column(String(32), nullable=True)
    outcome = Column(String(64), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    incident_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("UserSession")


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True)
    user_username = Column(String(64), ForeignKey("users.username"), nullable=False)
    otp_code = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)

    user = relationship("User")
