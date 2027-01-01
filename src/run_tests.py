"""Run from the project root (Ollama must be running):  python -m eval.run_tests"""
import json
import re

from src.llm import NOT_FOUND, generate_answer
from src.retrieve import hybrid_search_and_rerank, load_chunks

with open("eval/test_questions.json", encoding="utf-8") as f:
    tests = json.load(f)

results = {}
for n, t in enumerate(tests, 1):
    kind, role, question = t["type"], t["role"], t["question"]
    if kind == "blocked" and load_chunks(role):
        print(f"{n:2} SKIP  {role} can read documents under your current rules: {question}")
        continue

    chunks = hybrid_search_and_rerank(question, user_role=role, top_k_final=5)
    answer = generate_answer(question, chunks)
    leaked = any(role not in c["allowed_roles"] for c in chunks)
    found = True

    if kind == "answer":
        keyword = t["keyword"]
        clean = lambda c: " ".join(c["text"].split()).lower()
        found = any(keyword in clean(c) for c in chunks)
        cited = [chunks[int(i) - 1] for i in re.findall(r"\[(\d+)\]", answer)] if answer != NOT_FOUND else []
        passed = not leaked and any(keyword in clean(c) for c in cited)
    else:
        passed = not leaked and answer == NOT_FOUND

    results.setdefault(kind, []).append(passed)
    why = "" if passed else " (search missed it)" if not found else " (check the model's answer)"
    print(f"{n:2} {'PASS' if passed else 'FAIL'}  {question}{why}")
    if not passed:
        print("     Answer:", answer[:200])

print()
for kind, r in results.items():
    print(f"{kind}: {sum(r)}/{len(r)} passed")