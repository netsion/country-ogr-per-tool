# -*- coding: utf-8 -*-
"""P5 收尾：把 35 项待复核逐项标记裁决结果，归档 _p5_resolved.json，清空 pending。"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = "output/mr/2026-11-22"

p = json.load(open(f"{BASE}/_phase_progress.json", encoding="utf-8"))
items = p.get("p5_pending_decisions", [])

# 裁决映射：索引(0-based) -> (status, action)
DECISIONS = {
    0:  ("resolved", "GOV-019 合并入 GOV-018（同一现行数字转型部，7 处引用重定向，别名/事件并入，档案归档）"),
    1:  ("resolved", "GOV-016 姓名冲突已由 P3 代理自行修正（000087 已裁剪且 org 无残留引用），无需再动"),
    2:  ("resolved_keep", "GOV-033/GOV-034 保留为历史沿革链（034=2019-08~2020-08 中等教育部，033=2020-08 起合并建制），不合并"),
    3:  ("resolved", "GOV-032 正名为经济事务与发展部（2025-09 财政/经济拆分后现状），计划与发展部移入别名"),
    4:  ("resolved", "GOV-033 core_business 合并日期 2024-08-06 → 2020-08-09（含 notes 勘误注记）"),
    5:  ("resolved", "GOV-036 合并入 GOV-014（旅游条线 2019 以来从未独立建制，残留命名条目归档）"),
    6:  ("resolved", "GOV-026 related_entities 的 USTM 项补注「2016-07 已并入努瓦克肖特大学，终止独立实体」"),
    7:  ("resolved", "PARTY-001 founded_date 已为 2022-07-03（UPR 更名日），本项此前已修正，无需再动"),
    8:  ("resolved_keep", "PARTY-005 已按已解散实体（2023-10-19）记载正确，不动作"),
    9:  ("resolved_keep", "PARTY-007 已按已解散实体（2019-03-05）记载正确，不动作"),
    10: ("resolved", "PARTY-009 定位已为「富拉尼为主体的南部黑人少数族群政党」（core_business 明载），RAG/IRA 缺口记入 _p5_org_gaps.json"),
    11: ("resolved_keep", "PARTY-013 已按 2018-10-29 并入 UPR 的终止状态记载正确，不动作"),
    12: ("resolved", "CORP-001 总经理更替：000069 标为前总经理（2022-05~2026-11），新增 Mohamed Zehaf 总经理条目"),
    13: ("resolved", "000028/000222 已完成合并（7 组之一），本条销项"),
    14: ("resolved", "MIL-001 总参谋长就职日 2024-12-22 → 2024-12-26 宣布/12-30 交接，前任到龄退役表述补全"),
    15: ("documented", "ANLC 不在组织目录 → 记入 _p5_org_gaps.json（暂不补录，org_id 保持 null）"),
    16: ("documented", "外交部/卫生部/2018 教育与职业培训部 → 记入 _p5_org_gaps.json"),
    17: ("documented", "UFC 变革力量联盟 → 记入 _p5_org_gaps.json"),
    18: ("documented", "税务总局 → 记入 _p5_org_gaps.json"),
    19: ("documented", "国防部 → 记入 _p5_org_gaps.json"),
    20: ("resolved", "GOV-032 kp 姆海米德：删除被证伪的「2020-2023 经济事务与生产部门促进部长」段并加勘误注记"),
    21: ("resolved", "GOV-021 kp 哈比卜：title 改「前总司长（至2026-02-18）」，desc 补转任培训署副总司长与继任者"),
    22: ("resolved", "GOV-035 kp 萨菲娅：desc 补入阁时间勘误（2022-03-31 首任、四次入阁）"),
    23: ("documented", "SEMAF → 记入 _p5_org_gaps.json（SOE）"),
    24: ("resolved", "GOV-037 kp 汉达：title 改「前秘书长（2024-08至2025-05）」，desc 重写为已核实的职务链"),
    25: ("resolved", "MEDIA-003 kp 乌达：title 改「前编辑主任（至2026-08-20）」，desc 补转任特派任务专员与继任者"),
    26: ("resolved", "MEDIA-005 kp 恩迪亚耶：两处更正（同捕者为塞布特；「入选100人」改为撰稿误读更正）"),
    27: ("resolved", "NGO-003 kp 达乌德：title 改「前区域主任（至2024-12）」，desc 补 ILO 达喀尔任职与国籍更正"),
    28: ("resolved", "NGO-004 kp 惠特尼：title 改「前国家主任（2020-03至2025-11）」，desc 补塞拉利昂现任"),
    29: ("resolved", "000159 notes 补时间线澄清（与 000160 不重叠，2019-10 系误读）"),
    30: ("resolved", "PARTY-001 kp 阿马尔：title 改「前党团主席（至2026-08）」，desc 补律师会长当选与继任者；registry 000146 合并→000334"),
    31: ("resolved", "000011 继任者已为「马马杜·博卡尔·巴」（bio 明载）；PARTY-009 定位已正确——本项已满足"),
    32: ("resolved", "PARTY-012 kp：比拉勒/塔赫拉/巴哈 title 全部改为现任（2023-05 连任），并补选情/就职细节"),
    33: ("resolved", "000222→000028 合并已完成，销项"),
    34: ("resolved", "NGO-004 kp 迪亚洛：title 改「前传播联络人（2016-02至2021-01）」，desc 补 EXCO GHA/CEM 现任"),
}

resolved = []
for i, item in enumerate(items):
    st, act = DECISIONS.get(i, ("resolved_keep", "无需动作"))
    entry = item if isinstance(item, dict) else {"finding": str(item)}
    entry = dict(entry)
    entry["p5_status"] = st
    entry["p5_action"] = act
    entry["p5_date"] = "2026-12-01"
    resolved.append(entry)

json.dump({"generated": "2026-12-01", "total": len(resolved), "items": resolved},
          open(f"{BASE}/_p5_resolved.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

p["p5_pending_decisions"] = []
p["p5_completed_at"] = "2026-12-01"
p["p5_summary"] = {
    "total_items_resolved": len(resolved),
    "org_merges": ["MR-GOV-019->MR-GOV-018", "MR-GOV-036->MR-GOV-014"],
    "org_rename": ["MR-GOV-032 -> 经济事务与发展部"],
    "key_people_corrections": 10,
    "person_fixes": ["000159 notes", "registry 000146->000334"],
    "documented_gaps": 9,
    "record": "_p5_resolved.json / _p5_org_gaps.json",
}
json.dump(p, open(f"{BASE}/_phase_progress.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("resolved written:", len(resolved), "| pending cleared")
