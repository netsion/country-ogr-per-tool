# 毛里塔尼亚数据集 P5 收尾报告

**数据集**：`output/mr/2026-11-22`（ISO: MR / QID: Q1025）
**收尾日期**：2026-12-02
**流水线**：P1 广度扫描 → P2 缓存/骨架 → P3 组织增强 → P4 人物增强 → P5 校验收尾

---

## 1. 总览

| 指标 | 数值 |
|---|---|
| 组织画像 | **83 个**，平均完整度 **79.7**，区间 56–96 |
| 人物画像 | **195 人**，平均完整度 **61.9**，区间 32–90；≥70 分 61 人 / 50–69 分 93 人 / <50 分 41 人 |
| 人物引文来源总数 | **2,660 条** |
| Schema 校验（--strict --cross-ref） | **0 errors** / 18 warnings |
| 索引文件 | `orgs/_index.json`（83）、`persons/_index.json`（195）、`_name_index.json`（4,100+ 条） |
| 头像 | 112 份有效图片直链（0 死链 / 0 QID 页 / 0 描述页）；83 份公开无图 |
| Wikidata QID | 34 份（P5 从 notes 回填并逐条核验 P31=Q5，2 处误配已回滚） |

**裁剪与合并记录**：P4 人物 229 → 196 目标（裁剪 29、合并 7 组重复登记），有效目标全部完成。P5 组织层合并 2 组重复目录条目（GOV-019→GOV-018、GOV-036→GOV-014），注册表 85 条 = 83 profiled + 2 merged。

---

## 2. 组织画像（83 个）

| 类别 | 数量 | 均分 | 类别 | 数量 | 均分 |
|---|---|---|---|---|---|
| GOV 政府 | 35 | 79.2 | SOE 国企 | 5 | 85.8 |
| PARTY 政党 | 15 | 75.7 | NGO | 4 | 75.5 |
| ACAD 学术 | 7 | 79.0 | CORP 企业 | 2 | 92.0 |
| FIN 金融 | 6 | 81.3 | INTL 国际组织 | 2 | 86.0 |
| MEDIA 媒体 | 6 | 82.0 | MIL 军警 | 1 | 91.0 |

完整度最低 5 个：MR-PARTY-007（56，2019 已解散）、MR-PARTY-015（59）、MR-FIN-005（64）、MR-PARTY-013（64，2018 已并入 UPR）、MR-GOV-034（65，历史实体）——均因已解散/历史建制缺乏长期档案。

## 3. 人物画像（195 人）

**字段覆盖率**：

| 字段 | 覆盖 | 字段 | 覆盖 |
|---|---|---|---|
| biography ≥200字 | 100% | political_stances ≥1 | 61% |
| person_relationships ≥1 | 99% | education ≥1 | 49% |
| major_achievements ≥1 | 93% | birth_date | 32% |
| profile 头像直链 | 57% | social_accounts ≥1 | 30% |
| contacts ≥1 | 22% | family_members ≥1 | 14% |
| wikidata_qid | 17% | | |

**评分口径说明**：人物评分权重合计 81 分，其中约 24 分（30%）落在毛里塔尼亚官员/法官/军人/国企高管普遍不公开的字段（出生信息 2、教育 8、社媒 8、家庭 3、联系方式 2、QID 1）。据「禁止编造」铁律，搜不到即留空并在各档案 `collection_meta.notes` 说明，因此 61.9 分反映的是**公开可得信息量**，而非采集完整度缺陷。同管线在加纳数据集为 82.6 分（加纳公开信息密度高得多）。

**低分 Top5**：MR-PERSON-000033（32）、000121（32，官网团队页单源）、000092（33）、000091（35）、000094（36）——后四者均为毛里塔尼亚航空高管，全球公开痕迹仅 AACO 名录一栏。

## 4. 数据质量检查（2026-11-30/12-01）

