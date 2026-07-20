import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from app.ai.workflow import classify_intent


def load_dataset(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _retrieval_score(service, items: list[dict], strategy: str, rerank: bool) -> float | None:
    if not items:
        return None
    hits = 0
    for item in items:
        results = service.search(
            item["query"],
            limit=5,
            strategy=strategy,
            rerank=rerank,
        )
        expected = set(item.get("expected_documents", [item["expected_document"]]))
        if any(result.filename in expected for result in results):
            hits += 1
    return round(hits / len(items), 4)


def main() -> None:
    parser = argparse.ArgumentParser(description="RoboCare routing and retrieval evaluation")
    parser.add_argument("--dataset", type=Path, default=Path(__file__).with_name("dataset.jsonl"))
    parser.add_argument("--retrieval", action="store_true", help="compare three Recall@5 modes")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("latest.json"))
    args = parser.parse_args()
    examples = load_dataset(args.dataset)
    routed = sum(classify_intent(item["query"]) == item["intent"] for item in examples)
    report: dict = {
        "dataset_size": len(examples),
        "routing_accuracy": round(routed / len(examples), 4),
        "tool_routing_accuracy": round(routed / len(examples), 4),
        "categories": sorted({item.get("category", item["intent"]) for item in examples}),
        "mode": "offline-routing",
        "generated_at": datetime.now(UTC).isoformat(),
    }
    if args.retrieval:
        from app.ai.retrieval import get_retrieval_service

        service = get_retrieval_service()
        retrieval_items = [item for item in examples if item.get("expected_document")]
        citation_hits = sum(
            bool(service.search(item["query"], limit=5)) for item in retrieval_items
        )
        report.update(
            {
                "mode": "live-retrieval-comparison",
                "retrieval_examples": len(retrieval_items),
                "citation_coverage": round(citation_hits / len(retrieval_items), 4),
                "recall_at_5": {
                    "dense": _retrieval_score(service, retrieval_items, "dense", False),
                    "hybrid_rrf": _retrieval_score(service, retrieval_items, "hybrid", False),
                    "hybrid_rrf_rerank": _retrieval_score(
                        service, retrieval_items, "hybrid", True
                    ),
                },
            }
        )
    else:
        report["recall_at_5"] = None
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
