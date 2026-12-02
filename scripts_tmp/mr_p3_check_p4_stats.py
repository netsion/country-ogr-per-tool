# -*- coding: utf-8 -*-
"""MR P3 data check + P4 person inventory stats."""
import json
import glob
import re
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"D:/claude-workspace/country-ogr-per-tool/output/mr/2026-11-22"

reg = json.load(open(f"{BASE}/id_registry.json", encoding="utf-8"))
reg_org_ids = {r.get("org_id") for r in reg.get("registry", [])}
reg_person_ids = {r.get("person_id") for r in reg.get("person_registry", [])}
name_index = json.load(open(f"{BASE}/_name_index.json", encoding="utf-8"))

KP_FIELDS = {"person_id", "name", "title", "title_description", "description"}
DEPT_FIELDS = {"name", "dept_id", "head", "description", "parent_dept_id"}
SA_FIELDS = {"platform", "account_name", "url", "source", "source_note"}
RE_FIELDS = {"date", "title", "description", "impact", "source"}
RL_FIELDS = {"org_id", "org_name", "org_type", "org_description", "relationship_type", "source_note"}
DA_FIELDS = {"name", "url", "description", "source"}
REL_TYPES = {"parent_org", "member_of", "regulated_by", "regulator", "affiliated", "partner",
             "controlling_shareholder", "successor", "predecessor", "sibling", "subsidiary",
             "customer", "supplier"}
