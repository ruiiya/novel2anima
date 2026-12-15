#!/usr/bin/env python3
"""Audit album prompts against the concept catalog rules.

Checks each prompt's tag block against canonical concept terms and the
REVIEWED/VERIFIED concept_rules (REQUIRES, REQUIRES_ANY, CONFLICTS,
mutex_group, actor_min/max, requires_penis). Prints JSON issues per shot.

Usage: python database/src/n2a_concept_audit.py sources/<album> [--fix-report]
Exit code 1 when any ERROR-severity issue is found.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2m_db import DEFAULT_DB  # noqa: E402

SUBJECTS = {"1girl", "1boy", "2girls", "2boys", "3girls", "1other",
            "multiple girls", "multiple boys"}
IGNORE = {"masterpiece", "best quality", "good quality", "normal quality",
          "highres", "absurdres", "score_1", "score_2", "score_3", "score_4",
          "score_5", "score_6", "score_7", "score_8", "score_9",
          "safe", "sensitive", "nsfw", "explicit"}


def load_rules(db: Path):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    canon = {}
    for row in con.execute("""SELECT c.id, c.key, c.category, ct.term
                              FROM concept_terms ct JOIN concepts c ON c.id = ct.concept_id
                              WHERE ct.term_kind = 'CANONICAL'"""):
        canon.setdefault(row["term"].lower(), []).append((row["id"], row["key"]))
    concepts = {r["id"]: dict(r) for r in con.execute("SELECT * FROM concepts")}
    key_by_id = {r["id"]: r["key"] for r in con.execute("SELECT id, key FROM concepts")}
    rules = {}
    for row in con.execute("""SELECT * FROM concept_rules
                              WHERE review IN ('REVIEWED', 'VERIFIED')"""):
        key = key_by_id.get(row["concept_id"])
        if key:
            rules.setdefault(key, []).append(dict(row))
    con.close()
    return canon, concepts, rules


def audit(prompt_text: str, canon, concepts, rules):
    lines = prompt_text.strip().splitlines()
    tags = [t.strip().lower() for t in lines[0].split(",") if t.strip()]
    tagset = set(tags)
    ids = {}
    for tag in tags:
        for cid, key in canon.get(tag, []):
            ids[cid] = key
    issues = []
    keys = set(ids.values())
    for key in keys:
        for rule in rules.get(key, []):
            rel = rule["relation"]
            target = rule["target_ref"].lower()
            if rule["target_kind"] == "TAG":
                present = target in tagset
            else:
                present = target.replace("concept:", "") in keys
            if rel == "CONFLICTS" and present:
                issues.append({"rule": "CONFLICT", "concept": key, "target": target,
                               "severity": rule["severity"]})
            elif rel in ("REQUIRES", "REQUIRES_ANY") and not present:
                issues.append({"rule": "MISSING", "concept": key, "target": target,
                               "severity": rule["severity"]})
    groups = {}
    for cid, key in ids.items():
        group = concepts[cid].get("mutex_group")
        if group:
            groups.setdefault(group, []).append(key)
    for group, members in groups.items():
        if len(members) > 1:
            issues.append({"rule": "MUTEX", "concept": group, "target": members,
                           "severity": "ERROR"})
    if "crowd" in tagset and "solo focus" not in tagset:
        issues.append({"rule": "CROWD_WITHOUT_SOLO_FOCUS", "concept": "crowd",
                       "target": "solo focus", "severity": "ERROR"})
    if "crowd" in tagset and "solo" in tagset:
        issues.append({"rule": "CROWD_WITH_SOLO", "concept": "crowd",
                       "target": "solo", "severity": "ERROR"})
    count = len(tagset & SUBJECTS)
    for cid, key in ids.items():
        concept = concepts[cid]
        if concept.get("requires_penis"):
            issues.append({"rule": "NEEDS_PENIS", "concept": key,
                           "target": "penis", "severity": "ERROR"})
        amin, amax = concept.get("actor_min"), concept.get("actor_max")
        if amin and count and count < amin:
            issues.append({"rule": "ACTOR_MIN", "concept": key, "target": amin,
                           "severity": "ERROR"})
        if amax and count and count > amax:
            issues.append({"rule": "ACTOR_MAX", "concept": key, "target": amax,
                           "severity": "ERROR"})
    return tags, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("album", help="sources/<album> directory")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args(argv)
    album_dir = Path(args.album)
    album = json.loads((album_dir / "album.json").read_text(encoding="utf-8"))
    shots_dir = album_dir / "shots"
    canon, concepts, rules = load_rules(args.db)
    report, errors = {}, 0
    for path in sorted(shots_dir.glob("S*.prompt.txt")):
        key = path.name.split(".")[0]
        tags, issues = audit(path.read_text(encoding="utf-8"), canon, concepts, rules)
        if issues:
            report[key] = issues
            errors += sum(1 for i in issues if i["severity"] == "ERROR")
    print(json.dumps({"status": "PASS" if not report else "ISSUES",
                      "shots": len(list(shots_dir.glob("S*.prompt.txt"))),
                      "issues": report, "errors": errors}, ensure_ascii=False, indent=1))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
