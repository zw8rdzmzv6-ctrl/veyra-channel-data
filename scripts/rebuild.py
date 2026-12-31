#!/usr/bin/env python3
"""Rebuilds Veyra's channel data file: names.json (optional) and manifest.json.

    python3 -I scripts/rebuild.py [--channels <path to iptv-org channels.csv>] [--version yyyymmdd]

- logos.json: built by scripts/build-logos.py (run it first); listed in the manifest when present.
- lineups.json: built by scripts/build-lineup.py (run it first); checked here (whole numbers from 1
  to 9999, each once per lineup) and listed in the manifest when present.
- names.json: with --channels, rebuilt from iptv-org's database (data/channels.csv, CC0-1.0;
  https://github.com/iptv-org/database). Download channels.csv yourself first. Only the US,
  the UK, Canada, Australia, Ireland and New Zealand are kept: each channel's id, country, name
  and alternative names (closed channels too, since providers still carry their names).
  Without --channels, names.json is kept exactly as it is, its own version included, unless
  scripts/names-extra.json adds something it doesn't have yet.
- scripts/names-extra.json: names iptv-org lacks, edited by hand: {"i", "c", "n"} as in names.json.
  They are added after the entry's own names, or as an entry of their own.
- guides.json: edited by hand. This script checks it (https addresses, unique keys, known picks).
- manifest.json: always written: the schema, the version (today by default) and every file's
  size and SHA-256. Veyra uses a downloaded copy only when every file matches its manifest entry
  and its version is at least the version of the copy built into the app.

names.json's own version goes into every guide's match stamp, so new names make saved guides
match again; the manifest's version only says which copy is newer.
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import sys
from urllib.parse import urlparse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
COUNTRIES = {"US", "UK", "GB", "CA", "AU", "IE", "NZ"}
PICKS = {"country", "us-locals", "provider-names"}
SCHEMA = 1


def build_names(path, version):
    channels = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            country = (row.get("country") or "").strip().upper()
            if country not in COUNTRIES:
                continue
            names = [row["name"].strip()] + [a.strip() for a in (row.get("alt_names") or "").split(";")]
            seen, kept = set(), []
            for name in names:
                if name and name not in seen:
                    seen.add(name)
                    kept.append(name)
            if not kept or not row.get("id"):
                continue
            channels.append({"i": row["id"].strip(), "c": "UK" if country == "GB" else country, "n": kept})
    channels.sort(key=lambda c: c["i"].lower())
    return {
        "version": version,
        "source": "iptv-org/database data/channels.csv",
        "license": "CC0-1.0",
        "channels": channels,
    }


def add_extra(names):
    """Adds scripts/names-extra.json to the names. Whether anything was new."""
    with open(os.path.join(ROOT, "scripts", "names-extra.json"), encoding="utf-8") as fh:
        extra = json.load(fh)
    entries = {c["i"]: c for c in names["channels"]}
    changed = False
    for add in extra:
        entry = entries.get(add["i"])
        if entry is None:
            entry = entries[add["i"]] = {"i": add["i"], "c": add["c"], "n": []}
            names["channels"].append(entry)
        elif entry["c"] != add["c"]:
            sys.exit(f"names-extra.json: {add['i']} is a {entry['c']} channel in names.json, not {add['c']}")
        new = [n for n in add["n"] if n not in entry["n"]]
        entry["n"] += new
        changed = changed or bool(new)
    names["channels"].sort(key=lambda c: c["i"].lower())
    return changed


def check_guides(guides):
    keys = set()
    for guide in guides["guides"]:
        url = urlparse(guide["url"])
        if url.scheme != "https" or not url.netloc:
            sys.exit(f"guides.json: {guide['key']} must be an https address")
        if guide["key"].lower() in keys:
            sys.exit(f"guides.json: key {guide['key']} is listed twice")
        keys.add(guide["key"].lower())
        if guide["pick"] not in PICKS:
            sys.exit(f"guides.json: {guide['key']} has an unknown pick {guide['pick']}")
        if guide["pick"] == "country" and not guide.get("country"):
            sys.exit(f"guides.json: {guide['key']} picks by country but names none")


def check_lineups(lineups):
    for lineup in lineups["lineups"]:
        numbers = [slot["n"] for slot in lineup["slots"]]
        if any(not isinstance(n, int) or not 1 <= n <= 9999 for n in numbers):
            sys.exit(f"lineups.json: {lineup['key']} has a number that isn't a whole number from 1 to 9999")
        if len(numbers) != len(set(numbers)):
            sys.exit(f"lineups.json: {lineup['key']} lists a number twice")


def write_json(name, value):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as fh:
        json.dump(value, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channels")
    parser.add_argument("--version", type=int, default=int(datetime.date.today().strftime("%Y%m%d")))
    args = parser.parse_args()

    if args.channels:
        names = build_names(args.channels, args.version)
        add_extra(names)
        write_json("names.json", names)
    else:
        # Kept as it is, its own version included: that version is part of every guide's match
        # stamp, so changing it without new names would make every saved guide match again.
        with open(os.path.join(ROOT, "names.json"), encoding="utf-8") as fh:
            names = json.load(fh)
        if add_extra(names):
            names["version"] = args.version
            write_json("names.json", names)

    with open(os.path.join(ROOT, "guides.json"), encoding="utf-8") as fh:
        guides = json.load(fh)
    check_guides(guides)

    if os.path.exists(os.path.join(ROOT, "lineups.json")):
        with open(os.path.join(ROOT, "lineups.json"), encoding="utf-8") as fh:
            check_lineups(json.load(fh))

    files = {}
    # logos.json (scripts/build-logos.py) and lineups.json (scripts/build-lineup.py) are listed
    # when present; a Veyra built before them ignores a file it doesn't know.
    optional = [name for name in ("logos.json", "lineups.json") if os.path.exists(os.path.join(ROOT, name))]
    listed = ["guides.json", "names.json"] + optional
    for name in listed:
        with open(os.path.join(ROOT, name), "rb") as fh:
            data = fh.read()
        files[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    manifest = {"schema": SCHEMA, "version": args.version, "files": files}
    with open(os.path.join(ROOT, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(f"version {args.version}: {len(names['channels'])} names, {len(guides['guides'])} guides, files {', '.join(listed)}")


if __name__ == "__main__":
    main()
