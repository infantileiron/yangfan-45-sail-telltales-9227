from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from src.config.settings import Session
from src.constants.workflow import Decision, Stage
from src.models.remeasure import RemeasureOrder
from src.services.remeasure import order_view
from src.services.reviews import lookup
from src.services.runs import require
from .handoff import project_handoff

router = APIRouter()


@router.get("/domain/sailing-replay/{run_id}", summary="课节教练回看单")
def get_handoff(run_id: str):
    with Session() as db:
        run = require(db, run_id)
        if run.status != Stage.SUCCEEDED.value or run.result is None:
            raise HTTPException(409, "实算完成后才能查询业务交接单。")
        review = lookup(db, run_id)
        approved = set(review.samples) if review and review.decision == Decision.APPROVE.value else set()
        orders = db.scalars(select(RemeasureOrder).where(RemeasureOrder.run_id == run_id)
                            .order_by(RemeasureOrder.created_at, RemeasureOrder.id))
        return {"run_id": run.id, **project_handoff(run.result, approved, [order_view(order) for order in orders])}
