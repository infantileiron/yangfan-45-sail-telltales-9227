from src.constants.workflow import Remeasure
from .segments import SIGNALS


def agree(candidates):
    return len({(item["sailing"], item["decision"]) for item in candidates}) == 1


def _worst_case(candidates, measured):
    """已测字段之外，区分剩余候选最坏情况下还需要的补测次数。"""
    if agree(candidates):
        return 0
    best = None
    for field in SIGNALS:
        if field in measured:
            continue
        groups = {}
        for candidate in candidates:
            groups.setdefault(candidate["readings"][field], []).append(candidate)
        if len(groups) == 1:
            continue
        total = 1 + max(_worst_case(group, measured | {field}) for group in groups.values())
        if best is None or total < best:
            best = total
    return best if best is not None else 0


def next_measurement(candidates, measured=frozenset()):
    """选出使最坏情况补测次数最少的下一项补测字段；候选已一致时返回 None。"""
    if agree(candidates):
        return None
    best_field, best_cost = None, None
    for field in SIGNALS:
        if field in measured:
            continue
        groups = {}
        for candidate in candidates:
            groups.setdefault(candidate["readings"][field], []).append(candidate)
        if len(groups) == 1:
            continue
        total = 1 + max(_worst_case(group, measured | {field}) for group in groups.values())
        if best_cost is None or total < best_cost:
            best_field, best_cost = field, total
    return best_field


def apply_orders(rows, orders):
    """把补测单的当前状态投影到交接行上：待补测保持原行，已办结行取最终去向。"""
    by_sample = {order["sample_id"]: order for order in orders}
    merged = []
    for row in rows:
        order = by_sample.get(row["sample_id"])
        if order is None or order["status"] == Remeasure.PENDING.value or order["outcome"] is None:
            merged.append(row)
        else:
            merged.append({**row, **{key: order["outcome"][key] for key in ("sailing", "confidence", "decision")}})
    return merged
