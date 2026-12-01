# Scheduled security scan

A pull-request review can only catch what is known on the day it runs. Most damaging
"zero-day" incidents hit code that shipped long before the vulnerability was published.
The defence is to re-scan the main branch every day against fresh advisory data, so a
newly published vulnerability in something you already ship is found in hours, not
months.

The same script `/review` uses runs unattended in any CI system or scheduler:

```
python3 <path to sdd-skills>/skills/review/scripts/sec_scan.py \
  --all --out security-scan.json --fail-on high
```

- `--all` scans the whole repository instead of a diff.
- `--fail-on high` exits 1 when there is a high or critical finding, a secret, or any
  CVE on the CISA Known Exploited Vulnerabilities list. Use the exit code to fail the
  job or open a ticket; keep `security-scan.json` as an artifact.
- The scanners named in `.sdd/security-scanners.json` must be installed on the runner.
- Network access is expected: scanners refresh their rules and advisories, and the
  script downloads the KEV catalog (cached 24 hours under `$XDG_CACHE_HOME/sdd-skills`).
  Only rule and advisory data is downloaded; no source code is uploaded by the script.
  Check each scanner's own documentation for what it sends (for example, package
  names and versions sent to an advisory API).

## Example: GitHub Actions

Adapt to your own CI; nothing in the script depends on GitHub.

```yaml
name: scheduled-security-scan
on:
  schedule:
    - cron: "0 3 * * *"
  workflow_dispatch:
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      # Install the scanners your .sdd/security-scanners.json names, pinned to versions you trust.
      - run: pipx install semgrep==<pinned version>
      - run: python3 path/to/sec_scan.py --all --out security-scan.json --fail-on high
      - if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-scan
          path: security-scan.json
```

When the job finds something, fix or upgrade in a normal feature branch, and add a
rule to `.sdd/REVIEW.md` if the miss reveals a class of problem `/review` should catch
next time.
