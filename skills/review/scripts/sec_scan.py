#!/usr/bin/env python3
"""Security scan for /review: run the project's scanners, merge their SARIF output,
add built-in secret checks, mark actively exploited CVEs, and scope everything to the diff.

The output is a list of *candidates*. /review verifies every candidate before it becomes
a finding; nothing here is a verdict.

Layers
  1. Built-in secret patterns on added lines (offline, language-agnostic).
  2. External scanners that emit SARIF (Semgrep, OSV-Scanner, Trivy, Gitleaks, CodeQL, ...).
     Each one updates its own rules and advisory data from the network.
  3. CISA Known Exploited Vulnerabilities catalog, downloaded and cached for 24 hours,
     to flag CVEs that are exploited in the wild.

Configuration
  .sdd/security-scanners.json (optional). Without it, the defaults below are used for
  whichever of those tools are on PATH. Commands are argument arrays, never shell strings.
  Placeholders: {sarif} = output file for that scanner, {root} = repository root.

Network
  Allowed by default, on developer machines and in CI alike. Only advisory and rule data
  is downloaded; no source code is uploaded by this script. --offline skips the KEV
  download and every scanner marked "network": true that has no "offline_command".
  When a download fails, the last cached copy is used and its date is reported.

Usage
  sec_scan.py --check
  sec_scan.py [--base REV] [--out FILE] [--offline] [--fail-on none|high|any]
  sec_scan.py --all [--out FILE] [--fail-on high]      # whole repository, for scheduled CI

Prints one compact JSON summary line on stdout; full candidates go to --out.
Exit codes: 0 ok, 1 --fail-on threshold reached, 2 usage or environment error.
Python 3.9+, standard library only.
"""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
KEV_TTL_SECONDS = 24 * 3600
USER_AGENT = "sdd-skills-sec-scan/1.0"
CONFIG_PATH = ".sdd/security-scanners.json"
DEFAULT_OUT = ".sdd/SECURITY-SCAN.json"
REVIEW_RULES = ".sdd/REVIEW.md"

# Defaults, used only when no config file exists and the binary is on PATH.
# Flags differ between tool versions; pin your own in .sdd/security-scanners.json.
DEFAULT_SCANNERS = [
    {
        "name": "semgrep",
        "command": ["semgrep", "scan", "--config", "p/default", "--sarif", "--output", "{sarif}",
                    "--metrics", "off", "--quiet", "{root}"],
        "network": True,
        "timeout": 900,
    },
    {
        "name": "osv-scanner",
        "command": ["osv-scanner", "--format", "sarif", "--output", "{sarif}", "-r", "{root}"],
        "network": True,
        "timeout": 600,
    },
    {
        "name": "trivy",
        "command": ["trivy", "fs", "--quiet", "--format", "sarif", "--output", "{sarif}",
                    "--scanners", "vuln,secret,misconfig", "{root}"],
        "network": True,
        "offline_command": ["trivy", "fs", "--quiet", "--skip-db-update", "--offline-scan",
                            "--format", "sarif", "--output", "{sarif}",
                            "--scanners", "vuln,secret,misconfig", "{root}"],
        "timeout": 900,
    },
    {
        "name": "gitleaks",
        "command": ["gitleaks", "detect", "--no-banner", "--no-git", "--source", "{root}",
                    "--report-format", "sarif", "--report-path", "{sarif}"],
        "network": False,
        "timeout": 600,
    },
]

