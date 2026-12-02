# -*- coding: utf-8 -*-
"""P5 完整性报告：按 SKILL §15.3 生成统计。"""
import json
import glob
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"

org_stats = []
org_cat = defaultdict(list)
for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = json.load(open(fp, encoding="utf-8"))
    oid = d.get("org_id", "")
    cat = oid.split("-")[1] if "-" in oid else "?"
    sc = d.get("collection_meta", {}).get("completeness_score") or 0
    org_stats.append((sc, oid, d.get("basic_info", {}).get("name_zh")))
    org_cat[cat].append(sc)

per_stats = []
per_imp = Counter()
reg = json.load(open(f"{BASE}/id_registry.json", encoding="utf-8"))
imp_map = {r.get("person_id"): r.get("importance_level") for r in reg.get("person_registry", [])}
for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = json.load(open(fp, encoding="utf-8"))
    pid = d.get("person_id")
    sc = d.get("collection_meta", {}).get("completeness_score") or 0
    per_stats.append((sc, pid, d.get("name_zh"), d.get("name")))
    per_imp[imp_map.get(pid) or "unknown"] += 1

org_stats.sort()
per_stats.sort()

print("=" * 18, "P5 完整性报告", "=" * 18)
print(f"组织画像: {len(org_stats)} 份 | 平均 {sum(s for s,_,_ in org_stats)/len(org_stats):.1f}")
for cat in sorted(org_cat):
    v = org_cat[cat]
    print(f"  {cat}: {len(v)} 份 avg={sum(v)/len(v):.1f}")
print(f"人物画像: {len(per_stats)} 份 | 平均 {sum(s for s,_,_,_ in per_stats)/len(per_stats):.1f}")
print(f"  按 importance: {dict(per_imp)}")
print(f"  分数分布: >=70 {sum(1 for s,_,_,_ in per_stats if s>=70)} | 50-69 {sum(1 for s,_,_,_ in per_stats if 50<=s<70)} | <50 {sum(1 for s,_,_,_ in per_stats if s<50)}")
print()
print("缺失最多的 top5 组织:")
for sc, oid, nm in org_stats[:5]:
    print(f"  {sc} {oid} {nm}")
print("缺失最多的 top5 人物:")
for sc, pid, zh, nm in per_stats[:5]:
    print(f"  {sc} {pid} {zh or nm}")
