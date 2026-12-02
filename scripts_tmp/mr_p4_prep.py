# -*- coding: utf-8 -*-
"""MR P4 prep: merge 4 duplicate person groups, exclude 29 trimmed persons,
build ordered P4 dispatch queue (196 net)."""
import json
import glob
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"

def load(p): return json.load(open(p, encoding="utf-8"))
def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

# ---------- 1. merges ----------
MERGES = [("MR-PERSON-000017", "MR-PERSON-000024"),
          ("MR-PERSON-000060", "MR-PERSON-000056"),
          ("MR-PERSON-000226", "MR-PERSON-000081"),
          ("MR-PERSON-000132", "MR-PERSON-000133")]
merge_log = []
for sec, pri in MERGES:
    refs_sec, refs_pri = defaultdict(list), defaultdict(list)
    for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
        if "_index" in fp: continue
        d = load(fp)
        oid = d["org_id"]
        for i, kp in enumerate(d.get("key_people", [])):
            pid = kp.get("person_id")
            if pid == sec: refs_sec[fp].append(i)
            if pid == pri: refs_pri[fp].append(i)
    # retarget sec -> pri
    for fp, idxs in refs_sec.items():
        d = load(fp)
        for i in idxs:
            kp = d["key_people"][i]
            kp["person_id"] = pri
        # if same org now has duplicate rows for pri, merge rows (keep first, absorb emptier)
        pri_rows = [j for j, kp in enumerate(d["key_people"]) if kp.get("person_id") == pri]
        if len(pri_rows) > 1:
            keep = max(pri_rows, key=lambda j: len(d["key_people"][j].get("description") or ""))
            others = [j for j in pri_rows if j != keep]
            merged_desc = "；".join(filter(None, [d["key_people"][j].get("description") for j in pri_rows]))
            d["key_people"][keep]["description"] = merged_desc or None
            for j in sorted(others, reverse=True):
                d["key_people"].pop(j)
        save(fp, d)
        merge_log.append(f"{oid}: {sec}->{pri} rows{idxs}")
    # registry status
reg = load(f"{BASE}/id_registry.json")
pr = reg.get("person_registry", [])
by_id = {r.get("person_id"): r for r in pr}
for sec, pri in MERGES:
    if sec in by_id:
        by_id[sec]["status"] = "merged"
        by_id[sec]["merged_into"] = pri
        by_id[sec]["name"] = by_id[sec].get("name", "")
print("MERGES:", len(merge_log))
for m in merge_log: print("  ", m)

# ---------- 2. trims ----------
TRIM = ["MR-PERSON-000207","MR-PERSON-000208","MR-PERSON-000008","MR-PERSON-000206",
        "MR-PERSON-000210","MR-PERSON-000223","MR-PERSON-000224","MR-PERSON-000217",
        "MR-PERSON-000213","MR-PERSON-000203","MR-PERSON-000204","MR-PERSON-000196",
        "MR-PERSON-000155","MR-PERSON-000168","MR-PERSON-000013","MR-PERSON-000189",
        "MR-PERSON-000128","MR-PERSON-000129","MR-PERSON-000142","MR-PERSON-000086",
        "MR-PERSON-000087","MR-PERSON-000082","MR-PERSON-000131","MR-PERSON-000146",
        "MR-PERSON-000144","MR-PERSON-000182","MR-PERSON-000185","MR-PERSON-000057",
        "MR-PERSON-000058"]
trimmed = []
for pid in TRIM:
    r = by_id.get(pid)
    if r:
        r["status"] = "excluded"
        r["excluded_reason"] = "P4 trim: dissolved entity / deceased / replaced (user-approved 2026-11-23)"
        trimmed.append(pid)
print("TRIMMED:", len(trimmed))
save(f"{BASE}/id_registry.json", reg)

# ---------- 3. rebuild name index is done by caller; here build P4 queue ----------
def imp_of(title):
    t = title or ""
    if re.search(r"总统|总理|议长|党主席|参谋长|央行行长", t): return 0
    if re.search(r"副部长|副主任|副总|副局长|副台长|副社长|副校长|副行长|副议长|副参谋长|副总监|成员|委员|财务主管|报告人|处长|负责人|联络", t): return 2
    return 1

# collect per-person meta from orgs (after merges)
meta = defaultdict(lambda: {"orgs": [], "titles": []})
for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if "_index" in fp: continue
    d = load(fp)
    cat = d["org_id"].split("-")[1]
    for kp in d.get("key_people", []):
        pid = kp.get("person_id")
        if not pid: continue
        m = meta[pid]
        if cat not in m["orgs"]: m["orgs"].append(cat)
        m["titles"].append(kp.get("title") or "")

queue = []
for r in pr:
    if r.get("status") not in (None, "listed"): continue
    pid = r.get("person_id")
    if pid not in meta: continue  # safety
    m = meta[pid]
    title = m["titles"][0] if m["titles"] else r.get("position") or ""
    # split name components from registry name (中文 (local/en))
    nm = r.get("name", "")
    zh = re.sub(r"\s*\(.*\)", "", nm).strip()
    inner = re.findall(r"\(([^)]*)\)", nm)
    en = next((x for x in inner if re.fullmatch(r"[A-Za-zÀ-ÿ'’\-\. ]{4,}", x.strip())), "")
    local = next((x for x in inner if not re.fullmatch(r"[A-Za-zÀ-ÿ'’\-\. ]{4,}", x.strip())), "")
    queue.append({"person_id": pid, "name_zh": zh, "name_en": en, "name_local": local,
                  "title": title, "cats": m["orgs"], "imp": imp_of(m["titles"][0] if m["titles"] else "")})
queue.sort(key=lambda x: (x["imp"], x["cats"][0] if x["cats"] else "ZZZ", x["person_id"]))
save(f"{BASE}/_p4_queue.json", queue)

# archive P3 progress, write P4 progress
p3 = load(f"{BASE}/_phase_progress.json")
save(f"{BASE}/_phase_progress_p3.json", p3)
p4 = {"phase": "P4_person_enrichment", "started_at": "2026-11-23T00:00:00",
      "last_updated": "2026-11-23T00:00:00", "mode": "rolling_concurrency_4",
      "completed": [], "remaining": [q["person_id"] for q in queue],
      "current": [], "failed": [], "excluded": trimmed,
      "merged": {s: p for s, p in MERGES},
      "p5_pending_decisions": p3.get("p5_pending_decisions", [])}
save(f"{BASE}/_phase_progress.json", p4)

from collections import Counter
imps = Counter(q["imp"] for q in queue)
print(f"P4 queue: {len(queue)} persons | imp(0=high,1=med,2=low): {dict(imps)}")
print("first 8:", [(q['person_id'], q['title'][:18]) for q in queue[:8]])
