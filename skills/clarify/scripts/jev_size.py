#!/usr/bin/env python3
"""Ask Jev how large a requested change is, and recommend which workflow stages to run.

Run by /clarify at the end of Step 1, with Claude's plain-language understanding of
the goal. Jev picks small / medium / large; a fixed table maps the size to stages.
The output is a recommendation for the user, who makes the call.

  small   clarify -> prd -> ac-prep -> implement (code-first) -> ac-prep verify -> contract
  medium  clarify -> prd -> architecture -> ac-prep -> implement (code-first) -> ac-prep verify -> contract
  large   clarify -> prd -> architecture -> ac-prep -> implement (code-first) -> improve-codebase -> ac-prep verify -> contract

Below --min-confidence (default 0.60) the recommendation is the full pipeline.
Prints one compact JSON line. Without Jev: {"available":false,"reason":...}; exit 0.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from jev_client import JevClient, JevUnavailable, print_compact, format_answer  # noqa: E402

SIZE_CRITERIA = {
    "small": "Fits inside existing behavior: one rule added or changed, no new concept, "
             "touches a handful of places that already exist.",
    "medium": "New behavior inside the existing design: several new rules or a new flow, "
              "built from structures that already exist, with no new design decisions.",
    "large": "Introduces a new concept, new kind of data, or new flow that needs decisions "
             "about structure, or changes how existing parts fit together.",
}
STAGES = {
    "small": ["clarify", "prd", "ac-prep", "implement (code-first)", "ac-prep verify", "contract"],
    "medium": ["clarify", "prd", "architecture", "ac-prep", "implement (code-first)", "ac-prep verify", "contract"],
    "large": ["clarify", "prd", "architecture", "ac-prep", "implement (code-first)", "improve-codebase", "ac-prep verify", "contract"],
}


def main():
    parser = argparse.ArgumentParser(description="Size a requested change with Jev.")
    parser.add_argument("--goal", required=True, help="Plain-language goal from clarify Step 1")
    parser.add_argument("--findings", default="",
                        help="What investigation found: existing places it touches, what is new")
    parser.add_argument("--min-confidence", type=float, default=0.60)
    args = parser.parse_args()

    client = JevClient.from_environment()
    try:
        answer = client.ask_choice({"goal": args.goal, "findings": args.findings or "none recorded"},
                                   "How large is the change described in `goal`, given `findings`?",
                                   SIZE_CRITERIA)
    except JevUnavailable as error:
        print_compact({"available": False, "reason": str(error)})
        return
    size = answer["choice"]
    recommended = size if answer["confidence"] >= args.min_confidence else "large"
    print_compact({
        "available": True,
        "jev_size": format_answer(answer),
        "recommended": recommended,
        "reason": "" if recommended == size else "low confidence: run the full pipeline",
        "stages": STAGES[recommended],
    })


if __name__ == "__main__":
    main()
