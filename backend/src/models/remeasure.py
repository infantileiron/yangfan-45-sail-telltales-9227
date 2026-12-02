from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.constants.workflow import Remeasure
from src.models.base import Base, new_id, utcnow


class RemeasureOrder(Base):
    __tablename__ = "remeasure_orders"
    __table_args__ = (UniqueConstraint("run_id", "sample_id", name="one_remeasure_per_sample"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    sample_id: Mapped[str] = mapped_column(String(120))
    session: Mapped[str] = mapped_column(String(120))
    start: Mapped[float]
    candidates: Mapped[list] = mapped_column(JSON)
    remaining: Mapped[list] = mapped_column(JSON)
    measurements: Mapped[dict] = mapped_column(JSON)
    next_field: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=Remeasure.PENDING.value, index=True)
    outcome: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
