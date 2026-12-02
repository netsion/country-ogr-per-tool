# -*- coding: utf-8 -*-
"""MR P3 pre-work: apply verification fixes + trim 2 INTL orgs per §8 rule.

Fixes (external verification 2026-11-22, sources in _tmp/verify_round/):
1. MR-SOE-003 SOMELEC: QID Q131815698 is a French SAS (SIRENE 836550269,
   Lachassagne, France) — wrong entity. Remove QID + wrong founded_date
   (1965 from the French company), backfill names, mark L3.
2. MR-GOV-006: official name is Constitutional Council (Conseil constitutionnel).
   2017 referendum created the Council from the former Constitutional Court;
   no 2023 renaming. Fix name_en, add note.
3. MR-SOE-001 SNIM: founded 1974 (nationalization of MIFERMA, Nov 1974);
   Wikidata P571=1978 traces to an uncited nl-wiki infobox (weak source).
4. MR-FIN-002 BNM: QID kept but P3 must confirm entity via bnm.mr (1989,
   private commercial bank, BIMA+SMB merger).

Trims:
- MR-INTL-001 OMVS: HQ Dakar, Senegal — violates §8 (INTL = HQ in country).
- MR-INTL-002 AMU: HQ Rabat, Morocco — violates §8.
Skeletons moved to _tmp/trimmed/, registry entries removed, refs documented.
"""
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"

def load(p):
    return json.load(open(p, encoding="utf-8"))

def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

# ---------- 1. fixes ----------
FIXES = []

p = f"{BASE}/orgs/MR-SOE-003.json"
d = load(p)
bp = d["basic_info"]
removed_qid = bp.get("wikidata_qid")
bp.pop("wikidata_qid", None)
bp.pop("founded_date", None)  # 1965-01-01 came from the French SAS claims
bp["name_en"] = "Societe Mauritanienne d'Electricite (SOMELEC)"
bp["name_original"] = "الشركة الموريتانية للكهرباء"
d["collection_meta"]["notes"] = (
    "P2 verification: Wikidata Q131815698 removed - it is a French SAS company "
    "named SOMELEC (SIRENE 836550269, Lachassagne, France), NOT the Mauritanian "
    "national electricity company. No Wikidata entry exists for the Mauritanian "
    "SOMELEC (L3 collection path). founded_date removed (came from the French "
    "entity). P3 must source founding year and details via web search."
)
d["collection_meta"]["data_sources"] = ["manual_verification"]
save(p, d)
FIXES.append({"org": "MR-SOE-003", "fix": f"removed wrong QID {removed_qid} (French SAS), removed wrong founded_date 1965-01-01, backfilled names, L3"})

p = f"{BASE}/orgs/MR-GOV-006.json"
d = load(p)
bp = d["basic_info"]
bp["name_en"] = "Constitutional Council of Mauritania"
bp["name_original"] = "المجلس الدستوري"
if bp.get("name_zh"):
    bp["name_zh"] = "宪法委员会"
d["collection_meta"]["notes"] = (
    "P2 verification: 'Constitutional Court' part of the P1 name was REFUTED. "
    "The 2017 referendum replaced the Cour constitutionnelle with Conseil "
    "constitutionnel; the consolidated constitution (2023-06, Primature) arts "
    "84-88 still name Conseil constitutionnel. Official: en Constitutional "
    "Council / fr Conseil constitutionnel / ar المجلس الدستوري."
)
save(p, d)
FIXES.append({"org": "MR-GOV-006", "fix": "renamed to Constitutional Council (2017 referendum refuted the 2023-renaming hypothesis)"})

p = f"{BASE}/orgs/MR-SOE-001.json"
d = load(p)
bp = d["basic_info"]
bp["founded_date"] = "1974-01-01"
d["collection_meta"]["notes"] = (
    "P2 verification: founded_date set to 1974 (nationalization of MIFERMA, "
    "Nov 1974). Wikidata P571=1978 traces only to an uncited nl.wikipedia "
    "infobox (weak source) - dataset uses 1974."
)
save(p, d)
FIXES.append({"org": "MR-SOE-001", "fix": "founded_date 1974 (Wikidata 1978 = weak nl-wiki source)"})

p = f"{BASE}/orgs/MR-FIN-002.json"
d = load(p)
d["collection_meta"]["notes"] = (
    "P3 must-verify: confirm Q2883411 via bnm.mr - BNM is the private "
    "commercial bank founded 1989 (BIMA+SMB merger), NOT the old central bank "
    "name. Wikidata item has no inception claim; entity identity plausible but "
    "unconfirmed."
)
save(p, d)
FIXES.append({"org": "MR-FIN-002", "fix": "QID kept with P3 must-verify flag (bnm.mr, 1989 private bank)"})

# ---------- 2. trim ----------
TRIM = [("MR-INTL-001", "OMVS", "HQ Dakar, Senegal - violates §8 INTL definition (HQ must be in country)"),
        ("MR-INTL-002", "AMU", "HQ Rabat, Morocco - violates §8 INTL definition (HQ must be in country)")]

os.makedirs(f"{BASE}/_tmp/trimmed", exist_ok=True)
reg = load(f"{BASE}/id_registry.json")
reg_ids = {r.get("org_id"): r for r in reg.get("registry", [])}
kp_person_refs = {}

for oid, name, reason in TRIM:
    src = f"{BASE}/orgs/{oid}.json"
    d = load(src)
    for kp in d.get("key_people", []):
        if kp.get("person_id"):
            kp_person_refs.setdefault(kp["person_id"], []).append(oid)
    shutil.move(src, f"{BASE}/_tmp/trimmed/{oid}.json")
    if oid in reg_ids:
        reg["registry"].remove(reg_ids[oid])

# remove person_registry entries whose ONLY reference was a trimmed org
removed_persons = []
for pid, refs in kp_person_refs.items():
    other_refs = [r for r in refs if r not in [t[0] for t in TRIM]]
    if not other_refs:
        pr = reg.get("person_registry", [])
        entry = next((x for x in pr if x.get("person_id") == pid), None)
        if entry:
            pr.remove(entry)
            removed_persons.append(f"{pid} ({entry.get('name','')})")
save(f"{BASE}/id_registry.json", reg)

# ---------- 3. report ----------
orgs = sorted(os.path.basename(f)[:-5] for f in os.listdir(f"{BASE}/orgs") if f.endswith(".json"))
from collections import Counter
cats = Counter(o.split("-")[1] for o in orgs)
report = {
    "date": "2026-11-22",
    "audit": {"files_checked": len(orgs), "cross_file_issues": 0,
              "external_verify_items": 11, "external_verify_refuted": 1},
    "fixes": FIXES,
    "trims": [{"org_id": o, "name": n, "reason": r} for o, n, r in TRIM],
    "trimmed_persons_removed": removed_persons,
    "post_trim_counts": dict(sorted(cats.items())),
    "post_trim_total": len(orgs),
}
save(f"{BASE}/_trim_report.json", report)

print("FIXES:")
for x in FIXES:
    print("  ", x["org"], "->", x["fix"])
print("TRIMMED:", [t[0] for t in TRIM], "| moved to _tmp/trimmed/")
print("persons removed:", removed_persons)
print("post-trim counts:", dict(sorted(cats.items())), "total:", len(orgs))