PLAT = {"facebook", "x_twitter", "twitter", "instagram", "youtube", "linkedin", "tiktok",
        "website", "other", "telegram"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
QID_RE = re.compile(r"^Q\d+$")

issues = defaultdict(list)   # org -> [issues]
warn = defaultdict(list)
person_refs = defaultdict(set)  # person_key -> set of org_ids
person_meta = {}  # key -> {name, title, category, person_id}

files = sorted(f for f in glob.glob(f"{BASE}/orgs/*.json") if "_index" not in f)
for fp in files:
    d = json.load(open(fp, encoding="utf-8"))
    oid = d.get("org_id", "?")
    cat = oid.split("-")[1]
    cm = d.get("collection_meta", {})
    bp = d.get("basic_info", {})

    # phase & score
    if cm.get("phase") != "phase3_enriched":
        issues[oid].append(f"phase={cm.get('phase')}")
    s = cm.get("completeness_score")
    if not isinstance(s, int) or not (0 <= s <= 100):
        issues[oid].append(f"score invalid: {s}")

    # quotes
    q = cm.get("quotes")
    if not isinstance(q, list) or len(q) < 3 or not all(isinstance(x, dict) and x.get("title") and x.get("url") for x in q):
        issues[oid].append("quotes not >=3 {title,url} objects")

    # core_business & apec
    cb = d.get("core_business")
    if not isinstance(cb, str) or len(cb) < 200:
        issues[oid].append(f"core_business len={len(cb) if isinstance(cb,str) else type(cb).__name__}")
    ap = d.get("apec_stance")
    if not isinstance(ap, str) or len(ap) < 20:
        issues[oid].append("apec_stance missing/short")

    # ids
    if d.get("org_id", "") == "" or oid == "?":
        issues[oid].append("org_id empty")
    qid = bp.get("wikidata_qid")
    if qid and not QID_RE.match(qid):
        issues[oid].append(f"qid format: {qid}")
    if oid not in reg_org_ids:
        issues[oid].append("org_id not in registry")

    # wikidata_qid & founded_date
    fd = bp.get("founded_date")
    if fd and not DATE_RE.match(fd):
        issues[oid].append(f"founded_date not YYYY-MM-DD: {fd}")

    # key_people
    for i, kp in enumerate(d.get("key_people", [])):
        bad = set(kp.keys()) - KP_FIELDS
        if bad:
            issues[oid].append(f"kp[{i}] extra fields {bad}")
        if not kp.get("name"):
            issues[oid].append(f"kp[{i}] empty name")
        if not kp.get("title"):
            warn[oid].append(f"kp[{i}] empty title")
        pid = kp.get("person_id")
        if pid == "":
            issues[oid].append(f"kp[{i}] person_id empty string")
        elif pid and pid not in reg_person_ids:
            issues[oid].append(f"kp[{i}] person_id {pid} NOT in registry")
        if pid:
            person_refs[pid].add(oid)
            person_meta.setdefault(pid, {"name": kp.get("name"), "title": kp.get("title"), "cat": cat})
        else:
            # dedupe by normalized zh name
            nm = re.sub(r"\s*\(.*?\)", "", kp.get("name", "")).strip()
            if nm:
                person_refs["null::" + nm].add(oid)
                person_meta.setdefault("null::" + nm, {"name": kp.get("name"), "title": kp.get("title"), "cat": cat})

    # departments
    for i, dp in enumerate(d.get("departments", [])):
        bad = set(dp.keys()) - DEPT_FIELDS
        if bad:
            issues[oid].append(f"dept[{i}] extra fields {bad}")

    # social_accounts
    for i, sa in enumerate(d.get("social_accounts", [])):
        bad = set(sa.keys()) - SA_FIELDS
        if bad:
            issues[oid].append(f"sa[{i}] extra fields {bad}")
        p = (sa.get("platform") or "").lower()
        if p and p not in PLAT:
            issues[oid].append(f"sa[{i}] unknown platform: {p}")
        if not sa.get("url"):
            issues[oid].append(f"sa[{i}] empty url")

    # recent_events
    evs = d.get("recent_events", [])
    if len(evs) < 3:
        issues[oid].append(f"recent_events {len(evs)} < 3")
    for i, ev in enumerate(evs):
        bad = set(ev.keys()) - RE_FIELDS
        if bad:
            issues[oid].append(f"ev[{i}] extra fields {bad}")
        dt = ev.get("date") or ""
        if not DATE_RE.match(dt):
            issues[oid].append(f"ev[{i}] bad date: {dt}")
        if not ev.get("source"):
            issues[oid].append(f"ev[{i}] empty source")

    # related_entities
    for i, rl in enumerate(d.get("related_entities", [])):
        bad = set(rl.keys()) - RL_FIELDS
        if bad:
            issues[oid].append(f"rl[{i}] extra fields {bad}")
        rt = rl.get("relationship_type")
        if rt and rt not in REL_TYPES:
            issues[oid].append(f"rl[{i}] unknown relationship_type: {rt}")
        roid = rl.get("org_id")
        if roid == "":
            issues[oid].append(f"rl[{i}] org_id empty string")

    # digital_assets
    for i, da in enumerate(d.get("digital_assets", [])):
        bad = set(da.keys()) - DA_FIELDS
        if bad:
            issues[oid].append(f"da[{i}] extra fields {bad}")

    # profile type
    prof = d.get("profile")
    if prof is not None and not isinstance(prof, dict):
        issues[oid].append(f"profile is {type(prof).__name__} not dict/null")

# ---------- P4 inventory ----------
def importance(title):
    t = title or ""
    if re.search(r"总统|总理|议长|党主席|参谋长|央行行长|最高统帅|总书记（党|秘书长（党", t):
        return "high"
    if re.search(r"部长|主席|总干事|总监|局长|署长|台长|社长|校长|院长|总经理|董事长|秘书长|总编辑|行长|主任|专员|省长|州长|书记|司令|协调人|主任|监察长|署理", t):
        return "medium"
    if re.search(r"副主任|副部长|副总|副局长|副台长|副社长|副校长|副行长|副议长|副参谋长|副总监", t):
        return "medium"
    return "low"

uniq = {}
for key, orgs in person_refs.items():
    m = person_meta.get(key, {})
    t = m.get("title") or ""
    imp = importance(t)
    cats = sorted({o.split("-")[1] for o in orgs})
    uniq[key] = {"imp": imp, "cats": cats, "n_orgs": len(orgs), "name": m.get("name"), "title": t,
                 "registered": not key.startswith("null::")}

imp_counter = Counter(v["imp"] for v in uniq.values())
reg_counter = Counter((v["imp"], v["registered"]) for v in uniq.values())
imp_cat = defaultdict(Counter)
for v in uniq.values():
    for c in v["cats"]:
        imp_cat[c][v["imp"]] += 1

multi = [(k, v) for k, v in uniq.items() if v["n_orgs"] > 1]
multi.sort(key=lambda x: -x[1]["n_orgs"])

out = {
    "generated": "2026-11-23",
    "total_unique_persons": len(uniq),
    "by_importance": dict(imp_counter),
    "registered_vs_null": {f"{k[0]}|{k[1]}": v for k, v in reg_counter.items()},
    "importance_x_category": {c: dict(ctr) for c, ctr in sorted(imp_cat.items())},
    "multi_org_persons": [{"name": v["name"], "title": v["title"], "orgs": v["n_orgs"], "cats": v["cats"], "key": k} for k, v in multi],
}
json.dump(out, open(f"{BASE}/_p4_person_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- print ----------
print("=" * 20, "PART 1: P3 DATA CHECK", "=" * 20)
n_files = len(files)
n_ok = sum(1 for f in files if not issues.get(json.load(open(f, encoding='utf-8')).get('org_id', '?')))
print(f"files: {n_files} | clean: {n_ok} | with issues: {len(issues)}")
hard = sum(len(v) for v in issues.values())
soft = sum(len(v) for v in warn.values())
print(f"hard issues: {hard} | soft warnings: {soft}")
for oid, lst in sorted(issues.items()):
    print(f"  [{oid}]")
    for x in lst[:6]:
        print(f"    - {x}")
    if len(lst) > 6:
        print(f"    ... +{len(lst)-6} more")
print()
print("=" * 20, "PART 2: P4 PERSON INVENTORY", "=" * 20)
print(f"unique persons: {len(uniq)} (registered {sum(1 for v in uniq.values() if v['registered'])} / name-only {sum(1 for v in uniq.values() if not v['registered'])})")
print(f"by importance: {dict(imp_counter)}")
print(f"multi-org persons: {len(multi)}")
for k, v in multi[:15]:
    print(f"   {v['n_orgs']}orgs [{','.join(v['cats'])}] {v['name']} | {v['title'][:40]}")
print()
print("importance x category (unique persons touching each category):")
for c in sorted(imp_cat):
    print(f"  {c}: {dict(imp_cat[c])}")
print()
print("P4 workload suggestion (dedup by person): high first, then medium, then low")
print("stats written to _p4_person_stats.json")
