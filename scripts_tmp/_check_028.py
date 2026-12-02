# -*- coding: utf-8 -*-
"""检查 000028 与 000222 的合并条件：档案存在性、注册表、引用、索引。"""
import json
import glob
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"

print("000028 profile exists:", os.path.exists(f"{BASE}/persons/MR-PERSON-000028.json"))
print("000222 profile exists:", os.path.exists(f"{BASE}/persons/MR-PERSON-000222.json"))

reg = json.load(open(f"{BASE}/id_registry.json", encoding="utf-8"))
for r in reg.get("person_registry", []):
    if r.get("person_id") in ("MR-PERSON-000028", "MR-PERSON-000222"):
        print("REG:", json.dumps(r, ensure_ascii=False))

refs = []
for fp in sorted(glob.glob(f"{BASE}/persons/*.json")) + sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if "_index" in fp:
        continue
    txt = open(fp, encoding="utf-8").read()
    if "MR-PERSON-000028" in txt:
        refs.append(fp)
        norm = fp.replace("\\", "/")
        d = json.load(open(fp, encoding="utf-8"))
        if "/orgs/" in norm:
            for kp in d.get("key_people", []):
                if kp.get("person_id") == "MR-PERSON-000028":
                    print("ORG-REF:", d["org_id"], "|", kp.get("name"), "|", kp.get("title"))
        else:
            for r in d.get("person_relationships", []):
                if r.get("person_id") == "MR-PERSON-000028":
                    print("P-REF:", d.get("person_id"), "|", r.get("person_name"), "|", r.get("relationship_type"))
print("total ref files:", len(refs))

idx = json.load(open(f"{BASE}/_name_index.json", encoding="utf-8"))
for k, v in idx.items():
    if v == "MR-PERSON-000028":
        print("IDX:", k)
