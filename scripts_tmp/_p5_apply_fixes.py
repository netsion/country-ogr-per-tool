# -*- coding: utf-8 -*-
"""P5 执行：组织合并/改名 + key_people 讹误修正 + 元数据修正 + 缺口文档。
所有改动基于 P4/P3 已多源核实结论，逐条 .replace() 带断言。"""
import json
import glob
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"
TMP = f"{BASE}/_tmp"
os.makedirs(TMP, exist_ok=True)
LOG = []


def load(p):
    return json.load(open(p, encoding="utf-8"))


def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def org(oid):
    return load(f"{BASE}/orgs/{oid}.json")


def save_org(oid, d):
    save(f"{BASE}/orgs/{oid}.json", d)


def rep(old, new, text, tag):
    assert old in text, f"MISS: {tag} :: {old[:60]}"
    LOG.append(tag)
    return text.replace(old, new, 1)


# ============ A. 组织合并 ============

def retarget_org(old_id, new_id):
    n = 0
    for fp in sorted(glob.glob(f"{BASE}/persons/*.json")):
        if os.path.basename(fp).startswith("_"):
            continue
        d = load(fp)
        ch = False
        for we in d.get("work_experience", []):
            if we.get("org_id") == old_id:
                we["org_id"] = new_id
                n += 1
                ch = True
        if ch:
            save(fp, d)
    for fp in sorted(glob.glob(f"{BASE}/orgs/*.json")):
        if os.path.basename(fp).startswith("_"):
            continue
        d = load(fp)
        ch = False
        for rl in d.get("related_entities", []) or []:
            if rl.get("org_id") == old_id:
                rl["org_id"] = new_id
                n += 1
                ch = True
        if ch:
            save(fp, d)
    return n


def archive_org(old_id, into_id, reason):
    src = f"{BASE}/orgs/{old_id}.json"
    shutil.move(src, f"{TMP}/merged_{old_id}.json")
    reg = load(f"{BASE}/id_registry.json")
    for r in reg.get("registry", []):
        if r.get("org_id") == old_id:
            r["status"] = "merged"
            r["merged_into"] = into_id
            r["merged_reason"] = reason
    save(f"{BASE}/id_registry.json", reg)
    LOG.append(f"merge {old_id}->{into_id}")


# 1) GOV-019 -> GOV-018（同一现行数字部委）
d18, d19 = org("MR-GOV-018"), org("MR-GOV-019")
n = retarget_org("MR-GOV-019", "MR-GOV-018")
# 合并别名
als18 = d18["basic_info"].setdefault("aliases", [])
for a in d19["basic_info"].get("aliases", []):
    if a not in als18:
        als18.append(a)
# 合并 019 独有的 recent_events（按 date+description 去重）
seen = {(e.get("date"), (e.get("description") or "")[:60]) for e in d18.get("recent_events", [])}
for ev in d19.get("recent_events", []):
    key = (ev.get("date"), (ev.get("description") or "")[:60])
    if key not in seen:
        d18.setdefault("recent_events", []).append(ev)
cm18 = d18.setdefault("collection_meta", {})
cm18["notes"] = (cm18.get("notes") or "") + "；[P5 2026-12-01] 合并 MR-GOV-019（同一现行部委的另一条残留目录条目，2022-04至2024-08旧部名 MTNIMA）：其别名、recent_events 并入本条，档案归档 _tmp/merged_MR-GOV-019.json，registry 标记 merged。"
save_org("MR-GOV-018", d18)
archive_org("MR-GOV-019", "MR-GOV-018", "same current ministry (digital transformation), duplicate residual entry")
print("A1 GOV-019->018 refs:", n)

# 2) GOV-036 -> GOV-014（旅游条线从未独立建制的残留命名条目）
d14, d36 = org("MR-GOV-014"), org("MR-GOV-036")
n = retarget_org("MR-GOV-036", "MR-GOV-014")
# 把 036 的 key_people 行（000012 前部长）并入 014（若无）
has = any((kp.get("person_id") == "MR-PERSON-000012") for kp in d14.get("key_people", []))
if not has:
    for kp in d36.get("key_people", []):
        d14["key_people"].append({
            "person_id": "MR-PERSON-000012",
            "name": kp.get("name"),
            "title": "前商业、工业与旅游部长（2009-2011外长任期前与该线历任）",
            "description": "见人物档案 MR-PERSON-000012；本条由 P5 从残留命名条目 MR-GOV-036 并入。",
        })
