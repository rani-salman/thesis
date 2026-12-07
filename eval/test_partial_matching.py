"""Test script for partial matching (ranked retrieval) in ProductDataManager.

Steps:
1. Load full product dataset.
2. Randomly sample 30 items -> data/test_sample_products.json
3. Instantiate a new ProductDataManager on the sample file.
4. Run a suite of test filter scenarios using get_ranked_matches().
5. Print ranked results (top 5) with match scores & matched fields.
6. Provide a simple evaluation summary.

Run: python test_partial_matching.py
"""
from __future__ import annotations
import json
import random
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from src.data_manager import ProductDataManager

SAMPLE_PATH = Path("data/test_sample_products.json")
RANDOM_SEED = 42
TOP_N = 5
MIN_MATCH_RATIO = 0.5

# Test scenarios (diverse coverage: strong matches, partial matches, sparse matches)
TEST_SCENARIOS: List[Dict[str, Any]] = [
    {"name": "High spec Samsung mid-price", "filters": {"Brand": "samsung", "Price": 600, "RAM": 2, "Camera": "ممتازة"}},
    {"name": "Apple premium device", "filters": {"Brand": "apple", "Price": 1300, "RAM": 4, "Colour": "black"}},
    {"name": "Blue device good camera", "filters": {"Colour": "blue", "Camera": "عالية الجودة", "RAM": 4}},
    {"name": "Huawei performance", "filters": {"Brand": "huawei", "RAM": 6, "Price": 700}},
    {"name": "Nokia budget", "filters": {"Brand": "nokia", "Price": 350, "Camera": "جيدة"}},
    {"name": "Samsung non-existent colour -> partial", "filters": {"Brand": "samsung", "Colour": "red", "Price": 800, "RAM": 2}},
    {"name": "Large battery not specified (no direct field) partial brand/RAM", "filters": {"Brand": "samsung", "RAM": 3}},
    {"name": "Any device high RAM", "filters": {"RAM": 8, "Price": 900}},
    {"name": "Loose camera requirement", "filters": {"Camera": "جيدة", "Price": 500}},
    {"name": "OS android mid-price", "filters": {"OS": "and", "Price": 400, "RAM": 2}},
]

def build_sample_full_dataset() -> List[Dict[str, Any]]:
    dm = ProductDataManager()
    full = dm.products_list or []
    if not full:
        raise RuntimeError("No products loaded from main dataset.")
    random.seed(RANDOM_SEED)
    sample = random.sample(full, k=min(30, len(full)))
    return sample

def write_sample(sample: List[Dict[str, Any]]):
    SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLE_PATH.open("w", encoding="utf-8") as f:
        json.dump(sample, f, ensure_ascii=False, indent=2)


def run_scenarios(dm: ProductDataManager):
    results_summary = []
    for scenario in TEST_SCENARIOS:
        name = scenario["name"]
        filters = scenario["filters"]
        ranked = dm.get_ranked_matches(filters, top_n=TOP_N, min_match_ratio=MIN_MATCH_RATIO)
        print("\n" + "="*80)
        print(f"Scenario: {name}")
        print(f"Filters: {filters}")
        if not ranked:
            print("-> No matches above threshold")
            results_summary.append({"name": name, "filters": filters, "returned": 0, "best_score": 0})
            continue
        print(f"Returned {len(ranked)} products (top {TOP_N})")
        for i, prod in enumerate(ranked, start=1):
            brand = prod.get('brand', '')
            model = prod.get('model', '')
            price = prod.get('price', '')
            ram = prod.get('ram', '')
            colour = prod.get('colour', '')
            score = prod.get('_match_score')
            matched_fields = prod.get('_matched_fields')
            print(f" {i}. {brand} | {model} | price={price} | ram={ram} | colour={colour} | score={score} | matched={matched_fields}")
        best_score = ranked[0].get('_match_score', 0)
        results_summary.append({"name": name, "filters": filters, "returned": len(ranked), "best_score": best_score})
    return results_summary


def print_summary(results_summary: List[Dict[str, Any]]):
    print("\n" + "#"*80)
    print("PARTIAL MATCH EVALUATION SUMMARY")
    total = len(results_summary)
    with_hits = sum(1 for r in results_summary if r['returned'] > 0)
    print(f"Scenarios: {total} | With Matches: {with_hits} | Success Rate: {with_hits/total*100:.1f}%")
    avg_best = sum(r['best_score'] for r in results_summary) / total if total else 0
    print(f"Average Best Match Score: {avg_best:.2f}")
    print("Detailed:")
    for r in results_summary:
        print(f" - {r['name']}: returned={r['returned']}, best_score={r['best_score']}")


def main():
    print("🧪 Partial Match Module Test")
    print("Timestamp:", datetime.now().isoformat())

    if not SAMPLE_PATH.exists():
        print("Creating sample test dataset (30 items)...")
        sample = build_sample_full_dataset()
        write_sample(sample)
        print(f"Sample written to {SAMPLE_PATH} (size={len(sample)})")
    else:
        print(f"Using existing sample dataset: {SAMPLE_PATH}")

    # Load sample dataset manager
    dm_sample = ProductDataManager(json_path=SAMPLE_PATH)
    print(f"Loaded sample dataset with {len(dm_sample.products_list)} products.")

    results = run_scenarios(dm_sample)
    print_summary(results)

if __name__ == "__main__":
    main()
