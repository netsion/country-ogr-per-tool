# -*- coding: utf-8 -*-
"""合并 000222 → 000028（保留 org 锚定的 000028 为主 ID）。
1. 对比两档案分数与数组
2. 用 000222 的更新内容覆盖 000028 的核心结构化数组（其档案更完整更新）
3. 重定向所有 000222 引用 → 000028
4. 注册表标记 000222 merged、索引清理
"""
import json
import glob
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"

d28 = json.load(open(f"{BASE}/persons/MR-PERSON-000028.json", encoding="utf-8"))
d222 = json.load(open(f"{BASE}/persons/MR-PERSON-000222.json", encoding="utf-8"))

s28 = d28.get("collection_meta", {}).get("completeness_score")
s222 = d222.get("collection_meta", {}).get("completeness_score")
print("000028 score:", s28, "| 000222 score:", s222)
for k in ("work_experience", "political_stances", "major_achievements", "person_relationships", "education"):
    print(k, "028:", len(d28.get(k, [])), "| 222:", len(d222.get(k, [])))

# 000222 档案更新更完整 → 将其核心数组与关键信息合并进 000028
ARRAYS = ["current_positions", "work_experience", "education", "political_stances",
          "major_achievements", "public_activities", "aliases", "languages"]
merged_from_222 = []
for arr in ARRAYS:
    a28, a222 = d28.get(arr, []) or [], d222.get(arr, []) or []
    if len(a222) > len(a28):
        d28[arr] = a222
        merged_from_222.append(arr)

# relationships：以 000222 的为准（更全，含党团同事 5 条）
if len(d222.get("person_relationships", [])) >= len(d28.get("person_relationships", [])):
    rels = []
    for r in d222.get("person_relationships", []):
        if r.get("person_id") == "MR-PERSON-000222":
            r["person_id"] = "MR-PERSON-000028"
        rels.append(r)
    d28["person_relationships"] = rels
    merged_from_222.append("person_relationships")

# 头像与生平等补充字段
for fld in ("profile", "birth_date", "birth_place", "gender", "nationality"):
    if not d28.get(fld) and d222.get(fld):
        d28[fld] = d222[fld]
        merged_from_222.append(fld)

# collection_meta：合并 quotes（去重 url），score 取高者，notes 追加合并说明
cm28, cm222 = d28.setdefault("collection_meta", {}), d222.get("collection_meta", {})
urls28 = {q.get("url") for q in cm28.get("quotes", [])}
for q in cm222.get("quotes", []):
    if q.get("url") not in urls28:
        cm28.setdefault("quotes", []).append(q)
if isinstance(s28, int) and isinstance(s222, int):
    cm28["completeness_score"] = max(s28, s222)
note_add = "；2026-11-29 合并 MR-PERSON-000222（五重证据链确认为同一人：哈桑·乌尔德/谢赫·巴哈，现任国民议会第三副议长），结构化数据以 000222 档案为准合并"
cm28["notes"] = (cm28.get("notes") or "") + note_add
json.dump(d28, open(f"{BASE}/persons/MR-PERSON-000028.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("merged arrays:", merged_from_222, "| quotes total:", len(cm28.get("quotes", [])), "| score:", cm28.get("completeness_score"))

# 重定向所有 000222 引用 → 000028
n = 0
for fp in sorted(glob.glob(f"{BASE}/persons/*.json")) + sorted(glob.glob(f"{BASE}/orgs/*.json")):
    if "_index" in fp:
        continue
    txt = open(fp, encoding="utf-8").read()
    if "MR-PERSON-000222" not in txt:
        continue
    d = json.load(open(fp, encoding="utf-8"))
    for r in d.get("person_relationships", []):
        if r.get("person_id") == "MR-PERSON-000222":
            r["person_id"] = "MR-PERSON-000028"
            n += 1
    for kp in d.get("key_people", []):
        if kp.get("person_id") == "MR-PERSON-000222":
            kp["person_id"] = "MR-PERSON-000028"
            n += 1
    json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("retargeted refs:", n)

# 归档 000222 档案文件（移入 _tmp，保留数据不删）
import os
os.replace(f"{BASE}/persons/MR-PERSON-000222.json", f"{BASE}/_tmp/merged_MR-PERSON-000222.json")
print("archived 000222 profile -> _tmp/merged_MR-PERSON-000222.json")

# 注册表
reg = json.load(open(f"{BASE}/id_registry.json", encoding="utf-8"))
for r in reg.get("person_registry", []):
    if r.get("person_id") == "MR-PERSON-000222":
        r["status"] = "merged"
        r["merged_into"] = "MR-PERSON-000028"
json.dump(reg, open(f"{BASE}/id_registry.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("registry: 000222 merged -> 000028")

# 索引清理 + 并入 000028
idx = json.load(open(f"{BASE}/_name_index.json", encoding="utf-8"))
moved = 0
for k, v in list(idx.items()):
    if v == "MR-PERSON-000222":
        idx[k] = "MR-PERSON-000028"
        moved += 1
json.dump(idx, open(f"{BASE}/_name_index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("index entries retargeted:", moved)

# 进度
p = json.load(open(f"{BASE}/_phase_progress.json", encoding="utf-8"))
if "MR-PERSON-000222" not in p["completed"]:
    p["completed"].append("MR-PERSON-000222")
if "MR-PERSON-000222" in p["remaining"]:
    p["remaining"].remove("MR-PERSON-000222")
if "MR-PERSON-000028" not in p["completed"]:
    p["completed"].append("MR-PERSON-000028")
if "MR-PERSON-000028" in p["remaining"]:
    p["remaining"].remove("MR-PERSON-000028")
p["merged"]["MR-PERSON-000222"] = "MR-PERSON-000028"
p["p5_pending_decisions"] = [
    x for x in p.get("p5_pending_decisions", [])
    if not (isinstance(x, dict) and "000028/000222" in str(x.get("item", "")))
]
p["p5_pending_decisions"].append({
    "item": "P4-000222/000028: 已合并——五重证据链确认哈桑·巴哈（现任国民议会第三副议长）同一人；保留 000028 为主 ID（MR-GOV-004 org 锚定），000222 档案内容并入后归档 _tmp/",
    "date": "2026-11-29", "source": "persons/MR-PERSON-000028.json collection_meta.notes",
})
json.dump(p, open(f"{BASE}/_phase_progress.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("progress: completed=%d remaining=%d merged=%d" % (len(p["completed"]), len(p["remaining"]), len(p["merged"])))