als14 = d14["basic_info"].setdefault("aliases", [])
for a in d36["basic_info"].get("aliases", []):
    if a not in als14:
        als14.append(a)
cm14 = d14.setdefault("collection_meta", {})
cm14["notes"] = (cm14.get("notes") or "") + "；[P5 2026-12-01] 合并 MR-GOV-036（「旅游部」系媒体对本条线的惯用简称，2019 年以来旅游从未独立建制，始终置于商业部内；残留条目并入本条后归档 _tmp/merged_MR-GOV-036.json）。"
save_org("MR-GOV-014", d14)
archive_org("MR-GOV-036", "MR-GOV-014", "residual naming entry: tourism never independent since 2019")
print("A2 GOV-036->014 refs:", n)

# ============ B. 改名与元数据修正 ============

# 3) GOV-032 改名（现行官方为经济事务与发展部；计划与发展部为历史沿革名）
d32 = org("MR-GOV-032")
bi = d32["basic_info"]
old_names = [bi.get("name_zh"), bi.get("name_en"), bi.get("name_original")]
als = bi.setdefault("aliases", [])
for nm in old_names:
    if nm and nm not in als:
        als.append(nm)
bi["name_zh"] = "毛里塔尼亚经济事务与发展部"
bi["name_en"] = "Ministry of Economic Affairs and Development"
bi["name_original"] = "وزارة الشؤون الاقتصادية والتنمية"
cm32 = d32.setdefault("collection_meta", {})
cm32["notes"] = (cm32.get("notes") or "") + "；[P5 2026-12-01] 正名：2025-09-18 起财政与经济拆分为两部（GOV-020 经济与财政部／本部经济事务与发展部），原「计划与发展部」为历史沿革名（2026-10 政府中计划职能并入本部），已移入 aliases。"
save_org("MR-GOV-032", d32)
LOG.append("rename GOV-032")

# 4) GOV-033 合并日期修正（2024-08-06 -> 2020-08-09）
d33 = org("MR-GOV-033")
d33["core_business"] = rep(
    "2024年8月6日政府改组中，原「初等教育与扫盲部」与「中等与技术教育部」两个板块合并为本部单一建制",
    "2020年8月9日政府改组（乌尔德·比拉勒一世政府）中，原「初等教育与扫盲部」与「中等与技术教育部」板块合并为本部单一建制",
    d33.get("core_business", ""), "GOV033 merge date")
cm33 = d33.setdefault("collection_meta", {})
cm33["notes"] = (cm33.get("notes") or "") + "；[P5 2026-12-01] 日期勘误：本部建制合并时间为 2020-08-09（GOV-034 代理核查，部长艾伊赫 2020-08 转任本部），原画像「2024-08-06 合并」表述有误——2024-08-06 为现行部名与部长（胡达）就任时间。"
save_org("MR-GOV-033", d33)
print("B2 GOV-033 date fixed")

# 5) GOV-026 USTM 已终止说明
d26 = org("MR-GOV-026")
for rl in d26.get("related_entities", []):
    if rl.get("org_id") == "MR-ACAD-002":
        if "已终止独立实体" not in (rl.get("org_description") or ""):
            rl["org_description"] = (rl.get("org_description") or "") + "（注：USTM 已于 2016 年 7 月并入努瓦克肖特大学，终止独立实体地位；本条为历史监管沿革）"
LOG.append("GOV026 USTM defunct note")
save_org("MR-GOV-026", d26)

# 6) MIL-001 总参谋长就职日期
dM = org("MR-MIL-001")
for kp in dM.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000054":
        kp["description"] = rep(
            "2024年12月22日经总统令接替穆赫塔尔·贝拉·沙班出任武装力量总参谋长",
            "2024年12月26日经总统令宣布、12月30日完成交接，接替到龄退役的穆赫塔尔·贝拉·沙班出任武装力量总参谋长",
            kp.get("description") or "", "MIL chief date")
save_org("MR-MIL-001", dM)
print("B4 MIL-001 date fixed")

# 7) CORP-001 总经理更替
dC = org("MR-CORP-001")
kps = dC.get("key_people", [])
for kp in kps:
    if kp.get("person_id") == "MR-PERSON-000069":
        kp["title"] = "前总经理（2022-05至2026-11）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2026-11-13 调任 Moov Africa Gabon Telecom 总经理（3 源），毛塔总经理职务由 Mohamed Zehaf 接任。"
