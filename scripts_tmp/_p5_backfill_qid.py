# -*- coding: utf-8 -*-
"""P5 补充：从档案 notes/bio 中提取 QID 候选，经 Wikidata API 核验（P31=Q5 人类）
后回填到 person.wikidata_qid。"""
import json
import glob
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"
PROXY = "http://127.0.0.1:7897"


def wd_get(qid):
    url = f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
    try:
        p = subprocess.run(
            ["curl", "-s", "--proxy", PROXY, "-L", "--max-time", "25", "-A", "Mozilla/5.0", url],
            capture_output=True, text=True, timeout=35)
        if p.returncode != 0 or not p.stdout.strip():
            return None
        j = json.loads(p.stdout)
        ent = j.get("entities", {}).get(qid, {})
        claims = ent.get("claims", {})
        p31 = [c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
               for c in claims.get("P31", [])]
        labels = ent.get("labels", {})
        lab = {k: v.get("value") for k, v in labels.items()}
        return {"is_human": "Q5" in p31, "p31": p31, "labels": lab}
    except Exception:
        return None


report = []
for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = json.load(open(fp, encoding="utf-8"))
    pid = d.get("person_id")
    if d.get("wikidata_qid"):
        continue
    txt = json.dumps({k: v for k, v in d.items() if k not in ("profile",)}, ensure_ascii=False)
    qids = sorted(set(re.findall(r"Q\d{4,9}", txt)))
    if not qids:
        continue
    chosen = None
    for q in qids:
        info = wd_get(q)
        time.sleep(0.8)
        if not info or not info["is_human"]:
            continue
        # 名称粗匹配：拉丁 name_en 的前两段 token 出现在任一语言 label 中
        cand = [info["labels"].get(k, "") for k in ("en", "fr", "ar", "zh")]
        ne = (d.get("name_en") or "").lower()
        tokens = [t for t in re.split(r"[^a-zà-ÿ']+", ne) if len(t) > 2][:3]
        blob = " ".join(cand).lower()
        if tokens and any(t in blob for t in tokens):
            chosen = q
            report.append((pid, q, "OK", cand[:2]))
            break
        report.append((pid, q, "human-but-name-mismatch", cand[:2]))
    if chosen:
        d["wikidata_qid"] = chosen
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)

ok = [r for r in report if r[2] == "OK"]
print(f"backfilled: {len(ok)}")
for r in report:
    print(" ", r[0], r[1], r[2], r[3])
