import csv
import json
import time
from pathlib import Path

import httpx

rows = list(csv.DictReader(open("eval/golden.csv"), delimiter="|"))
out = Path("eval/answers.jsonl")
done = set()
if out.exists():
    done = {(r["variant"], r["id"]) for r in map(json.loads, out.read_text().splitlines())}

http = httpx.Client(base_url="http://localhost:8000", timeout=300)
login = http.post("/auth/token", data={"username": "eval@evalco.com", "password": "DemoPass123!"})
http.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

names = []
for i, row in enumerate(rows):
    names.append(f"fact_{i:02}.html")
    path = Path("eval/docs") / names[-1]
    path.write_text(f"<p>{row['fact']}</p>")
    http.post(
        "/documents/ingest", files={"file": (names[-1], path.read_bytes())}
    ).raise_for_status()

for _ in range(60):
    ready = {d["filename"] for d in http.get("/documents").json() if d["status"] == "done"}
    if set(names) <= ready:
        break
    time.sleep(2)
else:
    raise SystemExit("Documents not ready. Is the Celery worker running?")

for variant in ["vector", "hybrid", "hybrid_rerank"]:
    for i, row in enumerate(rows):
        if (variant, i) in done:
            continue
        for _ in range(5):
            reply = http.post("/rag/query", json={"question": row["question"], "variant": variant})
            if reply.status_code == 200:
                break
            time.sleep(30)
        else:
            raise SystemExit(f"Stopped: {reply.text}. Run again later to resume.")
        record = {
            "variant": variant,
            "id": i,
            "question": row["question"],
            "reference": row["reference"],
            **reply.json(),
        }
        with out.open("a") as f:
            f.write(json.dumps(record) + "\n")
        print(variant, i)
