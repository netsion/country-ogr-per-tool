# -*- coding: utf-8 -*-
"""MR P2 helper: patch 2 verified QID fixes into _target_orgs.json, then
batch-verify ALL qids via 2 wbgetentities calls and flag mismatches."""
import json
import re
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"
TARGETS = BASE + "/_target_orgs.json"
PROXY = "http://127.0.0.1:7897"
UA = {"User-Agent": "ApecOsintTool/1.0"}

# --- Step 1: apply the 2 description-confirmed QID fixes (from verify_qids log tail) ---
raw = open(TARGETS, encoding="utf-8").read()
data = json.loads(raw)
orgs = data["organizations"] if isinstance(data, dict) else data

CONFIRMED = {
    "Alakhbar.info": "Q2830429",
    "Cridem": "Q135973576",
}
patched = []
for o in orgs:
    name = o.get("name_en") or o.get("name", "")
    if not o.get("qid") and not o.get("wikidata_qid") and name in CONFIRMED:
        o["qid"] = CONFIRMED[name]
        patched.append(f"{name} -> {CONFIRMED[name]}")

with open(TARGETS, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("PATCHED:", patched or "none")

# --- Step 2: batch fetch labels+descriptions for all qids (50 per call) ---
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))

def fetch_batch(qids):
    url = ("https://www.wikidata.org/w/api.php?action=wbgetentities&ids="
           + urllib.parse.quote("|".join(qids))
           + "&format=json&props=labels|descriptions&languages=en|fr|ar")
    req = urllib.request.Request(url, headers=UA)
    with opener.open(req, timeout=20) as resp:
        return json.loads(resp.read())

qids = [o.get("qid") or o.get("wikidata_qid") for o in orgs if (o.get("qid") or o.get("wikidata_qid"))]
print(f"total qids: {len(qids)}")
entities = {}
for i in range(0, len(qids), 50):
    chunk = qids[i:i+50]
    d = fetch_batch(chunk)
    entities.update(d.get("entities", {}))
    if i + 50 < len(qids):
        time.sleep(3)

# --- Step 3: sanity check each org against its qid's labels/description ---
MR_HINTS = ("mauritania", "mauritanian", "mauritanie", "nouakchott", "نواكشوط", "موريتانية", "موريتانيا")
PARTY_HITS = 0
flagged = []
for o in orgs:
    name = o.get("name_en") or o.get("name", "")
    qid = o.get("qid") or o.get("wikidata_qid")
    if not qid:
        continue
    e = entities.get(qid)
    if not e or "missing" in e:
        flagged.append((name, qid, "QID MISSING on wikidata"))
        continue
    labels = [v.get("value", "") for v in e.get("labels", {}).values()]
    descs = [v.get("value", "") for v in e.get("descriptions", {}).values()]
    blob = " | ".join(labels + descs).lower()
    n = name.lower()
    # similarity: containment or token overlap
    toks_a = set(re.findall(r"[a-zà-ÿ0-9']+", n))
    toks_b = set(re.findall(r"[a-zà-ÿ0-9']+", blob))
    toks_a -= {"the", "of", "for", "and", "in", "de", "du", "la", "le", "les"}
    overlap = len(toks_a & toks_b) / max(len(toks_a), 1) if toks_a else 0
    mr = any(h in blob for h in MR_HINTS)
    is_party = (o.get("category") == "PARTY")
    if is_party:
        PARTY_HITS += 1
        continue  # parties verified by name match below
    if mr or overlap >= 0.5 or n in blob:
        continue
    flagged.append((name, qid, f"labels={labels[:2]} desc={descs[:1]} overlap={overlap:.2f}"))

# party check: token overlap against en label only
for o in orgs:
    if o.get("category") != "PARTY":
        continue
    name = (o.get("name_en") or o.get("name", "")).lower()
    qid = o.get("qid") or o.get("wikidata_qid")
    e = entities.get(qid)
    if not e or "missing" in e:
        flagged.append((name, qid, "QID MISSING on wikidata"))
        continue
    en = e.get("labels", {}).get("en", {}).get("value", "")
    toks_a = set(re.findall(r"[a-z0-9']+", name)) - {"the", "of", "for", "and", "in"}
    toks_b = set(re.findall(r"[a-z0-9']+", en.lower()))
    ov = len(toks_a & toks_b) / max(len(toks_a), 1)
    if ov < 0.5:
        flagged.append((name, qid, f"PARTY en-label='{en}' overlap={ov:.2f}"))

print(f"\nparties token-checked: {PARTY_HITS}")
print(f"=== FLAGGED ({len(flagged)}) ===")
for name, qid, info in flagged:
    print(f"  [{qid}] {name}\n        {info}")
print("=== DONE ===")
