# -*- coding: utf-8 -*-
"""MR P2 audit: cross-file consistency + integrity check for P1/P2 outputs."""
import json
import glob
import os
import re
import sys
import difflib

sys.stdout.reconfigure(encoding="utf-8")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"

issues = []
warns = []

# --- 1. target list integrity ---
raw = open(f"{BASE}/_target_orgs.json", encoding="utf-8").read()
targets = json.loads(raw)["organizations"]
print(f"[1] target list: {len(targets)} orgs")

seen_draft, seen_qid, names = {}, {}, []
for i, t in enumerate(targets):
    name = t.get("name_en") or t.get("name") or "?"
    names.append(name)
    key = t.get("draft_id") or t.get("org_id") or f"idx{i}"
    if key in seen_draft:
        issues.append(f"target dup draft_id: {key} ({seen_draft[key]} vs {name})")
    seen_draft[key] = name
    qid = t.get("qid") or t.get("wikidata_qid")
    if qid:
        if qid in seen_qid:
            issues.append(f"target dup QID: {qid} -> '{seen_qid[qid]}' vs '{name}'")
        seen_qid[qid] = name
# near-duplicate names (fuzzy)
for a in range(len(names)):
    for b in range(a + 1, len(names)):
        r = difflib.SequenceMatcher(None, names[a].lower(), names[b].lower()).ratio()
        if r >= 0.72:
            warns.append(f"target near-dup name ({r:.2f}): '{names[a]}' vs '{names[b]}'")

# --- 2. registry <-> orgs/ files <-> targets ---
reg = json.load(open(f"{BASE}/id_registry.json", encoding="utf-8"))
reg_ids = {r.get("org_id"): r for r in reg.get("registry", []) if r.get("org_id")}
person_reg = {r.get("person_id"): r for r in reg.get("person_registry", []) if r.get("person_id")}
org_files = sorted(glob.glob(f"{BASE}/orgs/*.json"))
print(f"[2] registry orgs: {len(reg_ids)} | person_registry: {len(person_reg)} | orgs/ files: {len(org_files)}")

name_to_target = {}
for t in targets:
    n = (t.get("name_en") or t.get("name") or "").lower()
    name_to_target[n] = t

cat_mismatch, missing_in_reg = [], []
profile_ids = {}
persons_in_profiles = {}
for f in org_files:
    d = json.load(open(f, encoding="utf-8"))
    oid = d.get("org_id", os.path.basename(f)[:-5])
    profile_ids[oid] = d
    if oid not in reg_ids:
        missing_in_reg.append(oid)
    t = name_to_target.get((d.get("basic_info", {}).get("name_en") or "").lower())
    if t:
        tc = t.get("category")
        pc = d.get("basic_info", {}).get("org_type") or d.get("industries")
        if tc and d.get("basic_info", {}).get("org_type") and tc != d["basic_info"]["org_type"]:
            cat_mismatch.append(f"{oid}: target={tc} profile={d['basic_info']['org_type']}")
    for kp in d.get("key_people", []):
        pid = kp.get("person_id")
        if pid:
            persons_in_profiles.setdefault(pid, []).append((oid, kp.get("name")))

print(f"[2] profiles missing from registry: {len(missing_in_reg)} {missing_in_reg[:5]}")
print(f"[2] category mismatches target vs profile: {len(cat_mismatch)} {cat_mismatch[:5]}")

# --- 3. cache completeness: every QID org must have cache ---
no_qid_orgs = []
for oid, d in profile_ids.items():
    qid = d.get("basic_info", {}).get("wikidata_qid") or d.get("basic_info", {}).get("qid")
    if not qid:
        # find in targets by name
        t = name_to_target.get((d.get("basic_info", {}).get("name_en") or "").lower(), {})
        qid = t.get("qid") or t.get("wikidata_qid")
    if qid:
        cf = f"{BASE}/_cache/{qid}.json"
        if not os.path.exists(cf):
            issues.append(f"MISSING cache for {oid} QID={qid}")
        else:
            c = json.load(open(cf, encoding="utf-8"))
            if not c.get("wikidata"):
                warns.append(f"cache {qid} ({oid}): no wikidata section")
    else:
        no_qid_orgs.append((oid, d.get("basic_info", {}).get("name_en")))
print(f"[3] orgs with QID missing cache: {len([i for i in issues if 'MISSING cache' in i])}")
print(f"[3] no-QID orgs (L3, minimal skeleton): {len(no_qid_orgs)}")
for oid, n in no_qid_orgs:
    print(f"      {oid}: {n}")

# --- 4. skeleton quality: phase, key_people, source_unavailable, name formats ---
empty_bp = []
kp_issues = []
bad_phase = []
for oid, d in profile_ids.items():
    cm = d.get("collection_meta", {})
    if cm.get("phase") != "phase2_skeleton":
        bad_phase.append(f"{oid}: phase={cm.get('phase')}")
    bp = d.get("basic_info", {})
    if not bp.get("name_en") and not bp.get("name_original"):
        empty_bp.append(oid)
    for kp in d.get("key_people", []):
        pid = kp.get("person_id")
        nm = kp.get("name", "")
        if pid and pid not in person_reg:
            kp_issues.append(f"{oid}: key_people '{nm}' person_id={pid} NOT in person_registry")
        # local-language-before-chinese check for CJK datasets only; MR uses latin/arabic -> check name has no empty ''
        if nm == "":
            kp_issues.append(f"{oid}: key_people with empty name")
print(f"[4] bad phase: {len(bad_phase)} | empty basic_info: {len(empty_bp)} | key_people issues: {len(kp_issues)}")
for s in kp_issues[:8]:
    print(f"      {s}")

# person_registry orphan check
orphan_persons = [pid for pid in person_reg if pid not in persons_in_profiles]
print(f"[4] person_registry entries not referenced by any org key_people: {len(orphan_persons)} {orphan_persons[:5]}")

# --- 5. sample skeleton-vs-cache content comparison (5 representative orgs) ---
SAMPLES = ["MR-GOV-001", "MR-SOE-001", "MR-FIN-001", "MR-ACAD-001", "MR-PARTY-001"]
print(f"[5] skeleton vs cache spot check:")
for oid in SAMPLES:
    d = profile_ids.get(oid)
    if not d:
        print(f"      {oid}: PROFILE MISSING")
        continue
    bp = d.get("basic_info", {})
    qid = bp.get("wikidata_qid") or bp.get("qid")
    t = name_to_target.get((bp.get("name_en") or "").lower(), {})
    qid = qid or t.get("qid") or t.get("wikidata_qid")
    if not qid:
        print(f"      {oid}: no QID, skip cache compare")
        continue
    c = json.load(open(f"{BASE}/_cache/{qid}.json", encoding="utf-8"))
    wd = c.get("wikidata", {})
    wd_desc = wd.get("description_en") or wd.get("description") or ""
    prof_desc = bp.get("description") or ""
    match = "desc-mismatch" if (wd_desc and prof_desc and wd_desc[:40].lower() not in prof_desc.lower()) else "desc-ok"
    wiki_ok = bool(c.get("wikipedia"))
    kp_src = len(d.get("key_people", []))
    print(f"      {oid} QID={qid}: cache_wd_desc='{wd_desc[:50]}' match={match} wiki_ok={wiki_ok} kp={kp_src}")

print()
print("=" * 30, "ISSUES:", len(issues), "| WARNINGS:", len(warns), "=" * 30)
for s in issues:
    print("  [ISSUE]", s)
for s in warns[:15]:
    print("  [WARN]", s)
if len(warns) > 15:
    print(f"  ... +{len(warns)-15} more warnings")
