import math

from fastapi import HTTPException
from sqlalchemy import select

from src.business.profile import PROFILE
from src.business.remeasure import agree, next_measurement
from src.business.segments import SIGNALS
from src.config.settings import Session
from src.constants.workflow import Remeasure, Stage
from src.models.remeasure import RemeasureOrder
from src.schemas.resources import utc
from src.services import runs
from src.services.audit import record

BOUNDS = {field["key"]: (field.get("min", -math.inf), field.get("max", math.inf))
          for field in PROFILE["columns"] if field["type"] == "number"}
COACH_OUTCOME = dict(sailing="待判", confidence=0., decision="教练回看")


def order_view(order):
    alive = set(order.remaining)
    return {
        "id": order.id, "run_id": order.run_id, "sample_id": order.sample_id,
        "session": order.session, "start": order.start, "status": order.status,
        "next_field": order.next_field, "measurements": order.measurements,
        "total": len(order.candidates), "remaining": len(order.remaining),
        "candidates": [dict(candidate, alive=index in alive) for index, candidate in enumerate(order.candidates)],
        "outcome": order.outcome,
        "created_at": utc(order.created_at), "updated_at": utc(order.updated_at),
    }


def list_orders(run_id):
    with Session() as db:
        runs.require(db, run_id)
        orders = db.scalars(select(RemeasureOrder).where(RemeasureOrder.run_id == run_id)
                            .order_by(RemeasureOrder.created_at, RemeasureOrder.id))
        return [order_view(order) for order in orders]


def report(run_id, sample_id, body, actor):
    if body.field not in SIGNALS:
        raise HTTPException(422, f"补测项应为 {' / '.join(SIGNALS)}。")
    low, high = BOUNDS[body.field]
    value = float(body.value)
    if value < low or value > high:
        raise HTTPException(422, "补测回传值超出允许范围。")
    with Session.begin() as db:
        run = runs.require(db, run_id)
        if run.status != Stage.SUCCEEDED.value:
            raise HTTPException(409, "实算完成后才能回传补测读数。")
        order = db.scalar(select(RemeasureOrder)
                          .where(RemeasureOrder.run_id == run_id, RemeasureOrder.sample_id == sample_id)
                          .with_for_update())
        if order is None:
            raise HTTPException(404, "该片段没有补测单。")
        if body.field in order.measurements:
            if order.measurements[body.field] == value:
                return order_view(order)
            raise HTTPException(409, "该补测项已接纳其它回传值。")
        if order.status != Remeasure.PENDING.value:
            raise HTTPException(409, "补测单已办结。")
        if body.field != order.next_field:
            raise HTTPException(409, f"当前待补测项为「{order.next_field}」。")
        measurements = dict(order.measurements)
        measurements[body.field] = value
        order.measurements = measurements
        order.remaining = [index for index in order.remaining
                           if order.candidates[index]["readings"][body.field] == value]
        stay = [order.candidates[index] for index in order.remaining]
        if not stay:
            order.status = Remeasure.ESCALATED.value
            order.next_field = None
            order.outcome = dict(COACH_OUTCOME)
            record(db, actor, "remeasure_escalated", order.id)
        elif agree(stay):
            order.status = Remeasure.RESOLVED.value
            order.next_field = None
            order.outcome = dict(sailing=stay[0]["sailing"], decision=stay[0]["decision"],
                                 confidence=min(item["confidence"] for item in stay))
            record(db, actor, "remeasure_resolved", order.id)
        else:
            following = next_measurement(stay, frozenset(measurements))
            if following is None:
                order.status = Remeasure.ESCALATED.value
                order.next_field = None
                order.outcome = dict(COACH_OUTCOME)
                record(db, actor, "remeasure_escalated", order.id)
            else:
                order.next_field = following
                record(db, actor, "remeasure_accepted", order.id)
        return order_view(order)
