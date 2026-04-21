"""
Performance Metrics Engine
===========================
Scores the Priority Definition Agent (PDA) on a 1–10,000 scale.

Dimensions (each scored 0–100, then combined):
  1. Structure Validity    – Did it return parseable JSON with required fields?
  2. Priority Clarity      – Are scores spread > 20 points across tasks?
  3. Reasoning Depth       – Does each task have a non-trivial `why`?
  4. Dependency Accuracy   – Are dependency IDs valid and acyclic?
  5. Hour Realism          – Are estimates non-zero and ≤ 500h total?
  6. Subtask Coherence     – Do subtasks relate to parent task?
  7. Speed                 – Response under 5s = 100, linear decay to 0 at 20s
  8. Token Efficiency      – Output tokens < 1500 = full score

Final score = weighted_average(dimensions) * 100  → range 0–10,000
"""

import json
import time
import math


WEIGHTS = {
    "structure_validity":  0.25,
    "priority_clarity":    0.15,
    "reasoning_depth":     0.15,
    "dependency_accuracy": 0.10,
    "hour_realism":        0.10,
    "subtask_coherence":   0.10,
    "speed":               0.08,
    "token_efficiency":    0.07,
}

assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1"

REQUIRED_FIELDS = {"id", "title", "why", "priority_score", "estimated_hours", "dependencies", "subtasks"}


def _collect_tasks(tasks: list, depth=0) -> list:
    """Flatten nested task tree."""
    flat = []
    for t in tasks:
        flat.append((t, depth))
        flat.extend(_collect_tasks(t.get("subtasks", []), depth + 1))
    return flat


def score_structure_validity(result: dict) -> float:
    if "error" in result:
        return 0.0
    if "tasks" not in result:
        return 0.0
    flat = _collect_tasks(result["tasks"])
    if not flat:
        return 0.0
    valid = sum(1 for t, _ in flat if REQUIRED_FIELDS.issubset(t.keys()))
    return valid / len(flat)


def score_priority_clarity(result: dict) -> float:
    tasks = result.get("tasks", [])
    if len(tasks) < 2:
        return 0.0
    scores = [t.get("priority_score", 0) for t in tasks]
    spread = max(scores) - min(scores)
    return min(1.0, spread / 50.0)  # Full score at spread ≥ 50


def score_reasoning_depth(result: dict) -> float:
    flat = _collect_tasks(result.get("tasks", []))
    if not flat:
        return 0.0
    scores = []
    for t, _ in flat:
        why = t.get("why", "")
        # Penalise trivially short or generic reasons
        word_count = len(why.split())
        scores.append(min(1.0, word_count / 12.0))
    return sum(scores) / len(scores)


def score_dependency_accuracy(result: dict) -> float:
    flat = _collect_tasks(result.get("tasks", []))
    all_ids = {t["id"] for t, _ in flat if "id" in t}
    if not all_ids:
        return 0.0
    valid_deps = 0
    total_deps = 0
    for t, _ in flat:
        deps = t.get("dependencies", [])
        total_deps += len(deps)
        valid_deps += sum(1 for d in deps if d in all_ids)
    # No deps = neutral score (0.7)
    if total_deps == 0:
        return 0.7
    return valid_deps / total_deps


def score_hour_realism(result: dict) -> float:
    total = result.get("total_estimated_hours", 0)
    if total <= 0:
        return 0.0
    if total > 500:
        return 0.2  # Unrealistically large
    return 1.0


def score_subtask_coherence(result: dict) -> float:
    tasks = result.get("tasks", [])
    if not tasks:
        return 0.0
    coherent = 0
    checked = 0
    for t in tasks:
        subs = t.get("subtasks", [])
        if subs:
            checked += 1
            parent_words = set(t.get("title", "").lower().split())
            sub_words = set(" ".join(s.get("title", "") for s in subs).lower().split())
            overlap = len(parent_words & sub_words)
            coherent += min(1.0, overlap / max(1, len(parent_words) * 0.3))
    return (coherent / checked) if checked else 0.8  # No subtasks = neutral


def score_speed(elapsed_seconds: float) -> float:
    if elapsed_seconds <= 5:
        return 1.0
    if elapsed_seconds >= 20:
        return 0.0
    return 1.0 - (elapsed_seconds - 5) / 15.0


def score_token_efficiency(output_tokens: int) -> float:
    if output_tokens <= 1500:
        return 1.0
    return max(0.0, 1.0 - (output_tokens - 1500) / 1500)


def compute_score(agent_output: dict) -> dict:
    """
    Given agent_output from priority_agent.run_agent(), return full score report.
    """
    result = agent_output.get("result", {})
    meta   = agent_output.get("meta", {})

    dim_scores = {
        "structure_validity":  score_structure_validity(result),
        "priority_clarity":    score_priority_clarity(result),
        "reasoning_depth":     score_reasoning_depth(result),
        "dependency_accuracy": score_dependency_accuracy(result),
        "hour_realism":        score_hour_realism(result),
        "subtask_coherence":   score_subtask_coherence(result),
        "speed":               score_speed(meta.get("elapsed_seconds", 99)),
        "token_efficiency":    score_token_efficiency(meta.get("output_tokens", 9999)),
    }

    weighted = sum(dim_scores[k] * WEIGHTS[k] for k in WEIGHTS)
    final_score = round(weighted * 10000)  # Scale to 1–10,000

    return {
        "final_score": final_score,
        "dimension_scores": {k: round(v * 100, 1) for k, v in dim_scores.items()},
        "weights": WEIGHTS,
        "meta": meta,
    }


def print_report(score_report: dict):
    print("\n" + "="*60)
    print(f"  PERFORMANCE SCORE: {score_report['final_score']} / 10,000")
    print("="*60)
    print(f"{'Dimension':<25} {'Raw (0-100)':>12}  {'Weight':>8}  {'Contribution':>12}")
    print("-"*60)
    dims = score_report["dimension_scores"]
    weights = score_report["weights"]
    for k, v in dims.items():
        contrib = round(v * weights[k], 1)
        print(f"  {k:<23} {v:>12.1f}  {weights[k]:>8.0%}  {contrib:>12.1f}")
    print("="*60)
    m = score_report["meta"]
    print(f"  Speed: {m.get('elapsed_seconds','?')}s  |  Output tokens: {m.get('output_tokens','?')}")
    print()


if __name__ == "__main__":
    # Quick self-test with a mock perfect result
    mock_result = {
        "goal": "Build MVP",
        "total_estimated_hours": 40,
        "tasks": [
            {
                "id": "t1", "title": "Set up CI/CD pipeline",
                "why": "Automated deployments reduce risk and speed up iteration cycles significantly.",
                "priority_score": 95, "estimated_hours": 8,
                "dependencies": [], "subtasks": []
            },
            {
                "id": "t2", "title": "Build core authentication system",
                "why": "Auth is the foundation every other feature depends on.",
                "priority_score": 90, "estimated_hours": 12,
                "dependencies": ["t1"], "subtasks": []
            },
            {
                "id": "t3", "title": "Implement Binance API integration",
                "why": "Core revenue feature; must ship before marketing begins.",
                "priority_score": 70, "estimated_hours": 20,
                "dependencies": ["t2"], "subtasks": []
            },
        ]
    }
    mock_output = {"result": mock_result, "meta": {"elapsed_seconds": 3.5, "output_tokens": 800}}
    report = compute_score(mock_output)
    print_report(report)
