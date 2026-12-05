# 巴勒斯坦（PS / Palestine）采集收尾报告（2026-12-05）

按 dataset-finalization-sop.md 执行。采集会话完成了数据面与画像（含逐字段考据注记），但未做 ID 关联与头像，本轮补齐。

## 数据面

- `output/ps/2026-11-28`：人物 170→168（2 骨架降级删除）、组织 116
- strict 初始 163 errors → 0

## 各项处理

### 1. 字段规范（PHASE 1）
- 482 处修复：
  - work_experience `country` 字段 107 处折叠进 note
  - `source_note`/`org_id_note` 等迁移 257 处
  - key_people 多余字段 114 处
  - 顶层 `military_rank_note` 4 处归档至 collection_meta.notes（军衔考据带来源，信息无损）

### 2. ID 关联（PHASE 4）
- 幽灵 ID 置空 0、错链置空 2（均为骨架引用，随后随骨架降级统一处理）
- registered-no-profile 22 条按验收口径保留

### 3. key_people 链接（补采集期欠账）
- 577 条中 497 条悬空 → **链接既有画像 174 条**，歧义 1 条，322 条无画像匹配留空（Plan A 口径：姓名/职务保留在组织条目中，不生成骨架）

### 4. 骨架画像（方案 A）
- 2 个既有骨架降级：引用置空 5 处、registry deprecated 2、备份至 `output/_id_audit/skeleton_downgrade_backup/ps/`

### 5. 头像
- 采集会话已在盘 135 张，本轮**慢速 urllib + og:image 补下 84 张**（Wikimedia 71 张直链在新代理 IP 下零 429）
- PS-GOV-006 特殊修复：Wikimedia SVG 缩略图尺寸参数不在白名单，换 250px 标准尺寸解决
- 最终在盘 **219 张**、死路径 0
- **5 张无解**（PS-ACAD-013/GOV-026/GOV-034 404、GOV-007 SSL 握手拒、PERSON-000123 403）
- 清单：`output/_id_audit/ps_avatar_missing.json`

### 6. schema 深度清理（本数据集特有）
- 采集 agent 在顶层存了大量逐字段考据注记（`name_note`/`profile_note`/`works_note` 等十余种，共 1,311 处）→ 全部带字段名前缀归档至 `collection_meta.notes`，信息无损
- person_relationships `note` → `notes`（schema 字段名）17 处
- 重复 QID 2 组（同人转写变体）：Q22947742 萨比赫·马斯里（保留 000072，000050 置空并并入别名）、Q130342141 阿姆贾德·沙瓦（保留 000104，000155 置空并并入别名）

### 7. 收尾验证
- **strict 0 errors**（284 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0

## 提交

- data(ps): final cleanup per SOP
- 已推送远端
