#!/usr/bin/env python3
"""Ask Jev whether each pinned code-first oracle matches the PRD scenario it came from.

Run by /implement code-first at the end of Phase 1 (ORACLE), before the list goes to
the user. Claude writes a small JSON file of its pinned cases; the script reads the
scenario text from PRD.md itself, so Claude never re-types the Gherkin.

Cases file: [{"case": "C1", "scenario": "<scenario title exactly as in PRD.md>",
              "expected": "<pinned expected outcome>"}, ...]

Each case gets: ok (matches, confidence >= --accept-threshold), review (anything
else; Claude fixes the row or raises it with the user). Prints one compact JSON line
per case, then a summary line. Exit 2 for caller mistakes (bad file, unknown
scenario title); exit 0 with {"available":false,...} when Jev is unusable.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from jev_client import JevClient, JevUnavailable, print_compact, format_answer  # noqa: E402
import sdd_docs  # noqa: E402

ORACLE_CRITERIA = {
    "matches": "States the outcome the scenario's Then requires, possibly in more concrete or "
               "technical terms, with nothing lost and nothing invented.",
    "weaker": "Checks less than the Then requires, so a wrong outcome could still pass.",
    "different": "States a different outcome than the Then requires.",
    "invented": "Asserts a detail that the scenario does not determine.",
}


def load_cases(path, scenarios):
    try:
        cases = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit("jev_oracle_check.py: error: cannot read cases file: {}".format(error))
    by_title = {scenario["title"].strip().lower(): scenario for scenario in scenarios}
    resolved = []
    for case in cases:
        scenario = by_title.get(str(case.get("scenario", "")).strip().lower())
        if not scenario or not case.get("expected"):
            sys.stderr.write("jev_oracle_check.py: error: case {} has no matching PRD scenario title "
                             "or no expected outcome\n".format(case.get("case", "?")))
            sys.exit(2)
        resolved.append((case, scenario))
    return resolved


def main():
    parser = argparse.ArgumentParser(description="Check pinned code-first oracles against PRD scenarios with Jev.")
    parser.add_argument("--prd", required=True, help="Path to the feature's PRD.md")
    parser.add_argument("--cases", required=True, help="JSON file of pinned cases")
    parser.add_argument("--accept-threshold", type=float, default=0.85)
    args = parser.parse_args()

    try:
        scenarios = sdd_docs.prd_scenarios(sdd_docs.read_text(args.prd))
    except OSError as error:
        sys.stderr.write("jev_oracle_check.py: error: cannot read {}: {}\n".format(args.prd, error))
        sys.exit(2)
    cases = load_cases(args.cases, scenarios)

    client = JevClient.from_environment()
    if not client.configured:
        print_compact(client.check())
        return
    requests = [({"scenario": scenario["text"], "expected": case["expected"]}, {
        "oracle": ("Does `expected` state the outcome required by the Then steps of `scenario`?",
                   ORACLE_CRITERIA),
    }) for case, scenario in cases]
    try:
        answers = client.ask_many(requests)
    except JevUnavailable as error:
        print_compact({"available": False, "reason": str(error)})
        return

    review = 0
    for (case, _), answer_set in zip(cases, answers):
        answer = answer_set["oracle"]
        ok = answer["choice"] == "matches" and answer["confidence"] >= args.accept_threshold
        review += 0 if ok else 1
        print_compact({"case": case.get("case"), "route": "ok" if ok else "review", "jev": format_answer(answer)})
    print_compact({"available": True, "cases": len(cases), "review": review})


if __name__ == "__main__":
    main()
