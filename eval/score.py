import json
import math
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_openai import ChatOpenAI
from ragas.dataset_schema import SingleTurnSample
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)

load_dotenv()
llm = LangchainLLMWrapper(
    ChatOpenAI(
        model=os.getenv("JUDGE_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
        max_retries=6,
        api_key=os.environ["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1",
    )
)
emb = LangchainEmbeddingsWrapper(FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5"))
metrics = [
    Faithfulness(llm=llm),
    ResponseRelevancy(llm=llm, embeddings=emb, strictness=1),
    LLMContextPrecisionWithReference(llm=llm),
    LLMContextRecall(llm=llm),
]


def read(path):
    p = Path(path)
    return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


def run():
    done = {(s["variant"], s["id"], s["metric"]) for s in read("eval/scores.jsonl")}
    for a in read("eval/answers.jsonl"):
        sample = SingleTurnSample(
            user_input=a["question"],
            response=a["answer"],
            retrieved_contexts=a["contexts"],
            reference=a["reference"],
        )
        for m in metrics:
            key = (a["variant"], a["id"], m.name)
            if key in done:
                continue
            try:
                score = float(m.single_turn_score(sample))
            except Exception as exc:
                print("Error:", key, str(exc)[:200])
                if "429" in str(exc) or "rate_limit" in str(exc):
                    return
                continue
            if not math.isnan(score):
                with open("eval/scores.jsonl", "a") as f:
                    f.write(
                        json.dumps(dict(zip(["variant", "id", "metric"], key), score=score)) + "\n"
                    )
                print(key, round(score, 2))


def report():
    scores = read("eval/scores.jsonl")
    lines = ["| variant | metric | mean | scored |", "|---|---|---|---|"]
    for v, m in sorted({(s["variant"], s["metric"]) for s in scores}):
        vals = [s["score"] for s in scores if (s["variant"], s["metric"]) == (v, m)]
        lines.append(f"| {v} | {m} | {sum(vals) / len(vals):.3f} | {len(vals)}/20 |")
    Path("eval/report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


run()
report()
