import json
from pathlib import Path
from src.retrieve import hybrid_search_and_rerank

DATASET_PATH = Path("eval/golden_dataset.json")


def evaluate_retrieval() -> None:
    """Quick local evaluation of Hit Rate@5 and MRR (zero API keys needed)."""
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    hits = 0
    mrr_total = 0.0

    print(f"Running evaluation on {len(dataset)} test questions...\n")

    for i, item in enumerate(dataset, start=1):
        query = item["question"]
        role = item.get("user_role", "hr_admin")
        expected_doc = item["expected_doc"]

        results = hybrid_search_and_rerank(query=query, user_role=role, top_k_final=5)
        retrieved_docs = [r["doc_id"] for r in results]

        if expected_doc in retrieved_docs:
            rank = retrieved_docs.index(expected_doc) + 1
            hits += 1
            mrr_total += 1.0 / rank
            print(f"[{i}] PASS | Found '{expected_doc}' at Rank #{rank}")
        else:
            print(f"[{i}] MISS | Expected '{expected_doc}', got {retrieved_docs}")

    hit_rate = hits / len(dataset) if dataset else 0.0
    mrr = mrr_total / len(dataset) if dataset else 0.0

    print("\n--- Evaluation Summary ---")
    print(f"Hit Rate @ 5 : {hit_rate:.2%} ({hits}/{len(dataset)})")
    print(f"MRR          : {mrr:.3f}")


if __name__ == "__main__":
    evaluate_retrieval()