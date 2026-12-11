#!/usr/bin/env python3
"""Check the health of every GitHub repository linked from README.md.

Usage: GITHUB_TOKEN=... python3 scripts/check_health.py README.md [--max-age-days 365]

Flags repositories that are archived, missing, renamed/moved, or have had no
push within --max-age-days (CONTRIBUTING.md asks for activity in the last
12 months). Prints a Markdown report and exits 1 if anything was flagged.
Non-repository GitHub links (organizations, topics) are skipped.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

LINK = re.compile(r"\]\((https://github\.com/([^/)\s#?]+)/([^/)\s#?]+)[^)\s]*)\)")
SKIP_OWNERS = {"orgs", "topics", "sponsors", "marketplace", "features", "collections"}

ap = argparse.ArgumentParser()
ap.add_argument("readme")
ap.add_argument("--max-age-days", type=int, default=365)
args = ap.parse_args()

token = os.environ.get("GITHUB_TOKEN")
headers = {"Accept": "application/vnd.github+json", "User-Agent": "awesome-list-health-check"}
if token:
    headers["Authorization"] = f"Bearer {token}"


def get_repo(owner, repo):
    req = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as err:
        return err.code, None


repos = {}
for lineno, line in enumerate(open(args.readme, encoding="utf-8"), 1):
    for url, owner, repo in LINK.findall(line):
        if owner.lower() in SKIP_OWNERS:
            continue
        repo = repo.removesuffix(".git")
        repos.setdefault((owner, repo), (lineno, url))

now = datetime.now(timezone.utc)
findings = []
for (owner, repo), (lineno, url) in sorted(repos.items(), key=lambda kv: kv[1][0]):
    status, data = get_repo(owner, repo)
    where = f"L{lineno} [{owner}/{repo}]({url})"
    if status == 404:
        findings.append(f"- {where}: **not found** (deleted or private)")
        continue
    if data is None:
        findings.append(f"- {where}: could not check (HTTP {status})")
        continue
    if data.get("archived"):
        findings.append(f"- {where}: **archived**")
    full_name = data.get("full_name", "")
    if full_name.lower() != f"{owner}/{repo}".lower():
        findings.append(f"- {where}: moved to `{full_name}`, so update the link")
    pushed = data.get("pushed_at")
    if pushed:
        age = (now - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days
        if age > args.max_age_days:
            findings.append(f"- {where}: no activity for {age} days (last push {pushed[:10]})")

print(f"Checked {len(repos)} GitHub repositories.\n")
print("\n".join(findings) if findings else "No problems found.")
sys.exit(1 if findings else 0)
