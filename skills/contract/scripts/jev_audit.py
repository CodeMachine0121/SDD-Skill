#!/usr/bin/env python3
"""Ask Jev (TypeSafe's decision model) to audit one contract clause.

Claude derives the oracle, locates the test and code, writes its own shadow
verdict, then runs this script. Jev answers the two Phase 3 audit questions as
typed choices; this script turns Jev's picks into a Status and a Route with a
fixed rule table, so neither model can reinterpret the rules.

Each audit is a separate request: the test audit sees only the oracle and the
test lines, the code audit sees only the oracle and the code lines. Claude passes
file:line references; the script reads the lines itself, so Claude never has to
re-type code it already read.

Modes:
  --check   Run once at the start of Phase 3. Prints {"available": ...}. When
            false, skip the Jev step for the rest of the run.
  (audit)   Prints one compact JSON line per clause; --verbose adds Jev's full
            probability distributions.

Exit codes: 0 always for Jev problems (route "skipped" with a reason, so
/contract continues); 2 for caller mistakes (bad arguments, unreadable refs).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from jev_client import (JevClient, JevUnavailable, BadReference, read_references,  # noqa: E402
                        print_compact, format_answer)

TEST_AUDIT_INSTRUCTIONS = (
    "Does the test in `test_lines` assert the expected outcome in `oracle`? "
    "`concrete_form` is how that outcome appears in code, when known. "
    "Judge the test against the oracle only."
)
TEST_AUDIT_CRITERIA = {
    "asserts-oracle": "The test asserts exactly the oracle outcome.",
    "mis-asserted": "The test asserts a different outcome than the oracle.",
    "shallow": "The test exists but would still pass if the oracle outcome were wrong, "
               "for example it only checks that no error occurred or asserts a weaker condition.",
    "no-test": "The lines do not test this clause at all.",
}

CODE_AUDIT_INSTRUCTIONS = (
    "Does the production code in `code_lines` produce the expected outcome in `oracle` "
    "for the situation the clause describes? `concrete_form` is how that outcome appears "
    "in code, when known. Judge the code against the oracle only."
)
CODE_AUDIT_CRITERIA = {
    "produces-oracle": "The code path yields the oracle outcome.",
    "diverges": "The code path yields a different outcome than the oracle.",
    "unclear": "The outcome cannot be determined by reading this code "
               "(branchy logic, external state, missing context).",
    "not-implemented": "No code path in the lines satisfies the clause.",
}

TEST_CHOICES = tuple(TEST_AUDIT_CRITERIA)
CODE_CHOICES = tuple(CODE_AUDIT_CRITERIA)


def fixed_answer(choice, criteria):
    """An answer decided without Jev, e.g. no test was located for the clause."""
    return {
        "choice": choice,
        "confidence": 1.0,
        "probabilities": {option: 1.0 if option == choice else 0.0 for option in criteria},
    }


def derive_status(test_choice, code_choice):
    if code_choice == "diverges":
        return "violation"
    if code_choice == "not-implemented":
        return "gap"
    if code_choice == "unclear":
        return "unclear"
    if test_choice == "asserts-oracle":
        return "conforms"
    if test_choice == "no-test":
        return "partial"
    return "mis-asserted"


def derive_route(status, confidence, agree, accept_threshold, recheck_threshold):
    if status == "violation":
        return "escalate", "violation"
    if not agree:
        return "escalate", "disagree"
    if confidence < recheck_threshold:
        return "escalate", "low confidence"
    if confidence < accept_threshold:
        return "recheck", "mid confidence"
    return "accept", ""


def parse_shadow(value):
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 2 or parts[0] not in TEST_CHOICES or parts[1] not in CODE_CHOICES:
        raise argparse.ArgumentTypeError(
            "expected '<test-audit>,<code-audit>', e.g. 'asserts-oracle,produces-oracle'")
    return parts


def build_parser():
    parser = argparse.ArgumentParser(description="Audit one contract clause with Jev.")
    parser.add_argument("--check", action="store_true",
                        help="Only report whether Jev is usable; run once at the start of Phase 3")
    parser.add_argument("--clause", help="Clause id, e.g. AC-2")
    parser.add_argument("--oracle", help="Business-observable expected outcome from Phase 2")
    parser.add_argument("--concrete-form", default="", help="The oracle bridged to code via UL-MAP/ARCH")
    parser.add_argument("--test-ref", action="append", metavar="PATH[:START[-END]]",
                        help="Test lines for this clause; repeatable; omit when no test was found")
    parser.add_argument("--code-ref", action="append", metavar="PATH[:START[-END]]",
                        help="Code-path lines for this clause; repeatable; omit when no code was found")
    parser.add_argument("--shadow", type=parse_shadow,
                        help="Claude's own verdict, written BEFORE running this script: '<test>,<code>'")
    parser.add_argument("--accept-threshold", type=float, default=0.85)
    parser.add_argument("--recheck-threshold", type=float, default=0.60)
    parser.add_argument("--verbose", action="store_true", help="Include Jev's full probability distributions")
    return parser


def audit(args, client):
    oracle_state = {"oracle": args.oracle, "concrete_form": args.concrete_form or "not pinned"}
    test_lines = read_references(args.test_ref)
    code_lines = read_references(args.code_ref)

    if test_lines:
        test = client.ask_choice(dict(oracle_state, test_lines=test_lines),
                                 TEST_AUDIT_INSTRUCTIONS, TEST_AUDIT_CRITERIA)
    else:
        test = fixed_answer("no-test", TEST_AUDIT_CRITERIA)

    if code_lines:
        code = client.ask_choice(dict(oracle_state, code_lines=code_lines),
                                 CODE_AUDIT_INSTRUCTIONS, CODE_AUDIT_CRITERIA)
    else:
        code = fixed_answer("not-implemented", CODE_AUDIT_CRITERIA)

    status = derive_status(test["choice"], code["choice"])
    agree = args.shadow == [test["choice"], code["choice"]]
    confidence = min(test["confidence"], code["confidence"])
    route, reason = derive_route(status, confidence, agree, args.accept_threshold, args.recheck_threshold)
    result = {
        "clause": args.clause,
        "status": status,
        "route": route,
        "reason": reason,
        "agree": agree,
        "jev_test": format_answer(test),
        "jev_code": format_answer(code),
    }
    if args.verbose:
        result["test_probabilities"] = test["probabilities"]
        result["code_probabilities"] = code["probabilities"]
    return result


def main():
    parser = build_parser()
    args = parser.parse_args()
    client = JevClient.from_environment()

    if args.check:
        print_compact(client.check())
        return
    missing = [flag for flag, value in (("--clause", args.clause), ("--oracle", args.oracle),
                                        ("--shadow", args.shadow)) if not value]
    if missing:
        parser.error("the following arguments are required: " + ", ".join(missing))

    try:
        if not client.configured:
            raise JevUnavailable(client.check()["reason"])
        result = audit(args, client)
    except BadReference as error:
        parser.exit(2, "jev_audit.py: error: {}\n".format(error))
    except JevUnavailable as error:
        result = {"clause": args.clause, "route": "skipped", "reason": str(error)}
    print_compact(result)


if __name__ == "__main__":
    main()
