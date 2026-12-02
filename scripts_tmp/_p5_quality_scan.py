# -*- coding: utf-8 -*-
"""P4 数据质量扫描：中文规范 + 头像/社媒盘点 + 链接分类。
输出 _p5_quality_report.json + 控制台摘要。"""
import json
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"

AR = re.compile(r"[\u0600-\u06FF]")
CJK = re.compile(r"[\u4e00-\u9FFF]")
LATIN = re.compile(r"[A-Za-z]")
DATE_OK = re.compile(r"^\d{4}(-\d{2})?(-\d{2})?$")
DEG = {"primary", "high_school", "associate", "bachelor", "master", "doctorate", "professional", "other"}
PLAT = {"twitter", "facebook", "instagram", "youtube", "linkedin", "telegram", "tiktok", "threads",
        "wechat", "weibo", "github", "gitlab", "medium", "substack", "mastodon", "whatsapp", "line",
        "snapchat", "tumblr", "odnoklassniki", "vkontakte", "reddit", "other"}
REL = {"spouse", "father", "mother", "son", "daughter", "brother", "sister", "grandfather",
       "grandmother", "uncle", "aunt", "cousin", "other"}
RREL = {"spouse", "parent", "child", "sibling", "mentor", "mentee", "colleague", "superior",
        "subordinate", "political_ally", "political_rival", "associate", "other",
        "grandparent", "grandchild", "in_law", "cousin", "uncle_aunt", "ally", "rival", "business_partner"}


def has_cjk(s):
    return bool(s and CJK.search(s))


def latin_words_ge2(s):
    """name_zh 中不允许的拉丁词（长度≥2 的连续拉丁串；单个首字母豁免）"""
    if not s:
        return []
    return [m for m in re.findall(r"[A-Za-z]{2,}", s)]


def url_class(u):
    if not u:
        return "null"
    u2 = u.lower()
    if "wikidata.org/wiki/q" in u2:
        return "qid_link"
    if "wikipedia.org/wiki/file:" in u2 or "commons.wikimedia.org/wiki/file:" in u2:
        return "wiki_file_page"
    if re.search(r"\.(jpe?g|png|webp|gif|svg)(\?|$)", u2):
        return "image_ext"
    return "non_image_url"


report = {}
issues_all = {}
lang_cnt = {}
avatar = {"null": 0, "image_ext": 0, "non_image_url": 0, "qid_link": 0, "wiki_file_page": 0}
avatar_urls = []
social_missing, avatar_missing = [], []
bio_short = []

for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
    if os.path.basename(fp).startswith("_"):
        continue
    d = json.load(open(fp, encoding="utf-8"))
    pid = d.get("person_id")
    iss = []
    name = d.get("name") or ""
    name_zh = d.get("name_zh") or ""
    name_en = d.get("name_en") or ""

    # --- 中文/语言规范 ---
    if name_zh and not has_cjk(name_zh):
        iss.append("lang:name_zh 无中文")
    lw = latin_words_ge2(name_zh)
    if lw:
        iss.append(f"lang:name_zh 含拉丁词 {lw[:3]}")
    if name_en and CJK.search(name_en):
        iss.append("lang:name_en 含中文")
    if not AR.search(name):
        if LATIN.search(name) and not AR.search(name):
            iss.append("lang:name 非本国官方语言(无阿拉伯文)")
    for we in d.get("work_experience", []):
        org = we.get("organization") or ""
        if not has_cjk(org):
            iss.append(f"lang:we.organization 无中文({org[:30]})")
        for k in ("start_date", "end_date"):
            v = we.get(k)
            if v and not DATE_OK.match(str(v)):
                iss.append(f"date:we.{k}={v}")
        if we.get("org_id") == "":
            iss.append("id:we.org_id 空串")
    for ed in d.get("education", []):
        inst = ed.get("institution") or ""
        if not has_cjk(inst):
            iss.append(f"lang:edu.institution 无中文({inst[:30]})")
        deg = ed.get("degree")
        if deg is not None and deg not in DEG:
            iss.append(f"enum:edu.degree={deg}")
    for pr in d.get("person_relationships", []):
        pn = pr.get("person_name") or ""
        if pn and not has_cjk(pn):
            iss.append(f"lang:rel.person_name 无中文({pn[:24]})")
        if pr.get("relationship_type") not in RREL:
            iss.append(f"enum:rel.type={pr.get('relationship_type')}")
        if pr.get("person_id") == "":
            iss.append("id:rel.person_id 空串")
    for fm in d.get("family_members", []):
        fn = fm.get("name") or ""
        if fn and not has_cjk(fn):
            iss.append(f"lang:family.name 无中文({fn[:24]})")
        if fm.get("relationship") not in REL:
            iss.append(f"enum:family.rel={fm.get('relationship')}")
    for cp in d.get("current_positions", []):
        if isinstance(cp, str) and not has_cjk(cp):
            iss.append(f"lang:current_position 无中文({cp[:24]})")
    for sa in d.get("social_accounts", []):
        if (sa.get("platform") or "").lower() not in PLAT:
            iss.append(f"enum:sa.platform={sa.get('platform')}")
    bio = d.get("biography_summary") or ""
    if len(bio) < 200:
        bio_short.append(pid)
        iss.append(f"bio:len={len(bio)}<200")

    # --- 头像 ---
    prof = d.get("profile") or {}
    src = prof.get("source_url") if isinstance(prof, dict) else None
    cls = url_class(src)
    avatar[cls] += 1
    if src:
        avatar_urls.append((pid, cls, src))
    else:
        avatar_missing.append(pid)

    # --- 社媒 ---
    n_sa = len(d.get("social_accounts", []))
    if n_sa == 0:
        social_missing.append(pid)

    if iss:
        issues_all[pid] = iss

report = {
    "generated": "2026-12-01",
    "total_profiles": len([f for f in glob.glob(f"{BASE}/persons/*.json") if not os.path.basename(f).startswith('_')]),
    "issues": issues_all,
    "issue_count": sum(len(v) for v in issues_all.values()),
    "profiles_with_issues": len(issues_all),
    "bio_short_200": bio_short,
    "avatar": avatar,
    "avatar_urls": avatar_urls,
    "avatar_missing": avatar_missing,
    "social_missing": social_missing,
}
json.dump(report, open(f"{BASE}/_p5_quality_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("profiles:", report["total_profiles"], "| issues:", report["issue_count"], "in", report["profiles_with_issues"], "profiles")
from collections import Counter
cat = Counter(i.split(":")[0] for v in issues_all.values() for i in v)
print("issue categories:", dict(cat))
print("bio<200:", len(bio_short))
print("avatar:", dict(avatar))
print("social_accounts==0:", len(social_missing))
print("both missing (social+avatar):", len([p for p in social_missing if p in avatar_missing]))
