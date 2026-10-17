"""Read the parts of .sdd documents that Jev checks: BRIEF rules, PRD scenarios, ARCH traceability, UL-MAP terms.

The parsers follow the templates in this plugin (clarify/references/brief-template.md,
prd/references/prd-template.md, architecture/references/arch-template.md,
ubiquitous-language-mapping/references/ul-map-template.md). They are lenient: a
section that is missing yields an empty result, never an error.
"""

import re
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
SCENARIO = re.compile(r"^\s*Scenario(?: Outline)?:\s*(.*\S)\s*$")
PLACEHOLDER = re.compile(r"^\[.*\]$|^<.*>$")


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def sections(text, level):
    """Split markdown into (heading, body) pairs at the given heading level."""
    result = []
    heading, body = None, []
    for line in text.splitlines():
        match = HEADING.match(line)
        if match and len(match.group(1)) <= level:
            if heading is not None:
                result.append((heading, "\n".join(body).strip()))
            heading, body = (match.group(2), []) if len(match.group(1)) == level else (None, [])
            continue
        if heading is not None:
            body.append(line)
    if heading is not None:
        result.append((heading, "\n".join(body).strip()))
    return result


def section_body(text, level, title_contains):
    for heading, body in sections(text, level):
        if title_contains.lower() in heading.lower():
            return body
    return ""


def brief_requirements(text):
    body = section_body(text, 2, "Requirements")
    return [line.strip()[2:].strip() for line in body.splitlines()
            if line.strip().startswith(("- ", "* ")) and not PLACEHOLDER.match(line.strip()[2:].strip())]


def brief_rules(text):
    """[(rule name, example table text)] from the BRIEF's Examples section."""
    examples = section_body(text, 2, "Examples")
    return [(heading.split(":", 1)[-1].strip(), body)
            for heading, body in sections(examples, 3)
            if heading.lower().startswith("rule") and not PLACEHOLDER.match(heading.split(":", 1)[-1].strip())]


def prd_scenarios(text):
    """[{"title", "story", "text"}] for every Gherkin scenario in the PRD."""
    scenarios, story, in_gherkin, current = [], "", False, None
    for line in text.splitlines():
        heading = HEADING.match(line)
        if heading and not in_gherkin:
            if heading.group(2).upper().startswith("US-"):
                story = heading.group(2).split()[0]
            continue
        if line.strip().startswith("```"):
            in_gherkin = line.strip().lower().startswith("```gherkin") if not in_gherkin else False
            if not in_gherkin and current:
                scenarios.append(current)
                current = None
            continue
        if not in_gherkin:
            continue
        match = SCENARIO.match(line)
        if match:
            if current:
                scenarios.append(current)
            current = {"title": match.group(1), "story": story, "lines": [line.strip()]}
        elif current and line.strip():
            current["lines"].append(line.strip())
    if current:
        scenarios.append(current)
    return [{"title": scenario["title"], "story": scenario["story"], "text": "\n".join(scenario["lines"])}
            for scenario in scenarios if not PLACEHOLDER.match(scenario["title"])]


def arch_traceability(text):
    return section_body(text, 2, "Traceability")


def ul_map_terms(text):
    """(domain terms, technical names) from UL-MAP sections 1 and 2."""
    domain_terms, technical_names = [], []
    for title in ("Nouns", "Actions"):
        for line in section_body(text, 2, title).splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 2 or not cells[0] or cells[0].startswith((":", "-", "*(")) \
                    or cells[0] in ("Domain Term", "Business Action"):
                continue
            domain_terms.append(cells[0])
            if cells[1] and not cells[1].startswith("*("):
                technical_names.append(cells[1].strip("`"))
    return domain_terms, technical_names


def find_ul_map(feature_folder):
    """UL-MAP lives at .sdd/UL-MAP.md, the parent of the feature folder."""
    candidate = Path(feature_folder).parent / "UL-MAP.md"
    return candidate if candidate.is_file() else None
