from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Enum, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(CITEXT, nullable=False, unique=True)
    password_hash = Column(Text, nullable=False)
    remarks = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    contacts = relationship("Contact", back_populates="creator")
    history = relationship("History", back_populates="user")


class ContactCategory(Base):
    __tablename__ = "contact_categories"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(Text, nullable=False, unique=True)
    description = Column(Text)

    contacts = relationship("Contact", back_populates="category")


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("email", name="uq_contacts_email"),
        Index("idx_contacts_category_id", "category_id"),
        Index("idx_contacts_created_by", "created_by"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(Text, nullable=False)
    phone = Column(Text)
    address = Column(Text)
    email = Column(CITEXT)
    category_id = Column(Integer, ForeignKey("contact_categories.id", ondelete="SET NULL"))
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    category = relationship("ContactCategory", back_populates="contacts")
    creator = relationship("User", back_populates="contacts")
    history = relationship("History", back_populates="contact")


TaskStatus = Enum("pending", "in_progress", "done", "failed", name="task_status", create_type=False)


class History(Base):
    __tablename__ = "history"
    __table_args__ = (
        Index("idx_history_contact_id", "contact_id"),
        Index("idx_history_user_id", "user_id"),
        Index("idx_history_occurred_at", "occurred_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    task = Column(Text, nullable=False)
    status = Column(TaskStatus, nullable=False, server_default="pending")
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))

    contact = relationship("Contact", back_populates="history")
    user = relationship("User", back_populates="history")


class Settings(Base):
    __tablename__ = "settings"
    __table_args__ = (
        CheckConstraint("one_row IS TRUE", name="chk_settings_one_row_true"),
        UniqueConstraint("one_row", name="uq_settings_one_row"),
    )

    id = Column(Integer, primary_key=True, index=True)
    api_url = Column(Text, nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    one_row = Column(Boolean, nullable=False, default=True)

