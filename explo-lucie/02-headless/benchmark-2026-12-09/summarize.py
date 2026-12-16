"""Summarize results_mcp/*/execution.json against the expected Text2Vis answers."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).parent
QUESTIONS = {q["ID"]: q for q in json.loads((ROOT.parent / "data" / "text2vis_test2_sample.json").read_text(encoding="utf-8"))}


def main() -> None:
    rows = []
    for d in sorted((ROOT / "results_mcp").iterdir(), key=lambda p: int(p.name)):
        f = d / "execution.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        q = QUESTIONS[r["question_id"]]
        ans = r.get("final_answer", "")
        viz_created = "VERIFICATION:" in ans and "no " not in ans.split("VERIFICATION:")[1][:120].lower()
        no_viz_tool = any(k in ans.lower() for k in ["no visualization tool", "none of", "cannot create", "couldn't create", "could not build", "can't create", "didn't create", "did not build", "didn't build", "couldn't draw"])
        rows.append({
            "id": r["question_id"],
            "complexity": q.get("complexity"),
            "domain": q.get("domain"),
            "chart": q.get("Chart Type"),
            "expected": str(q.get("Answer"))[:40],
            "tools": r.get("tool_calls"),
            "secs": r.get("duration_seconds"),
            "no_viz_tool": no_viz_tool,
            "answer": ans.replace("\n", " ")[:200],
        })
    for row in rows:
        print(f"{row['id']:>5} [{row['complexity']}/{row['domain']}] tools={row['tools']:>2} {row['secs']:>5}s viz_blocked={row['no_viz_tool']}")
        print(f"      expected: {row['expected']}")
        print(f"      agent   : {row['answer']}")
        print()


if __name__ == "__main__":
    main()
