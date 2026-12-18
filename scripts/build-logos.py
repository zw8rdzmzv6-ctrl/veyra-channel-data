#!/usr/bin/env python3
"""Builds logos.json: where each channel logo lives in two GitHub logo collections, at a pinned commit.

    python3 -I scripts/build-logos.py [--tv-logos <commit>] [--k-yzu <commit>] [--trees <folder>]

Only file names are listed, never images: Veyra downloads each logo from the collection itself,
at the pinned commit, when a channel needs it (DECISIONS.md 106 in the Veyra repository).

- tv-logo/tv-logos (https://github.com/tv-logo/tv-logos): country folders. Left out: misc/,
  files marked "obsolete", and a horizontal "-hz-" copy when the regular one exists.
- K-yzu/Logos (https://github.com/K-yzu/Logos): the TV folders of the US, US2, the UK, France,
  Canada, Australia and New Zealand, and their station groups (ABC, CBS, CW, Telemundo,
  Univision, DAZN). Left out: radio, streaming services, sports teams, flags, animated GIFs.

Without a commit, each collection's newest commit is used (and printed). The file lists come
from GitHub's API (no login needed; set GITHUB_TOKEN to raise the hourly limit), or with
--trees from saved answers named tree-tv-logos.json and tree-k-yzu.json.

Each file gets: its name (from the file name: tv-logos' "abc-7-kabc-us.png" reads "abc 7 kabc";
K-yzu's "ABC 7 - KABC.png" reads "ABC 7 - KABC", found by its call sign), its country (tv-logos' last part,
K-yzu's folder; world and international folders have none) and, for local stations, its call
signs. Veyra reads the names with its own name rules, so matching stays in the app.

Then run scripts/rebuild.py to write the manifest.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
COLLECTIONS = [
    {"key": "tv-logos", "repo": "tv-logo/tv-logos", "width": 512},
    {"key": "k-yzu", "repo": "K-yzu/Logos", "width": 190},
]
# tv-logos file name endings that are regions, not countries.
REGION_SUFFIXES = {"lam", "lat", "int", "eu", "afr", "asi", "mea", "car"}
TV_LEFT_OUT = {"obsolete"}
KY_FOLDERS = {"TV:US": "US", "TV:US2": "US", "TV:UK": "UK", "TV:FR": "FR", "TV:CA": "CA", "TV:AU": "AU", "TV:NZ": "NZ"}
KY_STATION_GROUPS = {"ABC", "CBS", "CW", "Telemundo", "Univision", "DAZN"}
CALL = re.compile(r"^[KW][A-Z]{2,3}$")
# Upper-case words that look like call signs but aren't (Veyra's EPGCallSign.notCallSigns).
NOT_CALL_SIGNS = {
    "WEST", "WILD", "KIDS", "KING", "WAVE", "WIND", "WORK", "WALK", "WIDE", "WINE", "WOLF", "WOOD", "WORD",
    "KICK", "KILL", "WHAT", "WHEN", "WITH", "WAY", "WAR", "WEB", "WIN", "WOW", "KIX", "WWE", "WNBA", "WPT",
    "WFN", "WEEK", "WISH", "WARS", "WOMEN", "WORLD", "KBS", "KTV", "WBTV", "KISS", "WOR", "WTA", "WPL",
    "WSL", "WRC", "WBA", "WBC", "WBO", "WCW", "WEC", "KCL", "WNET",
}


def call_signs(words):
    return sorted({w.upper() for w in words if CALL.match(w.upper()) and w.upper() not in NOT_CALL_SIGNS})


def api(path):
    request = urllib.request.Request("https://api.github.com/" + path, headers={"Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(request, timeout=60) as answer:
        return json.load(answer)


def tree(repo, commit, saved):
    if saved:
        return json.load(open(saved))
    if not commit:
        commit = api(f"repos/{repo}/commits/HEAD")["sha"]
    return api(f"repos/{repo}/git/trees/{commit}?recursive=1")


def tv_logos(entries):
    regular, horizontal = {}, {}
    for item in entries:
        path = item["path"]
        if item["type"] != "blob" or not path.endswith(".png") or not path.startswith("countries/"):
            continue
        folder, file = path.rsplit("/", 1)
        parts = file[:-4].split("-")
        if len(parts) < 2 or parts[-1] in TV_LEFT_OUT:
            continue
        suffix = parts[-1]
        country = None
        if len(suffix) <= 3:
            parts = parts[:-1]
            country = None if suffix in REGION_SUFFIXES else ("UK" if suffix == "uk" else suffix.upper())
        is_hz = "hz" in parts
        parts = [w for w in parts if w != "hz"]
        name = " ".join(parts)
        entry = {"folder": folder, "file": file, "country": country, "names": [name]}
        if "/us-local/" in path:
            signs = call_signs(parts)
            if signs:
                entry["calls"] = signs
        if is_hz:
            entry["horizontal"] = True
        (horizontal if is_hz else regular)[(country, name)] = entry
    return list(regular.values()) + [e for key, e in horizontal.items() if key not in regular]


def k_yzu(entries):
    out = []
    for item in entries:
        path = item["path"]
        if item["type"] != "blob" or not path.endswith(".png"):
            continue
        segments = path.split("/")
        if segments[0] not in KY_FOLDERS or len(segments) > 3 or (len(segments) == 3 and segments[1] not in KY_STATION_GROUPS):
            continue
        folder, file = path.rsplit("/", 1)
        base = file[:-4]
        country = KY_FOLDERS[segments[0]]
        names, signs = [base], []
        station = re.match(r"^(.*?)\s+-\s+([KW][A-Z]{2,3})(?:[- ].*)?$", base)
        if station and station.group(2) not in NOT_CALL_SIGNS:
            # A station is found by its call sign (or its whole file name), never by the short
            # part: "ABC 7" is a different station in each city, and "ABC" is the network.
            signs = [station.group(2)]
        elif country in ("US", "CA"):
            # "KCOP.png", "WMUR-TV.png", "WBTS-CD.png": a station filed under its call sign.
            head = re.split(r"[-\s]", base)[0]
            if base == head or re.match(r"^[KW][A-Z]{2,3}-(TV|DT|LD|CD)$", base):
                signs = call_signs([head])
        entry = {"folder": folder, "file": file, "country": country, "names": names}
        if signs:
            entry["calls"] = signs
        out.append(entry)
    return out


def grouped(collection_index, entries):
    groups = {}
    for e in entries:
        key = (e["folder"], e["country"])
        group = groups.setdefault(key, {"r": collection_index, "d": e["folder"], **({"c": e["country"]} if e["country"] else {}), "f": []})
        stem = e["file"][:-4]
        item = {"f": e["file"]}
        names = e["names"]
        if names != [stem]:
            item["n"] = names[0] if len(names) == 1 else names
        if e.get("calls"):
            item["s"] = e["calls"]
        if e.get("horizontal"):
            item["h"] = 1
        group["f"].append(item["f"] if len(item) == 1 else item)
    for group in groups.values():
        group["f"].sort(key=lambda x: x if isinstance(x, str) else x["f"])
    return sorted(groups.values(), key=lambda g: (g["r"], g["d"], g.get("c", "")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tv-logos")
    parser.add_argument("--k-yzu")
    parser.add_argument("--trees")
    args = parser.parse_args()
    saved = lambda name: os.path.join(args.trees, name) if args.trees else None
    t = tree("tv-logo/tv-logos", args.tv_logos, saved("tree-tv-logos.json"))
    k = tree("K-yzu/Logos", args.k_yzu, saved("tree-k-yzu.json"))
    for answer, name in ((t, "tv-logos"), (k, "K-yzu")):
        if answer.get("truncated"):
            sys.exit(f"{name}: GitHub cut the file list short; nothing written")
    collections = [dict(c) for c in COLLECTIONS]
    collections[0]["commit"], collections[1]["commit"] = t["sha"], k["sha"]
    groups = grouped(0, tv_logos(t["tree"])) + grouped(1, k_yzu(k["tree"]))
    logos = {
        "source": "file names only, from tv-logo/tv-logos and K-yzu/Logos at the commits below; the logos belong to their owners",
        "collections": collections,
        "groups": groups,
    }
    with open(os.path.join(ROOT, "logos.json"), "w", encoding="utf-8") as fh:
        json.dump(logos, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    files = sum(len(g["f"]) for g in groups)
    print(f"logos.json: {files} logos in {len(groups)} folders; tv-logos {t['sha'][:7]}, K-yzu {k['sha'][:7]}")


if __name__ == "__main__":
    main()
