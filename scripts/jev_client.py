"""Shared client for Jev, TypeSafe's decision model. Every Jev call in this plugin goes through here.

Jev is optional everywhere: callers treat JevUnavailable (and an empty key) as "skip the
check", never as a failure of the workflow.

API: POST https://api.typesafe.ai/v1/systemone (https://docs.typesafe.ai/api)
Key: JEV_API_KEY, else macOS Keychain service "jev". Overrides: JEV_MODEL, JEV_API_URL.
Standard library only; runs on Python 3.9+.
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DEFAULT_API_URL = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-latest"
KEYCHAIN_SERVICE = "jev"
RETRYABLE_STATUSES = (429, 529)
MAX_ATTEMPTS = 4
MAX_PARALLEL_REQUESTS = 8
MAX_LINES_PER_REF = 400
REF_PATTERN = re.compile(r"^(?P<path>.+?)(?::(?P<start>\d+)(?:-(?P<end>\d+))?)?$")
MISSING_KEY_REASON = "JEV_API_KEY not set and no Keychain entry for service 'jev'"


class JevUnavailable(Exception):
    """Jev could not answer; the caller falls back to running without Jev."""


class BadReference(Exception):
    """A file:line reference could not be read; the caller must fix it."""


class JevClient:
    """One configured connection to Jev. Construct with JevClient.from_environment()."""

    def __init__(self, api_key, api_url=DEFAULT_API_URL, model=DEFAULT_MODEL):
        self.api_key = api_key
        self.api_url = api_url
        self.model = model

    @classmethod
    def from_environment(cls):
        return cls(resolve_api_key(),
                   os.environ.get("JEV_API_URL", DEFAULT_API_URL),
                   os.environ.get("JEV_MODEL", DEFAULT_MODEL))

    @property
    def configured(self):
        return bool(self.api_key)

    def ask(self, state, questions):
        """Ask several choice questions about one state in a single request.

        questions: {question_id: (instructions, criteria)} where criteria maps each
        option to its description (or None). Returns {question_id: answer} where
        answer is {"choice", "confidence", "probabilities"}.
        """
        if not self.configured:
            raise JevUnavailable(MISSING_KEY_REASON)
        body = json.dumps({
            "state": state,
            "model": self.model,
            "questions": {question_id: {"type": "choice", "instructions": instructions, "criteria": criteria}
                          for question_id, (instructions, criteria) in questions.items()},
        }).encode("utf-8")
        payload = self._post(body)
        answers = payload.get("answers", {})
        result = {}
        for question_id, (_, criteria) in questions.items():
            answer = answers.get(question_id)
            if not answer or answer.get("choice") not in criteria:
                raise JevUnavailable("Jev response has no usable answer for question '{}'".format(question_id))
            result[question_id] = {
                "choice": answer["choice"],
                "confidence": float(answer.get("confidence", 0.0)),
                "probabilities": {option: round(float(answer.get("probabilities", {}).get(option, 0.0)), 4)
                                  for option in criteria},
            }
        return result

    def ask_choice(self, state, instructions, criteria):
        """Ask one choice question about one state."""
        return self.ask(state, {"question": (instructions, criteria)})["question"]

    def ask_many(self, requests):
        """Run several independent ask() calls in parallel; requests is a list of (state, questions).

        Returns the answers in the same order. Any failure raises JevUnavailable.
        """
        if not requests:
            return []
        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL_REQUESTS, len(requests))) as executor:
            return list(executor.map(lambda request: self.ask(*request), requests))

    def check(self):
        """Report whether Jev is usable, with one tiny request. Never raises."""
        if not self.configured:
            return {"available": False, "reason": MISSING_KEY_REASON}
        try:
            self.ask_choice({"status": "ok"}, "Is `status` equal to ok?", {"yes": None, "no": None})
        except JevUnavailable as error:
            return {"available": False, "reason": str(error)}
        return {"available": True, "model": self.model}

    def _post(self, body):
        request = urllib.request.Request(
            self.api_url, data=body, method="POST",
            headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"},
        )
        for attempt in range(MAX_ATTEMPTS):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return json.loads(response.read().decode("utf-8"))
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
        raise JevUnavailable("Jev stayed overloaded after {} attempts".format(MAX_ATTEMPTS))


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


def read_reference(reference):
    """Read 'path', 'path:120' or 'path:120-160' and return the lines with a location header."""
    match = REF_PATTERN.match(reference.strip())
    path = match.group("path")
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError as error:
        raise BadReference("cannot read {}: {}".format(reference, error.strerror or error))
    start = int(match.group("start") or 1)
    end = int(match.group("end") or (match.group("start") or len(lines)))
    if start < 1 or end < start or start > len(lines):
        raise BadReference("line range out of bounds in {} (file has {} lines)".format(reference, len(lines)))
    end = min(end, len(lines), start + MAX_LINES_PER_REF - 1)
    return "// {}:{}-{}\n{}".format(path, start, end, "\n".join(lines[start - 1:end]))


def read_references(references):
    return "\n\n".join(read_reference(reference) for reference in references or [])


def print_compact(result):
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))


def format_answer(answer):
    return "{} {:.2f}".format(answer["choice"], answer["confidence"])
