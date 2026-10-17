#!/usr/bin/env python3
"""Ask Jev (TypeSafe's decision model) to audit one contract clause.

Claude derives the oracle, locates the test and code, writes its own shadow
verdict, then runs this script. Jev answers the two Phase 3 audit questions as
typed choices; this script turns Jev's picks into a Status and a Route with a
fixed rule table, so neither model can reinterpret the rules.

Each audit is a separate request: the test audit sees only the oracle and the
test excerpt, the code audit sees only the oracle and the code excerpt.

Output is one JSON object on stdout. The script always exits 0 so /contract can
continue; when Jev cannot be reached, route is "skipped" and reason says why.

API: POST https://api.typesafe.ai/v1/systemone (https://docs.typesafe.ai/api)
Key: JEV_API_KEY, else macOS Keychain service "jev".
Standard library only; runs on Python 3.9+.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

DEFAULT_API_URL = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-latest"
KEYCHAIN_SERVICE = "jev"
RETRYABLE_STATUSES = (429, 529)
MAX_ATTEMPTS = 4

TEST_AUDIT_INSTRUCTIONS = (
    "Does the test in `test_excerpt` assert the expected outcome in `oracle`? "
    "`concrete_form` is how that outcome appears in code, when known. "
    "Judge the test against the oracle only."
)
TEST_AUDIT_CRITERIA = {
    "asserts-oracle": "The test asserts exactly the oracle outcome.",
    "mis-asserted": "The test asserts a different outcome than the oracle.",
    "shallow": "The test exists but would still pass if the oracle outcome were wrong, "
               "for example it only checks that no error occurred or asserts a weaker condition.",
    "no-test": "The excerpt does not test this clause at all.",
}

CODE_AUDIT_INSTRUCTIONS = (
    "Does the production code in `code_excerpt` produce the expected outcome in `oracle` "
    "for the situation the clause describes? `concrete_form` is how that outcome appears "
    "in code, when known. Judge the code against the oracle only."
)
CODE_AUDIT_CRITERIA = {
    "produces-oracle": "The code path yields the oracle outcome.",
    "diverges": "The code path yields a different outcome than the oracle.",
    "unclear": "The outcome cannot be determined by reading this code "
               "(branchy logic, external state, missing context).",
    "not-implemented": "No code path in the excerpt satisfies the clause.",
}

TEST_CHOICES = tuple(TEST_AUDIT_CRITERIA)
CODE_CHOICES = tuple(CODE_AUDIT_CRITERIA)


class JevUnavailable(Exception):
    """Jev could not answer; the clause falls back to Claude's own audit."""


def resolve_api_key():
    key = os.environ.get("JEV_API_KEY", "").strip()
    if key:
        return key
    if sys.platform != "darwin":
        return ""
    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def ask_choice(api_url, api_key, model, state, instructions, criteria):
    """Send one choice question to Jev and return its answer object."""
    body = json.dumps({
        "state": state,
        "model": model,
        "questions": {"audit": {"type": "choice", "instructions": instructions, "criteria": criteria}},
    }).encode("utf-8")
    request = urllib.request.Request(
        api_url, data=body, method="POST",
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
    )
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as error:
            if error.code in RETRYABLE_STATUSES and attempt < MAX_ATTEMPTS - 1:
                time.sleep(2 ** attempt)
                continue
            detail = error.read().decode("utf-8", "replace")[:300]
            raise JevUnavailable("Jev returned HTTP {}: {}".format(error.code, detail))
        except (urllib.error.URLError, TimeoutError) as error:
            raise JevUnavailable("Could not reach Jev: {}".format(error))
        except ValueError:
            raise JevUnavailable("Jev returned a response that is not JSON")
    answer = payload.get("answers", {}).get("audit")
    if not answer or answer.get("choice") not in criteria:
        raise JevUnavailable("Jev response has no usable answer for the audit question")
    return {
        "choice": answer["choice"],
        "confidence": float(answer.get("confidence", 0.0)),
        "probabilities": {option: round(float(answer.get("probabilities", {}).get(option, 0.0)), 4)
                          for option in criteria},
        "model": payload.get("model", model),
    }


