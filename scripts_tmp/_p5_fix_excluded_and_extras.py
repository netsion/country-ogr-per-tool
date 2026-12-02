# -*- coding: utf-8 -*-
"""P5 修复二：1) 被裁剪（excluded）人物在 org key_people 的 person_id 置 null（保留姓名职务描述）；
2) 剥离人物档案中 schema 外字段（org_id_note/political_party_note/source_note），内容迁入 notes/description。"""
import json
import glob
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"


def load(p):
    return json.load(open(p, encoding="utf-8"))


def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


reg = load(f"{BASE}/id_registry.json")
excluded = {r.get("person_id") for r in reg.get("person_registry", []) if r.get("status") == "excluded"}
merged = {r.get("person_id"): r.get("merged_into") for r in reg.get("person_registry", []) if r.get("status") == "merged"}
print("excluded:", len(excluded), "| merged:", len(merged))

# 1) org key_people: excluded persons -> person_id = null
n_null = 0
for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = load(fp)
    changed = False
    for kp in d.get("key_people", []):
        pid = kp.get("person_id")
        if pid in excluded:
            kp["person_id"] = None
            n_null += 1
            changed = True
    if changed:
        save(fp, d)
print("key_people person_id nulled (excluded):", n_null)

# 2) person profiles: strip extra fields, move content
ALLOWED_TOP = {
    "person_id", "name", "name_zh", "name_en", "aliases", "gender", "nationality",
    "birth_date", "birth_place", "biography_summary", "current_positions",
    "work_experience", "education", "political_stances", "person_relationships",
    "major_achievements", "public_activities", "training_programs", "works",
    "languages", "honors", "social_accounts", "family_members", "contacts",
    "collection_meta", "profile",
    "spouse_note", "children_note", "family_note", "education_note", "birth_date_note",
    "birth_place_note", "position_note", "work_note", "identity_note", "name_note",
    "name_spelling_note", "aliases_note", "social_accounts_note", "nationality_note",
}
WE_FIELDS = {"start_date", "end_date", "organization", "org_id", "position"}
PR_FIELDS = {"person_id", "person_name", "relationship_type", "description"}

n_profiles = 0
for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = load(fp)
    changed = False
    cm = d.setdefault("collection_meta", {})
    notes = cm.get("notes") or ""

    # top-level extras
    for k in list(d.keys()):
        if k not in ALLOWED_TOP:
            v = d.pop(k)
            notes += f"；[P5] {k}: {v}"
            changed = True

    # work_experience extras (org_id_note 等)
    for we in d.get("work_experience", []):
        extras = {k: v for k, v in we.items() if k not in WE_FIELDS}
        if extras:
            for k, v in extras.items():
                we.pop(k)
                notes += f"；[P5] work_experience({we.get('organization', '')}) {k}: {v}"
            changed = True

    # person_relationships extras (source_note 等)
    for pr in d.get("person_relationships", []):
        extras = {k: v for k, v in pr.items() if k not in PR_FIELDS}
        if extras:
            desc = pr.get("description") or ""
            add = "；".join(f"{k}: {v}" for k, v in extras.items())
            pr["description"] = (desc + "；" + add).strip("；") if desc else add
            for k in extras:
                pr.pop(k)
            changed = True

    if changed:
        cm["notes"] = notes
        save(fp, d)
        n_profiles += 1

print("person profiles cleaned:", n_profiles)
