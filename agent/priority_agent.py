"""
Priority Definition Agent (PDA)
================================
An AI-native agent specialized in breaking down vague goals into
ranked, actionable task trees — with reasoning scores.

Built for: Quest submission (FDE/APO role)
Author: Quest Applicant
"""

import os
import json
import time
import re
from anthropic import Anthropic

client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """
You are the Priority Definition Agent (PDA).

Your ONLY job is to take a vague goal or problem statement and output a
structured, ranked JSON task tree.

Rules:
1. Always return valid JSON — no markdown fences, no prose outside JSON.
2. Each task must have:
   - id (string)
   - title (string, max 10 words)
   - why (string — 1 sentence justifying priority)
   - priority_score (integer 1–100, higher = more urgent/impactful)
   - estimated_hours (float)
   - dependencies (list of task ids this depends on)
   - subtasks (list, same schema, may be empty)
3. Sort top-level tasks by priority_score descending.
4. Maximum depth: 3 levels of subtasks.
5. Think like a Forward Deployed Engineer: real impact, no bureaucracy.

Output format:
{
  "goal": "<original goal>",
  "total_estimated_hours": <float>,
  "tasks": [ ... ]
}
"""

def run_agent(goal: str, verbose: bool = True) -> dict:
    """Run the Priority Definition Agent on a goal string."""
    start = time.time()

    messages = [{"role": "user", "content": f"Goal: {goal}"}]

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=messages,
    )

    raw = response.content[0].text
    elapsed = time.time() - start

    # Strip any accidental markdown fences
    clean = re.sub(r"```(?:json)?|```", "", raw).strip()

    try:
        result = json.loads(clean)
    except json.JSONDecodeError:
        result = {"error": "JSON parse failed", "raw": raw}

    if verbose:
        print(f"\n{'='*60}")
        print(f"Goal: {goal}")
        print(f"Time: {elapsed:.2f}s | Tokens: {response.usage.input_tokens}in / {response.usage.output_tokens}out")
        print(json.dumps(result, indent=2))

    return {
        "result": result,
        "meta": {
            "elapsed_seconds": round(elapsed, 3),
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
    }


def batch_run(goals: list[str]) -> list[dict]:
    """Run the agent on multiple goals and collect results."""
    return [run_agent(g, verbose=False) for g in goals]


if __name__ == "__main__":
    import sys
    goal = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Launch an MVP fintech app in 2 weeks"
    run_agent(goal)