def fixed_answer(choice, criteria):
    """An answer decided without Jev, e.g. no test was located for the clause."""
    return {
        "choice": choice,
        "confidence": 1.0,
        "probabilities": {option: 1.0 if option == choice else 0.0 for option in criteria},
        "model": "none (no excerpt located)",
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
        return "escalate", "violation: a wrong behavior always gets a human look"
    if not agree:
        return "escalate", "Claude and Jev disagree"
    if confidence < recheck_threshold:
        return "escalate", "low confidence"
    if confidence < accept_threshold:
        return "recheck", "mid confidence: Claude re-reads the path, may run the mapped test"
    return "accept", ""


def read_excerpt(path):
    if not path:
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def parse_shadow(value):
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 2 or parts[0] not in TEST_CHOICES or parts[1] not in CODE_CHOICES:
        raise argparse.ArgumentTypeError(
            "expected '<test-audit>,<code-audit>', e.g. 'asserts-oracle,produces-oracle'")
    return parts


def build_parser():
    parser = argparse.ArgumentParser(description="Audit one contract clause with Jev.")
    parser.add_argument("--clause", required=True, help="Clause id, e.g. AC-2")
    parser.add_argument("--oracle", required=True, help="Business-observable expected outcome from Phase 2")
    parser.add_argument("--concrete-form", default="", help="The oracle bridged to code via UL-MAP/ARCH")
    parser.add_argument("--test-excerpt", default="", help="File holding the mapped test; omit when no test was found")
    parser.add_argument("--code-excerpt", default="", help="File holding the code path; omit when no code was found")
    parser.add_argument("--shadow", required=True, type=parse_shadow,
                        help="Claude's own verdict, written BEFORE running this script: '<test>,<code>'")
    parser.add_argument("--accept-threshold", type=float, default=0.85)
    parser.add_argument("--recheck-threshold", type=float, default=0.60)
    return parser


def audit(args, api_key, api_url, model):
    oracle_state = {"oracle": args.oracle, "concrete_form": args.concrete_form or "not pinned"}
    test_excerpt = read_excerpt(args.test_excerpt)
    code_excerpt = read_excerpt(args.code_excerpt)

    if test_excerpt.strip():
        test = ask_choice(api_url, api_key, model, dict(oracle_state, test_excerpt=test_excerpt),
                          TEST_AUDIT_INSTRUCTIONS, TEST_AUDIT_CRITERIA)
    else:
        test = fixed_answer("no-test", TEST_AUDIT_CRITERIA)

    if code_excerpt.strip():
        code = ask_choice(api_url, api_key, model, dict(oracle_state, code_excerpt=code_excerpt),
                          CODE_AUDIT_INSTRUCTIONS, CODE_AUDIT_CRITERIA)
    else:
        code = fixed_answer("not-implemented", CODE_AUDIT_CRITERIA)

    status = derive_status(test["choice"], code["choice"])
    agree = args.shadow == [test["choice"], code["choice"]]
    confidence = min(test["confidence"], code["confidence"])
    route, reason = derive_route(status, confidence, agree, args.accept_threshold, args.recheck_threshold)
    return {
        "clause": args.clause,
        "status": status,
        "route": route,
        "reason": reason,
        "agree": agree,
        "confidence": round(confidence, 4),
        "test_audit": test,
        "code_audit": code,
        "shadow": {"test_audit": args.shadow[0], "code_audit": args.shadow[1]},
    }


def main():
    args = build_parser().parse_args()
    api_key = resolve_api_key()
    if not api_key:
        result = {"clause": args.clause, "route": "skipped",
                  "reason": "JEV_API_KEY not set and no Keychain entry for service 'jev'"}
    else:
        api_url = os.environ.get("JEV_API_URL", DEFAULT_API_URL)
        model = os.environ.get("JEV_MODEL", DEFAULT_MODEL)
        try:
            result = audit(args, api_key, api_url, model)
        except (JevUnavailable, OSError) as error:
            result = {"clause": args.clause, "route": "skipped", "reason": str(error)}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
