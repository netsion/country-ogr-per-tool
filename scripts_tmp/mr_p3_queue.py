# -*- coding: utf-8 -*-
"""Build P3 dispatch queue (priority-ordered) + _phase_progress.json."""
import json
import glob
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"

# priority order: P0 power core -> P1 economic lifeline -> P2 rest by category
P0 = ["MR-GOV-001", "MR-GOV-002", "MR-GOV-003", "MR-GOV-004",
      "MR-GOV-006", "MR-GOV-005", "MR-GOV-008", "MR-GOV-011",
      "MR-GOV-029", "MR-MIL-001"]
P1 = ["MR-SOE-001", "MR-SOE-002", "MR-SOE-003",
      "MR-FIN-001", "MR-FIN-002",
      "MR-CORP-001", "MR-CORP-002",
      "MR-GOV-022", "MR-GOV-031", "MR-GOV-025", "MR-GOV-024",
      "MR-GOV-020", "MR-GOV-014",
      "MR-SOE-005", "MR-FIN-003", "MR-FIN-005", "MR-FIN-004", "MR-FIN-006",
      "MR-SOE-004"]
CAT_ORDER = ["GOV", "SOE", "CORP", "FIN", "NGO", "ACAD", "MEDIA", "PARTY", "MIL", "INTL"]

targets = json.load(open(f"{BASE}/_target_orgs.json", encoding="utf-8"))["organizations"]
tgt_web = {}
tgt_local = {}
for t in targets:
    n = (t.get("name") or "").lower()
    tgt_web[n] = t.get("website") or None
    tgt_local[n] = t.get("aliases") or None

queue = []
seen = set()
for oid in P0 + P1:
    fp = f"{BASE}/orgs/{oid}.json"
    d = json.load(open(fp, encoding="utf-8"))
    bp = d["basic_info"]
    queue.append({"org_id": oid,
                  "name_en": bp.get("name_en") or "",
                  "name_zh": bp.get("name_zh") or "",
                  "name_local": bp.get("name_original") or "",
                  "website": bp.get("website") or tgt_web.get((bp.get("name_en") or "").lower()) or "",
                  "category": d.get("basic_info", {}).get("org_type") or oid.split("-")[1]})
    seen.add(oid)

rest = []
for f in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    oid = os.path.basename(f)[:-5]
    if oid in seen:
        continue
    d = json.load(open(f, encoding="utf-8"))
    bp = d["basic_info"]
    rest.append({"org_id": oid,
                 "name_en": bp.get("name_en") or "",
                 "name_zh": bp.get("name_zh") or "",
                 "name_local": bp.get("name_original") or "",
                 "website": bp.get("website") or tgt_web.get((bp.get("name_en") or "").lower()) or "",
                 "category": bp.get("org_type") or oid.split("-")[1]})
rest.sort(key=lambda x: (CAT_ORDER.index(x["category"]), x["org_id"]))
queue += rest

json.dump(queue, open(f"{BASE}/_p3_queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

progress = {
    "phase": "P3_org_enrichment",
    "started_at": "2026-11-22T04:30:00",
    "last_updated": "2026-11-22T04:30:00",
    "mode": "rolling_concurrency_4",
    "completed": [],
    "remaining": [q["org_id"] for q in queue],
    "current": [],
    "failed": []
}
json.dump(progress, open(f"{BASE}/_phase_progress.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(f"queue: {len(queue)} orgs (P0+P1: {len(P0)+len(P1)}, P2: {len(rest)})")
for i, q in enumerate(queue):
    print(f"{i+1:>3}. {q['org_id']:<14} {q['category']:<5} {(q['name_en'] or q['name_zh'])[:46]:<46} web={'Y' if q['website'] else 'N'} local={'Y' if q['name_local'] else 'N'}")