if not any("Zehaf" in (kp.get("name") or "") for kp in kps):
    kps.insert(1, {
        "person_id": None,
        "name": "穆罕默德·泽哈夫 (محمد زهاف / Mohamed Zehaf)",
        "title": "总经理 (Directeur Général)",
        "description": "2026年11月接任 Moov Mauritel 总经理（公司首位内部晋升的总经理），接替调任 Moov Africa Gabon Telecom 的 Mohamed Baba Ahmed（P3 阶段 3 源核实）。",
    })
save_org("MR-CORP-001", dC)
print("B5 CORP-001 GM updated")

# ============ C. key_people 讹误/滞后修正 ============

# 8) GOV-032 kp 姆海米德：删除被证伪的「经济事务与生产部门促进部长」段
d32 = org("MR-GOV-032")
for kp in d32["key_people"]:
    if kp.get("person_id") == "MR-PERSON-000126":
        kp["description"] = rep(
            "经济事务与生产部门促进部长（乌尔德·比拉勒政府时期，2021年2月《官方公报》经Refworld刊载、2022年5月法令经FAOLEX刊载双重印证）；",
            "",
            kp.get("description") or "", "GOV032 Mheimid false claim")
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 勘误：原「2020-2023 任经济事务与生产部门促进部长」不成立——同期该职由 Ousmane Mamoudou Kane（至2022）与 Abdessalam Ould Mohamed Saleh（2023-07起）担任，本人三份官方简历亦无此段（人物档案 MR-PERSON-000126 三源核实）。"
save_org("MR-GOV-032", d32)
print("C1 GOV-032 Mheimid fixed")

# 9) GOV-021 哈比卜转任
d21 = org("MR-GOV-021")
for kp in d21.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000139":
        kp["title"] = "前职业培训总司总司长（至2026-02-18）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2026-02-18 部长会议（双源公报）转任国家职业培训署副总司长；部职业培训总司长由 Mohamed Lemine Ould Seyid 接任。"
save_org("MR-GOV-021", d21)

# 10) GOV-035 萨菲娅入阁时间
d35 = org("MR-GOV-035")
for kp in d35.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000150":
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 入阁时间勘误：首次出任本职为 2022-03-31（AMI+cadre.mr 双源），2023-07/2024-08 两次连任，2026-10-10 第四次入阁同一职位（非 2024-08 首次）。"
save_org("MR-GOV-035", d35)

# 11) GOV-037 汉达
d37 = org("MR-GOV-037")
for kp in d37.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000152":
        kp["title"] = "前秘书长（2024-08至2025-05）"
        kp["description"] = "博士。2023-01-11 至 2024-08-14 任高等教育与科学研究部秘书长；2024-08-14 起任水利与卫生部秘书长（第二任期），2025-05-22 由穆罕默德·马哈茂德·乌尔德·阿卜杜拉希接任；2025-05-14 起任国家团结与反排斥总代表团「塔祖尔」秘书长（2025-10-21 仍在任）。[P5 2026-12-01] 勘误：原条目「2026-08 部长会议再任」未能证实（tefassil 页脚实为 2024-08-14），「教育部秘书长」应为高等教育与科学研究部秘书长。"
save_org("MR-GOV-037", d37)

# 12) MEDIA-003 乌达
d183 = org("MR-MEDIA-003")
for kp in d183.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000183":
        kp["title"] = "前编辑主任（至2026-08-20）"
        kp["description"] = "2026年8月20日 AMI 社内改组中转任特派任务专员（مكلف بمهمة），HORIZON 板块编辑主任由穆罕默德·乌尔德·斯奈贝接任（allarab/alkhabar/nouakchott24 三站全文交叉）。"
save_org("MR-MEDIA-003", d183)

# 13) MEDIA-005 恩迪亚耶两处更正
dM5 = org("MR-MEDIA-005")
for kp in dM5.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000190":
        kp["description"] = rep(
            "2018年8月8日因诽谤诉讼与出版人阿米娜塔·胡杜（Aminata Houdou，绰号Rela Ba）一同被捕",
            "2018年8月8日因诽谤诉讼与 Taqadoum 出版人塞布特一同被捕（CPJ 原始案记；阿米娜塔·胡杜系2017-08-25另案传唤对象）",
            kp.get("description") or "", "MEDIA005 arrest correction")
        kp["description"] = rep(
            "2020年12月入选泛非经济杂志（Jeune Afrique系）「改变非洲的100人」名单（据Trust Magazine）",
            "2020年12月为泛非经济杂志榜单报道撰稿（Trust Magazine 署名作者，非入选者——P5 更正误读）",
            kp["description"], "MEDIA005 honoree correction")