- **中文规范**：name_zh 全部含中文且无拉丁词残留；9 条 name 为拉丁文者均为外籍人士（CA/CM/DZ/GB/ZW/FR/GN/SN），符合「name 用本国官方语言」规则；7 条 work_experience.organization 无中文均为品牌豁免（Moov Africa、Carrefour Automobiles、Sterling Energy 等）；2 条（Oumar Sy、Ahmedou Cheikh Abdellahi）阿语写法无源，按铁律保留并注记
- **枚举校验**：schema 实际枚举比 rules.md 文档更宽（含 grandparent/in_law/cousin 等），扫描器误报已纠正并回滚误改
- **头像链接**：112 条逐条 curl 核验（200 + image/*），修复 4 条死链（000080→总理府官网、000133→ITU 讲者页、000088→AMI person-media、000161→改 null）
- **社媒**：47 人次两轮 8 平台 site: 检索，136 人确认无实名账号（毛塔官员普遍不用社媒，命中多为机构帖或冒名页）

## 5. 补弱轮成果（47 人次，全部 0 errors）

- 头像 **+9**（含 3 条死链替换）
- 阿语姓名 **+7**（达达赫 أحمد ولد داداه、恩格诺尔 كوديورو موسى انكنور、布阿马图 ليلى بوعماتو等）
- 社媒 **+1**（000127 农业部秘书长 LinkedIn）
- QID **+34**

## 6. P5 裁决记录（35 项全部结项）

`_p5_resolved.json` 逐项记录状态与动作。要点：

- **组织合并 2 组**：GOV-019→GOV-018（同一现行数字转型部）、GOV-036→GOV-014（旅游条线从未独立建制）
- **正名 1 项**：GOV-032 计划与发展部 → 经济事务与发展部（2025-09 财政/经济拆分后现状）
- **key_people 讹误/滞后修正 10 处**：姆海米德被证伪任职段、哈比卜转培训署、萨菲娅 2022 首次入阁、汉达职务链重写、乌达转特派任务、恩迪亚耶两处更正、达乌德转 ILO、惠特尼/迪亚洛离职、阿马尔当选律师会长、PARTY-012 三人改现任
- **元数据修正 5 处**：GOV-033 合并日期（2024-08→2020-08-09）、PARTY-001 founding、CORP-001 总经理更替、MIL-001 总参谋长就职日、GOV-026 USTM 终止实体注记
- **注册表统一**：000146（excluded）合并→000334

## 7. 已知缺口（`_p5_org_gaps.json`，9 项）

ANLC 国家反腐败权力机构、外交部、卫生部、2018 国民教育与职业培训部、UFC 变革力量联盟、税务总局、国防部、SEMAF、RAG 共和联盟——均因不在 P1 组织目录而未建 org 档案，相关人物 `work_experience.org_id` 保持 null 并已注记，供后续 P1/P2 增补。

## 8. 文件清单

```
output/mr/2026-11-22/
├── _PHASE_SUMMARY.md          # 本报告
├── _phase_progress.json       # 阶段进度（P5_complete）
├── _p5_resolved.json          # 35 项裁决全记录
├── _p5_org_gaps.json          # 9 项组织缺口
├── _p5_quality_report.json    # 质量扫描明细
├── id_registry.json           # 85 组织 + 381 人物注册表
├── _name_index.json           # 名称→ID 索引
├── orgs/                      # 83 组织画像 + _index.json
├── persons/                   # 195 人物画像 + _index.json
└── _tmp/                      # 工作文件（未入库：合并归档/PDF/中间产物）
```

**流水线脚本**：`scripts_tmp/mr_p2_audit.py`、`mr_p3_queue.py`、`mr_p3_trim.py`、`mr_p3_strip_extras.py`、`mr_p4_prep.py`、`_p5_quality_scan.py`、`_p5_apply_fixes.py`、`_p5_fix_aliases.py`、`_p5_fix_excluded_and_extras.py`、`_p5_backfill_qid.py`、`_p5_resolve_items.py`、`_p5_report.py`

## 9. 建议下一步

1. 补录 9 个缺口组织（需 P3 级采集），可显著提升 work_experience 的 org_id 关联率
2. 对 41 份 <50 分人物做第二轮阿语本地媒体深挖（边际收益递减，预期 +3~5 分）
3. 头像入库：112 条 source_url → 下载 → MinIO `popular-person-profile/mr/` 并回填 local_path/minio_path
