import json
from pathlib import Path

scores = {}
for line in Path("eval/scores.jsonl").read_text().splitlines():
    s = json.loads(line)
    scores.setdefault((s["metric"], s["id"]), {})[s["variant"]] = s["score"]

names = ["vector", "hybrid", "hybrid_rerank"]
out = ["| metric | questions | " + " | ".join(names) + " |", "|---|---|---|---|---|"]
for metric in sorted({m for m, _ in scores}):
    rows = [v for (m, _), v in scores.items() if m == metric and set(names) <= set(v)]
    if rows:
        means = [f"{sum(r[n] for r in rows) / len(rows):.3f}" for n in names]
        out.append(f"| {metric} | {len(rows)} | " + " | ".join(means) + " |")
Path("eval/comparison.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