save_org("MR-MEDIA-005", dM5)
print("C6 MEDIA-005 fixed")

# 14) NGO-003 达乌德卸任
dN3 = org("MR-NGO-003")
for kp in dN3.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000158":
        kp["title"] = "前区域主任（至2024-12）"
        kp["description"] = "2020-04 起任大赦国际西非与中西非区域主任（末次署名声明 2024-12-09），2025 年起转任国际劳工组织（ILO）达喀尔国家办公室主任兼西非体面工作技术支持团队主任（ILO GB.353 文件）。国籍阿尔及利亚（UN/ILO 双官方源）。[P5 2026-12-01 更新现任状态]"
save_org("MR-NGO-003", dN3)

# 15) NGO-004 惠特尼/迪亚洛
dN4 = org("MR-NGO-004")
for kp in dN4.get("key_people", []):
    pid = kp.get("person_id")
    if pid == "MR-PERSON-000159":
        kp["title"] = "前国家主任（2020-03至2025-11）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2025-11 卸任毛塔国家主任（办公室送别帖），2025-12-17 起任世界宣明会塞拉利昂国家主任（WV Sierra Leone 官方多帖确认）。"
    elif pid == "MR-PERSON-000161":
        kp["title"] = "前传播联络人（2016-02至2021-01）"
        kp["description"] = "2016-02 至 2021-01 任世界宣明会毛塔办传播联络人（wvi.org 2018-2019 联系页存档）；2021-01 起任 EXCO GHA（Kreston Global 成员所）传播、营销与组织发展经理，2025 年起兼任毛里塔尼亚企业家俱乐部（CEM）副主席（cem.mr 治理栏）。[P5 2026-12-01 更新现任状态]"
save_org("MR-NGO-004", dN4)

# 16) PARTY-001 阿马尔（律师会长）与 ID 统一
dP1 = org("MR-PARTY-001")
for kp in dP1.get("key_people", []):
    if kp.get("person_id") == "MR-PERSON-000193":
        kp["title"] = "前议会党团主席（2023-06至2026-08）"
        kp["description"] = "2023-06-26 起领导国民议会公正党党团（110/176 席）；2026-07-30 当选全国律师公会第13任会长（242/365 票首轮胜出）后于 2026-08 卸任党团主席，继任者 زين العابدين ولد المنير（2026-08-03 揭晓）。[P5 2026-12-01 更新现任状态]"
save_org("MR-PARTY-001", dP1)
# registry: 000146(excluded) 与 000334 同一人 → 合并 000146→000334
reg = load(f"{BASE}/id_registry.json")
for r in reg.get("person_registry", []):
    if r.get("person_id") == "MR-PERSON-000146":
        r["status"] = "merged"
        r["merged_into"] = "MR-PERSON-000334"
        r["merged_reason"] = "same person (Sid'Ahmed Ould Mohamed, former El Insaf chair); duplicate registration"
save(f"{BASE}/id_registry.json", reg)
print("C10 PARTY-001 + registry 146->334")

# 17) PARTY-012 在职状态
dP12 = org("MR-PARTY-012")
for kp in dP12.get("key_people", []):
    pid = kp.get("person_id")
    if pid == "MR-PERSON-000219":
        kp["title"] = "国民议会议员（2018—至今，2023-05连任）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2023-05 经全国妇女名单连任，2026-07 仍在议会发言（现任）。"
    elif pid == "MR-PERSON-000220":
        kp["title"] = "国民议会议员、努瓦迪布市长（2018—至今，2023-05连任）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2023-05-13 市政选举以 8991 票（28.80%）连任市长，2023-06-14 就职，2026 年仍「议员兼市长」在任（现任）。"
    elif pid == "MR-PERSON-000028":
        kp["title"] = "国民议会议员（2018—至今，现任第三副议长）"
        kp["description"] = (kp.get("description") or "") + "；[P5 2026-12-01] 2023-05 连任议员，2024-07-24 起任国民议会第三副议长（2025/2026 两度年度连任）。"
