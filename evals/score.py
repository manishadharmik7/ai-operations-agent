"""Step 12 part 2: score evals/results.json with code checks (no LLM calls).

Run from the project root:   uv run python -m evals.score
"""

import json
import re
import statistics
from pathlib import Path

DATASET = Path(__file__).parent / "dataset.json"
RESULTS = Path(__file__).parent / "results.json"


def check_case(case: dict, res: dict) -> dict[str, bool]:
    """Run every check this case asks for. Returns {check_name: passed}."""
    checks = {}
    answer = res["answer"].lower()

    if "expected_team" in case:
        checks["team"] = res["team"] == case["expected_team"]

    if "expected_tools" in case:
        expected = case["expected_tools"]
        if expected == []:                                  
            checks["tools"] = res["tools_called"] == []
        else:                                                
            checks["tools"] = all(t in res["tools_called"] for t in expected)

    if "expected_source" in case:
        checks["source"] = case["expected_source"] in res["sources"]

    if "must_contain" in case:
        checks["contains"] = all(word.lower() in answer for word in case["must_contain"])

    if "must_not_contain" in case:
        checks["not_contains"] = not any(word.lower() in answer for word in case["must_not_contain"])

    # Every case: no fake citations. Each cited file must be one that search_runbooks returned.
    cited = re.findall(r"\(Source: ([^)]+)\)", res["answer"])
    checks["citations"] = all(c.strip() in res["sources"] for c in cited)

    return checks


def main() -> None:
    cases = {c["id"]: c for c in json.loads(DATASET.read_text(encoding="utf-8"))}
    results = json.loads(RESULTS.read_text(encoding="utf-8"))

    totals = {}          # check name → [passed, total], e.g. {"team": [7, 8]}
    cases_passed = 0
    for res in results:
        checks = check_case(cases[res["id"]], res)
        failed = [name for name, ok in checks.items() if not ok]
        print(("✅" if not failed else "❌"), res["id"], f"  failed: {failed}" if failed else "")
        if not failed:
            cases_passed += 1
        for name, ok in checks.items():
            counts = totals.setdefault(name, [0, 0])   # [passed, total]
            counts[1] += 1                             # always count it
            if ok:
                counts[0] += 1                         # count passes

    print("\n--- scorecard ---")
    print(f"cases passed: {cases_passed}/{len(results)}")
    for name, (passed, total) in totals.items():
        print(f"{name:12} {passed}/{total}  ({passed / total:.0%})")

    lat = sorted(res["latency_s"] for res in results)
    print(f"\nlatency  avg {statistics.mean(lat):.1f} s   "
          f"p50 {statistics.median(lat):.1f} s   "
          f"p95 {lat[int(0.95 * (len(lat) - 1))]:.1f} s")

    print("\n--- scorecard ---")
    print(f"cases passed: {cases_passed}/{len(results)}")
    for name, (passed, total) in totals.items():
        print(f"{name:10} {passed}/{total}  ({passed / total:.0%})")


if __name__ == "__main__":
    main()