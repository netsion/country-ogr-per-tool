# -*- coding: utf-8 -*-
"""P5: 补齐 org aliases——把人物/组织档案中引用 org_id 时的历史显示名补进目标组织
basic_info.aliases，消除 cross-ref 的 ID target name mismatch（保留历史表述不改动）。
"""
import json
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"


def load(p):
    return json.load(open(p, encoding="utf-8"))


def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


# 1. build org name sets
org_name_map = {}
org_files = {}
for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = load(fp)
    oid = d.get("org_id")
    org_files[oid] = fp
    bi = d.get("basic_info") or {}
    names = [bi.get("name_zh"), bi.get("name_en"), bi.get("name_original")] + (bi.get("aliases") or [])
    org_name_map[oid] = {v for v in names if isinstance(v, str) and v.strip()}

# 2. scan person work_experience + org key_people/related_entities for referenced names
missing = {}  # oid -> set of missing display names

def check_ref(oid, display):
    if oid and oid in org_files:
        if display and display.strip() and display.strip() not in org_name_map[oid]:
            missing.setdefault(oid, set()).add(display.strip())

for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = load(fp)
    for we in d.get("work_experience", []):
        check_ref(we.get("org_id"), we.get("organization"))
    for rel in d.get("related_entities", []) or []:
        check_ref(rel.get("org_id"), rel.get("org_name"))

for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = load(fp)
    for rl in d.get("related_entities", []) or []:
        check_ref(rl.get("org_id"), rl.get("org_name"))

# 3. apply: append missing names to basic_info.aliases
added = []
for oid, names in sorted(missing.items()):
    fp = org_files[oid]
    d = load(fp)
    bi = d.setdefault("basic_info", {})
    als = bi.get("aliases")
    if als is None:
        als = []
    if not isinstance(als, list):
        als = [als]
    for nm in sorted(names):
        if nm not in als:
            als.append(nm)
            added.append((oid, nm))
    bi["aliases"] = als
    save(fp, d)

print("orgs updated:", len(missing), "| aliases added:", len(added))
for oid, nm in added:
    print(f"  {oid} += {nm}")
