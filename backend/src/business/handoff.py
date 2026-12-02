from .remeasure import apply_orders
from .replay import replay_sessions


def project_handoff(result, approved, orders=()):
    rows = apply_orders(result["rows"], orders)
    return dict(rows=rows, sessions=replay_sessions(rows, approved), remeasure=list(orders))
