"""
Benchmark: Priority Definition Agent vs Default Claude (no system prompt)
=========================================================================
Runs both on identical goals and compares structured output quality.
"""

import os, json, time, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.priority_agent import run_agent, client
from benchmarks.metrics import compute_score, print_report
from anthropic import Anthropic

# ─── Baseline: what default Cursor/Claude returns ───────────────────────────

BASELINE_SYSTEM = "You are a helpful assistant."

def run_baseline(goal: str) -> dict:
    start = time.time()
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=BASELINE_SYSTEM,
        messages=[{"role": "user", "content": f"Break this goal into tasks: {goal}"}],
    )
    elapsed = time.time() - start
    raw = response.content[0].text
    # Baseline rarely returns valid JSON → score it as-is
    try:
        import re
        clean = re.sub(r"```(?:json)?|```", "", raw).strip()
        result = json.loads(clean)
    except Exception:
        result = {"error": "non-JSON response", "raw": raw[:300]}
    return {
        "result": result,
        "meta": {
            "elapsed_seconds": round(elapsed, 3),
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
    }


# ─── Benchmark Suite ─────────────────────────────────────────────────────────

BENCHMARK_GOALS = [
    "Integrate Binance futures API into a trading dashboard",
    "Launch a B2B SaaS MVP for AI-powered invoice processing in 2 weeks",
    "Migrate a monolith Node.js app to microservices",
    "Build an internal knowledge base with RAG for a 50-person startup",
    "Reduce mobile app load time from 6s to under 2s",
]

def run_benchmark():
    print("\n" + "█"*70)
    print("  BENCHMARK: Priority Definition Agent vs Default Claude")
    print("█"*70)

    pda_scores = []
    baseline_scores = []

    for i, goal in enumerate(BENCHMARK_GOALS, 1):
        print(f"\n[{i}/{len(BENCHMARK_GOALS)}] Goal: {goal[:60]}...")

        pda_out      = run_agent(goal, verbose=False)
        baseline_out = run_baseline(goal)

        pda_report  = compute_score(pda_out)
        base_report = compute_score(baseline_out)

        pda_scores.append(pda_report["final_score"])
        baseline_scores.append(base_report["final_score"])

        print(f"  PDA score:      {pda_report['final_score']:>6} / 10,000")
        print(f"  Baseline score: {base_report['final_score']:>6} / 10,000")
        print(f"  Delta:          +{pda_report['final_score'] - base_report['final_score']}")

    avg_pda      = round(sum(pda_scores) / len(pda_scores))
    avg_baseline = round(sum(baseline_scores) / len(baseline_scores))

    print("\n" + "="*70)
    print(f"  AVERAGE PDA SCORE:      {avg_pda:>6} / 10,000")
    print(f"  AVERAGE BASELINE SCORE: {avg_baseline:>6} / 10,000")
    print(f"  OVERALL DELTA:          +{avg_pda - avg_baseline} ({round((avg_pda/max(avg_baseline,1)-1)*100)}% improvement)")
    print("="*70)

    return {
        "pda_avg": avg_pda,
        "baseline_avg": avg_baseline,
        "pda_scores": pda_scores,
        "baseline_scores": baseline_scores,
    }


if __name__ == "__main__":
    run_benchmark()