SECRET_PATTERNS = [
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws-access-key-id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("stripe-live-key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{20,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]
GENERIC_SECRET = re.compile(
    r"""(?i)\b(api[_-]?key|secret|client[_-]?secret|password|passwd|token|access[_-]?key)\b"""
    r"""\s*[:=]\s*["']([^"'\s]{12,})["']""")
PLACEHOLDER = re.compile(r"(?i)(example|changeme|change-me|dummy|sample|placeholder|your[_-]|xxxx|\$\{|<[^>]+>|\*\*\*)")
CVE = re.compile(r"\bCVE-\d{4}-\d{4,}\b")
SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def fail(message):
    print(json.dumps({"status": "error", "reason": message}))
    sys.exit(2)


def git(*args, cwd):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def repo_root():
    try:
        return Path(git("rev-parse", "--show-toplevel", cwd=os.getcwd()).strip())
    except (RuntimeError, FileNotFoundError):
        fail("not inside a git repository")


def default_base(root):
    try:
        branch = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=root).strip()
        return git("merge-base", branch, "HEAD", cwd=root).strip()
    except RuntimeError:
        pass
    for branch in ("main", "master"):
        try:
            return git("merge-base", branch, "HEAD", cwd=root).strip()
        except RuntimeError:
            pass
    fail("cannot determine the base branch; pass --base")


# ---------------------------------------------------------------- diff and paths

def changed_lines(root, base):
    """Map each changed file (new path) to the set of added line numbers, working tree included."""
    out = git("diff", "--unified=0", "--no-color", "--no-ext-diff", base, cwd=root)
    files, current = {}, None
    for line in out.splitlines():
        if line.startswith("+++ "):
            path = line[4:]
            current = None if path == "/dev/null" else path[2:] if path.startswith("b/") else path
            if current is not None:
                files.setdefault(current, set())
        elif line.startswith("@@") and current is not None:
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, count = int(match.group(1)), int(match.group(2) or "1")
            files[current].update(range(start, start + count))
    for path in git("ls-files", "--others", "--exclude-standard", cwd=root).splitlines():
        full = root / path
        try:
            count = sum(1 for _ in full.open("rb"))
        except OSError:
            continue
        files[path] = set(range(1, count + 1))
    return files


def glob_to_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def ignore_patterns(root):
    """Read the bullet list under '## Ignore paths' in .sdd/REVIEW.md."""
    path = root / REVIEW_RULES
    if not path.is_file():
        return []
    patterns, inside = [], False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "ignore paths"
            continue
        if inside and line.lstrip().startswith("- "):
            item = line.lstrip()[2:].strip().strip("`[]").strip()
            item = re.sub(r"^e\.g\.\s*", "", item).strip("`")
            if item and " " not in item:
                patterns.append((glob_to_regex(item), "/" in item))
    return patterns


def ignored(path, patterns):
    name = path.rsplit("/", 1)[-1]
    return any(rx.match(path if has_slash else name) for rx, has_slash in patterns)


# ---------------------------------------------------------------- layer 1: built-in secrets

def entropy(text):
    counts = {c: text.count(c) for c in set(text)}
    return -sum(n / len(text) * math.log2(n / len(text)) for n in counts.values())


def redact(value):
    return value[:4] + "…" if len(value) > 4 else "…"


def builtin_secrets(root, targets):
    """targets: {path: set(lines) or None for every line}."""
    found = []
    for path, lines in targets.items():
        full = root / path
        try:
            if full.stat().st_size > 2_000_000:
                continue
            text = full.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if lines is not None and number not in lines:
                continue
            for rule, rx in SECRET_PATTERNS:
                match = rx.search(line)
                if match:
                    found.append(candidate("builtin", f"secret/{rule}", "secret", "high", path, number,
                                           f"Possible {rule} ({redact(match.group(0))})"))
            match = GENERIC_SECRET.search(line)
            if match and not PLACEHOLDER.search(match.group(2)) and entropy(match.group(2)) >= 3.5:
                found.append(candidate("builtin", "secret/generic-assignment", "secret", "medium", path, number,
                                       f"Hard-coded {match.group(1)} ({redact(match.group(2))})"))
    return found


# ---------------------------------------------------------------- layer 2: SARIF scanners

def load_config(root, explicit):
    path = Path(explicit) if explicit else root / CONFIG_PATH
    if not path.is_file():
        if explicit:
            fail(f"config not found: {explicit}")
        return [dict(s) for s in DEFAULT_SCANNERS if shutil.which(s["command"][0])], True, "defaults"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        fail(f"invalid JSON in {path}: {error}")
    scanners = data.get("scanners", [])
    if data.get("use_defaults", False):
        names = {s.get("name") for s in scanners}
        scanners += [dict(s) for s in DEFAULT_SCANNERS if s["name"] not in names and shutil.which(s["command"][0])]
    for s in scanners:
        if not isinstance(s.get("command"), list) or not s["command"] or not s.get("name"):
            fail(f"each scanner in {path} needs a name and a command array")
    return scanners, data.get("kev", True), str(path.relative_to(root) if path.is_relative_to(root) else path)


def run_scanner(scanner, root, offline, workdir):
    name = scanner["name"]
    command = scanner["command"]
    if offline and scanner.get("network", False):
        if not scanner.get("offline_command"):
            return [], "skipped (offline)"
        command = scanner["offline_command"]
    if not shutil.which(command[0]):
        return [], "missing"
    sarif = workdir / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', name)}.sarif"
    args = [part.replace("{sarif}", str(sarif)).replace("{root}", str(root)) for part in command]
    try:
        result = subprocess.run(args, cwd=root, capture_output=True, text=True,
                                timeout=scanner.get("timeout", 900))
    except subprocess.TimeoutExpired:
        return [], "timeout"
    if not sarif.is_file():
        tail = (result.stderr or result.stdout).strip().splitlines()[-1:] or ["no output"]
        return [], f"failed (exit {result.returncode}: {tail[0][:160]})"
    try:
        found = parse_sarif(json.loads(sarif.read_text(encoding="utf-8")), name, root)
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as error:
        return [], f"unreadable SARIF ({error})"
    return found, f"ran ({len(found)})"


def sarif_severity(result, rule):
    props = {**(rule.get("properties") or {}), **(result.get("properties") or {})}
    score = props.get("security-severity")
    try:
        score = float(score)
        return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low"
    except (TypeError, ValueError):
        pass
    level = result.get("level") or (rule.get("defaultConfiguration") or {}).get("level") or "warning"
    return {"error": "high", "warning": "medium", "note": "low"}.get(level, "info")


def sarif_category(tool, rule_id, rule):
    text = " ".join([tool, rule_id, " ".join((rule.get("properties") or {}).get("tags", []))]).lower()
    if CVE.search(rule_id) or "vuln" in text or "ghsa" in text or "dependency" in text or tool in ("osv-scanner",):
        return "dependency"
    if "secret" in text or tool == "gitleaks":
        return "secret"
    if "misconfig" in text or "iac" in text:
        return "misconfig"
    return "code"


def to_repo_path(uri, root):
    uri = urllib.parse.unquote(uri[7:] if uri.startswith("file://") else uri)
    path = Path(uri)
    if path.is_absolute():
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return path.as_posix()
    return path.as_posix()


def parse_sarif(doc, tool_fallback, root):
    found = []
    for run in doc.get("runs", []):
        driver = (run.get("tool") or {}).get("driver") or {}
        tool = tool_fallback
        rules = {r.get("id"): r for r in driver.get("rules", []) if isinstance(r, dict)}
        for result in run.get("results", []):
            rule_id = result.get("ruleId") or (result.get("rule") or {}).get("id") or "unknown"
            rule = rules.get(rule_id, {})
            message = ((result.get("message") or {}).get("text") or
                       (rule.get("shortDescription") or {}).get("text") or rule_id)
            location = ((result.get("locations") or [{}])[0].get("physicalLocation") or {})
            uri = (location.get("artifactLocation") or {}).get("uri", "")
            line = (location.get("region") or {}).get("startLine")
            text_for_cves = " ".join([rule_id, message, json.dumps(rule.get("help", ""))])
            item = candidate(tool, rule_id, sarif_category(tool, rule_id, rule), sarif_severity(result, rule),
                             to_repo_path(uri, root) if uri else "", line, message)
            item["cves"] = sorted(set(CVE.findall(text_for_cves)))
            found.append(item)
    return found


# ---------------------------------------------------------------- layer 3: KEV

def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "sdd-skills"


def load_kev(offline):
    """Return (set of CVE ids, status string)."""
    path = cache_dir() / "kev.json"
    fresh = path.is_file() and time.time() - path.stat().st_mtime < KEV_TTL_SECONDS
    if not fresh and not offline:
        try:
            request = urllib.request.Request(KEV_URL, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode("utf-8"))
            ids = [v["cveID"] for v in data["vulnerabilities"] if CVE.fullmatch(v.get("cveID", ""))]
            if not ids:
                raise ValueError("empty catalog")
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"cves": ids, "catalogVersion": data.get("catalogVersion")}))
            tmp.replace(path)
            return set(ids), f"fresh {time.strftime('%Y-%m-%d')}"
        except Exception as error:  # network, schema or disk; fall back to cache
            reason = type(error).__name__
            if not path.is_file():
                return set(), f"unavailable ({reason})"
    if not path.is_file():
        return set(), "unavailable (offline, no cache)"
    try:
        ids = set(json.loads(path.read_text())["cves"])
    except (json.JSONDecodeError, KeyError, OSError):
        return set(), "unavailable (corrupt cache)"
    stamp = time.strftime("%Y-%m-%d", time.localtime(path.stat().st_mtime))
    return ids, f"{'fresh' if fresh else 'cache'} {stamp}"


