# 叙利亚（SY / Syria）采集收尾报告（2026-12-08）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors、KP 360 条全链接、name_zh 全齐），本轮为收尾清理。

## 数据面

- `output/sy/2026-11-28`：人物 209→208（1 骨架降级删除）、组织 126
- 残留 `.inflight` 标记（0 字节，11-28 陈旧产物）已清除

## 各项处理

### 1. 字段规范（PHASE 1）
- **1,311 条逐字段考据注记**（`*_note` 顶层字段，与 PS 同款采集行为）归档至 `collection_meta.notes`，信息无损
- 79 处 schema 外字段、135 处 `country` 折叠、key_people 多余字段 79 处

### 2. ID 关联（PHASE 4）
- 幽灵 ID 置空 0、错链置空 **36**（SY 为 untracked 无 git 基线，采用**宽松匹配反向扫描**复核：60 个宽松命中逐一甄别）
- 甄别结论：
  - **1 条误杀已恢复**：SY-PERSON-000262 关系「穆罕默德·亚辛·萨利赫」（过渡政府文化部长，2025-03-29 就任）→ SY-PERSON-000055，职位与日期完全吻合
  - 1 条排除：000153「محمد حسان قطنا」（前农业部长）≠ 000141「محمد حسن」（CF4J 董事），两个人
  - 其余保持置空：救亡政府/临时政府各部 ≠ 现过渡政府对应部（历史实体不同）、大学学院 ↔ 大学本部（NE 先例）、子串误报（"SYRIAN"/"STE" 类）
- registered-no-profile 129 条按验收口径保留

### 3. 骨架画像（方案 A）
- 1 个骨架降级：引用置空 3 处、registry deprecated 1、备份至 `output/_id_audit/skeleton_downgrade_backup/sy/`

### 4. 头像
- **216/259 在盘并已关联**（下载期间遭遇两波网络中断，含 Wikimedia 全断时段）
- 剩余 **43 张**因网络中断未完成（24 Wikimedia + 14 syrianmemory + 5 杂项），看门狗脚本已挂：网络恢复自动慢速补下（`scripts_tmp/sy_avatar_retry.py`）
- 清单：`output/_id_audit/sy_avatar_missing.json`

### 5. 收尾验证
- **strict 0 errors**（334 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0

## 提交

- data(sy): final cleanup per SOP
- 已推送远端
