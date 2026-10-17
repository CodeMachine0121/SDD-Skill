#!/usr/bin/env python3
"""PostToolUse hook: have Jev review a .sdd BRIEF.md, PRD.md or ARCH.md right after it is saved.

Wired in hooks/hooks.json for Write, Edit and MultiEdit. Reads the hook event from
stdin and ignores every file except .sdd/<feature>/{BRIEF,PRD,ARCH}.md.

  BRIEF.md  each rule's examples cover happy path, a boundary and an exception;
            rules and requirements use business language only
  PRD.md    each scenario uses business language only, states a concrete Then,
            and uses UL-MAP's canonical terms instead of synonyms
  ARCH.md   every PRD scenario is mapped to a component in the Traceability table

Items Jev flags with confidence >= JEV_DOC_BLOCK_THRESHOLD (default 0.75) are sent
back to Claude (exit 2, message on stderr). The file is already saved; the message
asks Claude to fix the items, or to tell the user why it thinks Jev is wrong.

Jev is optional: no key, JEV_DOC_CHECKS=off, an unreadable document or an
unreachable Jev all exit 0 silently, so the workflow runs exactly as without Jev.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jev_client import JevClient, JevUnavailable  # noqa: E402
import sdd_docs  # noqa: E402

SDD_DOCUMENT = re.compile(r"(^|/)\.sdd/[^/]+/(BRIEF|PRD|ARCH)\.md$")

BUSINESS_LANGUAGE = {
    "business-only": "Only domain and business vocabulary that a non-engineer stakeholder would use.",
    "technical": "Contains code identifiers, class, method, table or endpoint names, HTTP status codes, "
                 "error codes, frameworks, data structures, or other implementation detail.",
}
EXAMPLE_COVERAGE = {
    "complete": "The examples include the happy path, at least one boundary (the exact edge where "
                "behavior changes) and at least one exception.",
    "missing-boundary": "There is no example at a boundary where the behavior changes.",
    "missing-exception": "There is no example of an input or state that triggers different handling.",
    "missing-both": "Neither a boundary nor an exception example is present.",
}
CONCRETE_THEN = {
    "concrete": "Every Then step states a specific, observable outcome: a state, a message, or a value.",
    "vague": "At least one Then step is vague, such as 'is processed correctly' or 'works as expected'.",
}
CANONICAL_TERMS = {
    "canonical-or-none": "Uses the canonical terms from `domain_terms`, or mentions no concept that has one.",
    "synonym": "Uses a different word for a concept that has a canonical term in `domain_terms`.",
}
TRACEABILITY = {
    "mapped": "The traceability table maps this scenario to at least one component.",
    "not-mapped": "The traceability table does not map this scenario to any component.",
}

PROBLEM_TEXT = {
    "technical": "uses technical language",
    "missing-boundary": "has no boundary example",
    "missing-exception": "has no exception example",
    "missing-both": "has no boundary or exception example",
    "vague": "has a vague Then step",
    "synonym": "uses a synonym instead of a UL-MAP term",
    "not-mapped": "is not mapped to any component in the Traceability table",
}
PASSING = {"business-only", "complete", "concrete", "canonical-or-none", "mapped"}


def brief_requests(text):
    requests, labels = [], []
    for rule, examples in sdd_docs.brief_rules(text):
        requests.append(({"rule": rule, "examples": examples}, {
            "coverage": ("Do the examples in `examples` cover the rule in `rule` well enough?", EXAMPLE_COVERAGE),
            "language": ("Are `rule` and `examples` written in business language only?", BUSINESS_LANGUAGE),
        }))
        labels.append('Rule "{}"'.format(rule))
    requirements = sdd_docs.brief_requirements(text)
    if requirements:
        requests.append(({"requirements": requirements}, {
            "language": ("Are all items in `requirements` written in business language only?", BUSINESS_LANGUAGE),
        }))
        labels.append("Requirements section")
    return requests, labels


def prd_requests(text, ul_map_text):
    domain_terms, technical_names = sdd_docs.ul_map_terms(ul_map_text) if ul_map_text else ([], [])
    requests, labels = [], []
    for scenario in sdd_docs.prd_scenarios(text):
        state = {"scenario": scenario["text"]}
        language_instructions = "Is the Gherkin scenario in `scenario` written in business language only?"
        if technical_names:
            state["technical_names"] = technical_names
            language_instructions += " Any name from `technical_names` appearing in it counts as technical."
        questions = {
            "language": (language_instructions, BUSINESS_LANGUAGE),
            "then": ("Are the Then steps of `scenario` concrete and observable?", CONCRETE_THEN),
        }
        if domain_terms:
            state["domain_terms"] = domain_terms
            questions["terms"] = ("Does `scenario` refer to domain concepts by their canonical terms?",
                                  CANONICAL_TERMS)
        requests.append((state, questions))
        labels.append('Scenario "{}"{}'.format(scenario["title"],
                                               " ({})".format(scenario["story"]) if scenario["story"] else ""))
    return requests, labels


def arch_requests(text, prd_text):
    traceability = sdd_docs.arch_traceability(text)
    requests, labels = [], []
    for scenario in sdd_docs.prd_scenarios(prd_text):
        requests.append(({"scenario": scenario["text"], "traceability": traceability}, {
            "mapped": ("Does the table in `traceability` map the PRD scenario in `scenario` to a component?",
                       TRACEABILITY),
        }))
        labels.append('PRD scenario "{}"'.format(scenario["title"]))
    return requests, labels


def build_requests(path):
    kind = path.stem
    text = sdd_docs.read_text(path)
    if kind == "BRIEF":
        return brief_requests(text)
    if kind == "PRD":
        ul_map = sdd_docs.find_ul_map(path.parent)
        return prd_requests(text, sdd_docs.read_text(ul_map) if ul_map else "")
    prd = path.parent / "PRD.md"
    return arch_requests(text, sdd_docs.read_text(prd)) if prd.is_file() else ([], [])


def problems(labels, answers, threshold):
    found = []
    for label, answer_set in zip(labels, answers):
        for answer in answer_set.values():
            if answer["choice"] not in PASSING and answer["confidence"] >= threshold:
                found.append("- {} {} ({:.2f})".format(label, PROBLEM_TEXT[answer["choice"]], answer["confidence"]))
    return found


def main():
    if os.environ.get("JEV_DOC_CHECKS", "").lower() == "off":
        return 0
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    file_path = (event.get("tool_input") or {}).get("file_path", "")
    if not SDD_DOCUMENT.search(file_path.replace("\\", "/")):
        return 0
    client = JevClient.from_environment()
    if not client.configured:
        return 0
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(event.get("cwd") or ".") / path
    try:
        requests, labels = build_requests(path)
        answers = client.ask_many(requests)
    except (OSError, UnicodeDecodeError, JevUnavailable):
        return 0
    found = problems(labels, answers, float(os.environ.get("JEV_DOC_BLOCK_THRESHOLD", "0.75")))
    if not found:
        return 0
    sys.stderr.write(
        "Jev (an independent model) reviewed {} and flagged {} item(s):\n{}\n"
        "Fix these in {} and save again. If you judge Jev wrong on an item, keep the text and "
        "tell the user which item and why; the user decides.\n".format(
            path.name, len(found), "\n".join(found), path.name))
    return 2


if __name__ == "__main__":
    sys.exit(main())
