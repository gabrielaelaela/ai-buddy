"""ORM mappings for the schema managed by Alembic."""

from datetime import datetime

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, Identity,
    Integer, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB


# Общая база собирает описания таблиц для SQLAlchemy и Alembic
class Base(DeclarativeBase):
    pass


# Профиль сотрудника и ссылки на его buddy и руководителя
class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("buddy_id <> user_id", name="ck_users_buddy_not_self"),
        CheckConstraint("lead_id <> user_id", name="ck_users_lead_not_self"),
    )

    user_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    team: Mapped[str | None] = mapped_column(String(255))
    position: Mapped[str] = mapped_column(String(255))
    department: Mapped[str] = mapped_column(String(255))
    buddy_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="SET NULL")
    )
    lead_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="SET NULL")
    )


# Одно сообщение пользователя или ассистента с временем создания
class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
    )

    message_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="CASCADE")
    )
    content: Mapped[str] = mapped_column(Text)
    # Источники храним отдельно от текста: название, URL и тип источника
    sources: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"),
    )
    role: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


# Справочник чек-листов, которые можно назначать сотрудникам
class Checklist(Base):
    __tablename__ = "checklists"

    checklist_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    type: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    icon_path: Mapped[str] = mapped_column(String(255))


# Шаг чек-листа с уникальным номером внутри этого чек-листа
class ChecklistStep(Base):
    __tablename__ = "checklist_steps"
    __table_args__ = (
        CheckConstraint("step_number > 0", name="ck_checklist_steps_positive_number"),
        UniqueConstraint("checklist_id", "step_number", name="uq_checklist_steps_number", deferrable=True, initially="DEFERRED"),
        UniqueConstraint("step_code", name="uq_checklist_steps_code"),
        CheckConstraint("duration_value > 0", name="ck_checklist_steps_duration_positive"),
        CheckConstraint("duration_unit IN ('day', 'week', 'month')", name="ck_checklist_steps_duration_unit"),
    )

    step_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    step_code: Mapped[str] = mapped_column(String(100))
    checklist_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("checklists.checklist_id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    step_number: Mapped[int] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text)
    duration_value: Mapped[int] = mapped_column(Integer)
    duration_unit: Mapped[str] = mapped_column(String(10))


# Назначение чек-листа пользователю; пара ID образует первичный ключ
class UserChecklist(Base):
    __tablename__ = "user_checklists"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    checklist_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("checklists.checklist_id", ondelete="CASCADE"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


# Статус выполнения шага конкретным пользователем
class UserStepProgress(Base):
    __tablename__ = "user_step_progress"
    __table_args__ = (
        CheckConstraint(
            "status IN ('not_started', 'completed')",
            name="ck_user_step_progress_status",
        ),
        CheckConstraint(
            "(status = 'completed' AND completed_at IS NOT NULL) OR "
            "(status <> 'completed' AND completed_at IS NULL)",
            name="ck_user_step_progress_completed_at",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    step_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("checklist_steps.step_id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(30), server_default=text("'not_started'"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
