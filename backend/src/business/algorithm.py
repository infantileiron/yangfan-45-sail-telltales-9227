import numpy as np

from src.constants.workflow import Remeasure
from .propagation import TelltaleGraph
from .remeasure import next_measurement
from .segments import SIGNALS, STATES, features, partition


def outcomes(graph, parameter, vectors):
    labels, confidence, supported = graph.infer(np.array(vectors, dtype=float))
    results = []
    for state, score, available in zip(labels, confidence, supported):
        results.append(dict(
            sailing=STATES[state] if available else "待判",
            confidence=round(float(score), 5) if available else 0.,
            decision="讲解片段" if available and score >= parameter else "教练回看"))
    return results


def analyze(rows, parameter):
    labeled, unlabeled, holdout, pending = partition(rows)
    seed_labels = [STATES.index(row["coach_label"]) for row in labeled]
    graph = TelltaleGraph(features(labeled + unlabeled), seed_labels, len(STATES))
    prediction, score, supported = graph.infer(features(holdout))
    accepted = (score >= parameter) & supported
    actual = np.array([STATES.index(row["coach_label"]) for row in holdout])
    coverage = float(accepted.mean())
    accuracy = float((prediction[accepted] == actual[accepted]).mean()) if accepted.any() else None
    output, remeasure = [], []
    for row in pending:
        base = dict(sample_id=row["sample_id"], session=row["session"], start=row["start"])
        candidates = row.get("candidates")
        if not candidates:
            output.append(dict(base, **outcomes(graph, parameter, [[row[key] for key in SIGNALS]])[0]))
            continue
        evaluated = [dict(readings=candidate, **result) for candidate, result in
                     zip(candidates, outcomes(graph, parameter, [[c[key] for key in SIGNALS] for c in candidates]))]
        if len({(item["sailing"], item["decision"]) for item in evaluated}) == 1:
            output.append(dict(base, sailing=evaluated[0]["sailing"], decision=evaluated[0]["decision"],
                               confidence=min(item["confidence"] for item in evaluated)))
            continue
        output.append(dict(base, sailing="待判", confidence=0., decision=Remeasure.PENDING.value))
        remeasure.append(dict(base, candidates=evaluated, next_field=next_measurement(evaluated)))
    notes = ["课节隔离后独立评估分派覆盖和准确率。", "传播范围或阈值之外的片段交给教练。"]
    if remeasure:
        notes.append(f"{len(remeasure)} 个片段候选读数不一致，已开立逐项补测单。")
    return dict(rows=output, remeasure=remeasure,
                summary=f"已整理 {len(output)} 个课节复盘片段。",
                metrics=[dict(label="留出片段覆盖率", value=round(coverage, 5)),
                         dict(label="留出已分派准确率", value=round(accuracy, 5) if accuracy is not None else None),
                         dict(label="传播迭代次数", value=graph.iterations)],
                notes=notes)