# ---------------------------------------------------------------- assembly

def candidate(source, rule, category, severity, path, line, message):
    return {"source": source, "rule": rule, "category": category, "severity": severity,
            "file": path, "line": line, "message": " ".join(str(message).split())[:300],
            "cves": [], "kev": False, "scope": None}


def scope_of(item, diff):
    if diff is None:
        return "repository"
    if item["file"] not in diff:
        return "outside-diff"
    if item["line"] and item["line"] in diff[item["file"]]:
        return "added-line"
    return "changed-file"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="report available scanners and KEV status")
    parser.add_argument("--base", help="diff base revision (default: merge-base with the default branch)")
    parser.add_argument("--all", action="store_true", help="scan the whole repository, not just the diff")
    parser.add_argument("--offline", action="store_true", help="no network: skip KEV download and network scanners")
    parser.add_argument("--config", help=f"scanner config (default: {CONFIG_PATH})")
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"candidates file (default: {DEFAULT_OUT})")
    parser.add_argument("--fail-on", choices=["none", "high", "any"], default="none",
                        help="exit 1 when in-scope candidates reach this level (high = high/critical, KEV or secret)")
    args = parser.parse_args()

    root = repo_root()
    scanners, use_kev, config_source = load_config(root, args.config)

    if args.check:
        status = {}
        for s in scanners:
            status[s["name"]] = "available" if shutil.which(s["command"][0]) else "missing"
        for s in DEFAULT_SCANNERS:
            status.setdefault(s["name"], "available (not configured)" if shutil.which(s["command"][0]) else "missing")
        kev_path = cache_dir() / "kev.json"
        print(json.dumps({"status": "ok", "config": config_source, "scanners": status,
                          "kev_cache": time.strftime("%Y-%m-%d", time.localtime(kev_path.stat().st_mtime))
                          if kev_path.is_file() else "none"}))
        return 0

    diff = None
    if not args.all:
        try:
            base = args.base or default_base(root)
            diff = changed_lines(root, base)
        except RuntimeError as error:
            fail(str(error))
    patterns = ignore_patterns(root)
    out = Path(args.out) if Path(args.out).is_absolute() else root / args.out
    if out.resolve().is_relative_to(root.resolve()):
        patterns.append((glob_to_regex(out.resolve().relative_to(root.resolve()).as_posix()), True))
    patterns.append((glob_to_regex(CONFIG_PATH), True))
    if diff is not None:
        diff = {p: lines for p, lines in diff.items() if not ignored(p, patterns)}

    if diff is not None:
        targets = {p: lines for p, lines in diff.items()}
    else:
        targets = {p: None for p in git("ls-files", cwd=root).splitlines() if not ignored(p, patterns)}
    candidates = builtin_secrets(root, targets)

    scanner_status = {}
    with tempfile.TemporaryDirectory(prefix="sdd-sec-") as tmp:
        for scanner in scanners:
            found, status = run_scanner(scanner, root, args.offline, Path(tmp))
            scanner_status[scanner["name"]] = status
            candidates.extend(found)

    kev_ids, kev_status = load_kev(args.offline) if use_kev else (set(), "disabled")
    kept, seen = [], set()
    for item in candidates:
        if item["file"] and ignored(item["file"], patterns):
            continue
        key = (item["rule"], item["file"], item["line"])
        if key in seen:
            continue
        seen.add(key)
        item["kev"] = any(c in kev_ids for c in item["cves"])
        if item["kev"]:
            item["severity"] = "critical"
        item["scope"] = scope_of(item, diff)
        kept.append(item)
    order = {"added-line": 0, "changed-file": 1, "repository": 1, "outside-diff": 2}
    kept.sort(key=lambda c: (order[c["scope"]], -c["kev"], -SEVERITY_ORDER[c["severity"]], c["file"], c["line"] or 0))
    for number, item in enumerate(kept, start=1):
        item["id"] = f"S-{number}"

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "mode": "repository" if diff is None else "diff",
        "base": None if diff is None else (args.base or "merge-base"),
        "offline": args.offline, "scanners": scanner_status, "kev": kev_status,
        "candidates": kept}, indent=2, ensure_ascii=False))

    in_scope = [c for c in kept if c["scope"] != "outside-diff"]
    by_scope = {}
    for c in kept:
        by_scope[c["scope"]] = by_scope.get(c["scope"], 0) + 1
    print(json.dumps({"status": "ok", "config": config_source, "scanners": scanner_status, "kev": kev_status,
                      "candidates": len(kept), "by_scope": by_scope,
                      "kev_hits": sum(c["kev"] for c in kept),
                      "out": out.relative_to(root).as_posix() if out.is_relative_to(root) else str(out)},
                     ensure_ascii=False))

    if args.fail_on == "any" and in_scope:
        return 1
    if args.fail_on == "high" and any(c["kev"] or c["category"] == "secret" or
                                      SEVERITY_ORDER[c["severity"]] >= 3 for c in in_scope):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
