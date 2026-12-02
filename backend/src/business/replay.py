from collections import defaultdict

from src.constants.workflow import Remeasure

BUCKETS = {"教练回看": "coach", Remeasure.PENDING.value: "remeasure"}


def replay_sessions(rows, approved):
    sessions = defaultdict(lambda: dict(coach=[], lessons=[], remeasure=[], signed=[]))
    for row in sorted(rows, key=lambda row: (row["session"], row["start"], row["sample_id"])):
        group = sessions[row["session"]]
        target = BUCKETS.get(row["decision"], "lessons")
        identifier = row["sample_id"]
        item = dict(sample_id=identifier, start=row["start"], sailing=row["sailing"])
        group[target].append(item)
        if identifier in approved:
            group["signed"].append(identifier)
    return dict(sessions)