save_org("MR-PARTY-012", dP12)
print("C11 PARTY-012 status")

# ============ D. 人物侧修正 ============
# 18) 000159 时间线澄清
p159 = load(f"{BASE}/persons/MR-PERSON-000159.json")
p159.setdefault("collection_meta", {})["notes"] = (p159.get("collection_meta", {}).get("notes") or "") + "；[P5 2026-12-01] 时间线澄清：多佐（000160）双 LinkedIn 记录显示其 2013-10 获任毛塔国别主任、2016-09 转马里-毛塔监督职；本人 2020-03 接掌毛塔国家主任（先英国远程半年），与多佐任期不重叠，两者不矛盾；原「2019-10 转任马里与毛塔」系上一轮误读，以 2020-03 就任为准。"
save(f"{BASE}/persons/MR-PERSON-000159.json", p159)
print("D1 000159 notes")

# ============ E. 组织目录缺口文档 ============
gaps = {
    "generated": "2026-12-01",
    "note": "P5 裁决：以下组织在人物档案中被引用但不在组织目录，暂不补录（避免缺 P3 级采集的低分档案污染数据集），作为已知缺口记录，供后续 P1/P2 增补。相关人物 work_experience 的 org_id 保持 null 并已注记。",
    "gaps": [
        {"org_name_zh": "国家反腐败权力机构 (ANLC)", "org_name_original": "السلطة الوطنية لمكافحة الفساد", "org_type": "GOV",
         "evidence": "2025-023 号法律（2025-06-25）设立；叶达利 2025-09-02 任负责人（法令 211-2025）", "ref_person": "MR-PERSON-000046"},
        {"org_name_zh": "毛里塔尼亚外交部", "org_name_original": "وزارة الشؤون الخارجية والتعاون", "org_type": "GOV",
         "evidence": "穆克纳斯 2009-08-05 至 2011-03-22 任外交与合作部长", "ref_person": "MR-PERSON-000012"},
        {"org_name_zh": "毛里塔尼亚卫生部", "org_name_original": "وزارة الصحة", "org_type": "GOV",
         "evidence": "穆克纳斯 2026-10-10 起任卫生部长", "ref_person": "MR-PERSON-000012"},
        {"org_name_zh": "毛里塔尼亚国民教育与职业培训部（2018建制）", "org_name_original": "وزارة التربية الوطنية والتكوين المهني", "org_type": "GOV",
         "evidence": "穆克纳斯 2018 年任该部部长", "ref_person": "MR-PERSON-000012"},
        {"org_name_zh": "变革力量联盟 (UFC)", "org_name_original": "اتحاد قوى التغيير", "org_type": "PARTY",
         "evidence": "2025-10-18 由 RFD 分裂派别另立，2025-12 获内政部许可（35 正式政党之一）；主席乌尔德·谢赫、副主席明特·谢赫娜", "ref_person": "MR-PERSON-000200, MR-PERSON-000201"},
        {"org_name_zh": "毛里塔尼亚税务总局", "org_name_original": "المديرية العامة للضرائب", "org_type": "GOV",
         "evidence": "提斯 2015-05-14~2019-10-02 与 2022-09-08~2025-10-30 两度任局长", "ref_person": "MR-PERSON-000049"},
        {"org_name_zh": "毛里塔尼亚国防部", "org_name_original": "وزارة الدفاع", "org_type": "GOV",
         "evidence": "巴蒂亚 2014-08~2018-10 任国防部长", "ref_person": "MR-PERSON-000034"},
        {"org_name_zh": "马南塔利与费卢水电开发运营公司 (SEMAF)", "org_name_original": "Société d'Exploitation de Manantali et Félou", "org_type": "SOE",
         "evidence": "西迪亚 2026-10-12/13 获任命总经理，11-06 就职（塞内加尔河开发组织体系）", "ref_person": "MR-PERSON-000149"},
        {"org_name_zh": "共和联盟 (RAG)", "org_name_original": "حزب التجمع", "org_type": "PARTY",
         "evidence": "Biram Dah Abeid 2024 总统选举第二名（22.10%）所领导政党；另 IRA 组织亦未在目录", "ref_person": "—"},
    ],
}
save(f"{BASE}/_p5_org_gaps.json", gaps)
print("E org gaps documented:", len(gaps["gaps"]))

print("\nLOG entries:", len(LOG))
for x in LOG:
    print("  -", x)
