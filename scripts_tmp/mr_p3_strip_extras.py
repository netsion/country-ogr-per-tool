# -*- coding: utf-8 -*-
"""Strip rule-violating extra fields from P3 profiles; archive them to sidecar."""
import json
import glob
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"
archive = {}
n_stripped = 0

for fp in sorted(f for f in glob.glob(f"{BASE}/orgs/*.json") if "_index" not in f):
    d = json.load(open(fp, encoding="utf-8"))
    oid = d["org_id"]
    changed = False

    for i, kp in enumerate(d.get("key_people", [])):
        extras = {k: v for k, v in kp.items() if k not in {"person_id", "name", "title", "title_description", "description"}}
        if extras:
            archive.setdefault(oid, {}).setdefault("key_people", {})[str(i)] = {"name": kp.get("name"), **extras}
            for k in extras:
                kp.pop(k)
            changed = True

    for i, sa in enumerate(d.get("social_accounts", [])):
        extras = {k: v for k, v in sa.items() if k not in {"platform", "account_name", "url", "source", "source_note"}}
        if extras:
            archive.setdefault(oid, {}).setdefault("social_accounts", {})[str(i)] = {"platform": sa.get("platform"), **extras}
            for k in extras:
                sa.pop(k)
            changed = True

    if changed:
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        n_stripped += 1

with open(f"{BASE}/_tmp/p3_extra_fields_archive.json", "w", encoding="utf-8") as f:
    json.dump(archive, f, ensure_ascii=False, indent=1)

print(f"stripped from {n_stripped} files | archive entries: {len(archive)} | saved to _tmp/p3_extra_fields_archive.json")
