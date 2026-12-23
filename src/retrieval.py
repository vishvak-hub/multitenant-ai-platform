from functools import lru_cache

from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

from src import config


@lru_cache
def services():
    client = QdrantClient(url=config.QDRANT_URL)
    if not client.collection_exists("chunks"):
        client.create_collection(
            "chunks", vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE)
        )
    return (
        client,
        TextEmbedding("BAAI/bge-small-en-v1.5"),
        TextCrossEncoder("Xenova/ms-marco-MiniLM-L-6-v2"),
    )


def rank(question, tenant_id, rows, variant, top_k=4):
    """rows are the chunks this user is allowed to see."""
    client, embedder, reranker = services()
    by_id = {r["id"]: r for r in rows}
    found = {p.id for p in client.retrieve("chunks", ids=list(by_id))}
    missing = [r for r in rows if r["id"] not in found]
    if missing:
        vectors = embedder.passage_embed([r["content"] for r in missing])
        client.upsert(
            "chunks",
            points=[
                models.PointStruct(id=r["id"], vector=v.tolist(), payload={"tenant_id": tenant_id})
                for r, v in zip(missing, vectors)
            ],
        )

    query = next(iter(embedder.query_embed(question))).tolist()
    allowed = models.Filter(
        must=[
            models.FieldCondition(key="tenant_id", match=models.MatchValue(value=tenant_id)),
            models.HasIdCondition(has_id=list(by_id)),
        ]
    )
    hits = client.query_points("chunks", query=query, query_filter=allowed, limit=10).points
    ids = [h.id for h in hits]

    if variant != "vector":
        bm25 = BM25Okapi([r["content"].lower().split() for r in rows])
        scores = bm25.get_scores(question.lower().split())
        keyword = [
            r["id"] for r, _ in sorted(zip(rows, scores), key=lambda x: x[1], reverse=True)[:10]
        ]
        fused = {}
        for ranking in (ids, keyword):
            for position, chunk_id in enumerate(ranking, 1):
                fused[chunk_id] = fused.get(chunk_id, 0) + 1 / (60 + position)
        ids = sorted(fused, key=fused.get, reverse=True)[:10]

    if variant == "hybrid_rerank":
        scores = reranker.rerank(question, [by_id[i]["content"] for i in ids])
        ids = [i for _, i in sorted(zip(scores, ids), reverse=True)]

    return [by_id[i] for i in ids[:top_k]]
