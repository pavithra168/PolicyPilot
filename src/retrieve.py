import json
from pathlib import Path
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer, CrossEncoder

CHUNKS_FILE = Path("data/chunks.json")

# Load lightweight, free local models (downloaded once on first run)
embed_model = SentenceTransformer("all-MiniLM-L6-v2")
rerank_model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


def load_chunks(user_role: str) -> list[dict]:
    """Load chunks and filter by RBAC role BEFORE searching."""
    with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
        all_chunks = json.load(f)

    # Security sticker check: only keep paragraphs this role is allowed to see
    return [c for c in all_chunks if user_role in c["allowed_roles"]]


def reciprocal_rank_fusion(
    bm25_indices: list[int],
    vector_indices: list[int],
    k: int = 60,
) -> list[int]:
    """Combine two ranked lists (BM25 + Vector) into one master ranking."""
    scores: dict[int, float] = {}

    for rank, idx in enumerate(bm25_indices):
        scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + rank + 1)

    for rank, idx in enumerate(vector_indices):
        scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + rank + 1)

    return sorted(scores.keys(), key=lambda i: scores[i], reverse=True)


def hybrid_search_and_rerank(
    query: str,
    user_role: str = "hr_admin",
    top_k_candidates: int = 20,
    top_k_final: int = 5,
) -> list[dict]:
    """Run RBAC filter -> Hybrid Search (BM25 + Vector) -> Reranker -> Top 5."""
    chunks = load_chunks(user_role)
    if not chunks:
        return []

    texts = [c["text"] for c in chunks]

    # 1. Exact Word Search (BM25)
    tokenized_corpus = [t.lower().split() for t in texts]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = bm25.get_scores(query.lower().split())
    bm25_top = np.argsort(bm25_scores)[::-1][:top_k_candidates].tolist()

    # 2. Meaning Search (Vectors)
    doc_embeddings = embed_model.encode(texts, normalize_embeddings=True)
    query_embedding = embed_model.encode([query], normalize_embeddings=True)[0]
    vector_scores = np.dot(doc_embeddings, query_embedding)
    vector_top = np.argsort(vector_scores)[::-1][:top_k_candidates].tolist()

    # 3. Hybrid Merge (RRF)
    fused_indices = reciprocal_rank_fusion(bm25_top, vector_top)[:top_k_candidates]
    candidates = [chunks[i] for i in fused_indices]

    # 4. Reranking (pick the absolute best top 5)
    pairs = [[query, c["text"]] for c in candidates]
    rerank_scores = rerank_model.predict(pairs)
    best_order = np.argsort(rerank_scores)[::-1][:top_k_final]

    results = []
    for idx in best_order:
        chunk = candidates[idx].copy()
        chunk["rerank_score"] = float(rerank_scores[idx])
        results.append(chunk)

    return results


if __name__ == "__main__":
    test_query = "What is the leave or sick day policy?"
    print(f"\nTesting query: '{test_query}' as role='hr_admin'...\n")

    top_5 = hybrid_search_and_rerank(test_query, user_role="hr_admin")
    for rank, item in enumerate(top_5, start=1):
        print(f"--- Rank {rank} | {item['doc_id']} (Page {item['page']}) | Score: {item['rerank_score']:.2f} ---")
        print(item["text"][:250] + "...\n")