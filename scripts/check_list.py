#!/usr/bin/env python3
"""Structural checks for an awesome-list README.

Usage: python3 scripts/check_list.py README.md [--exempt "Section"]

Reports:
  - sections whose entries are not in case-insensitive alphabetical order
  - entries that don't match `- [Name](url) - Description ending with a period.`
  - entries separated from their list by a blank line (stray lines above a heading)
  - duplicate entry names or URLs across the whole file
  - links with tracking or referral parameters (utm_*, ref=)
Exit code 0 if clean, 1 otherwise. "Contents" and "Official Resources" (curated order)
are always exempt from the ordering check.
"""
import argparse
import re
from urllib.parse import parse_qs, urlparse
import sys
from collections import defaultdict

ENTRY = re.compile(r"^\s*[-*] \[([^\]]+)\]\(([^)\s]+)\)")
FULL = re.compile(r"^\s*[-*] \[[^\]]+\]\([^)\s]+\) [-–—] [A-Z0-9.`\"'(\[].*[.!?]\)?$")

ap = argparse.ArgumentParser()
ap.add_argument("readme")
ap.add_argument("--exempt", action="append", default=[], help="section title to skip ordering check")
ap.add_argument("--level", type=int, default=2, help="heading level that defines sections (default ##)")
args = ap.parse_args()

exempt = {s.lower() for s in args.exempt} | {"contents", "table of contents", "official resources"}
head = "#" * args.level + " "
lines = open(args.readme, encoding="utf-8").read().splitlines()

problems = []
sec, items = None, defaultdict(list)
names, urls = defaultdict(list), defaultdict(list)
for i, line in enumerate(lines, 1):
    if line.startswith(head):
        sec = line[len(head):].strip()
        continue
    m = ENTRY.match(line)
    if not m or sec is None or sec.lower() in ("contents", "table of contents"):
        continue
    name, url = m.groups()
    if sec.lower() not in exempt and not line.startswith((" ", "\t")):  # ordering: top-level only
        items[sec].append(name)
    names[name.lower()].append(i)
    urls[url.rstrip("/").lower()].append(i)
    query = parse_qs(urlparse(url).query)
    if any(k.lower().startswith("utm_") or k.lower() in ("ref", "referrer", "aff", "affiliate") for k in query):
        problems.append(f"L{i} tracking/referral parameters in link: {url}")
    if not FULL.match(line):
        problems.append(f"L{i} format: {line[:120]}")
    prev = lines[i - 2] if i >= 2 else ""
    nxt = lines[i] if i < len(lines) else ""
    if prev.strip() == "" and nxt.startswith("#"):
        problems.append(f"L{i} stray entry between blank line and heading: {name}")

for s, v in items.items():
    if v != sorted(v, key=str.lower):
        bad = next(k for k in range(len(v) - 1) if v[k].lower() > v[k + 1].lower())
        problems.append(f"unsorted section '{s}': '{v[bad]}' before '{v[bad + 1]}'")
for n, where in names.items():
    if len(where) > 1:
        problems.append(f"duplicate name '{n}' at lines {where}")
for u, where in urls.items():
    if len(where) > 1:
        problems.append(f"duplicate url '{u}' at lines {where}")

print("\n".join(problems) if problems else "OK")
sys.exit(1 if problems else 0)
