# 厄瓜多尔（EC / Ecuador）采集收尾报告（2026-12-18）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors、name_zh 全齐），本轮为收尾清理。

## 数据面

- `output/ec/2026-12-09`：人物 154→122（32 骨架降级删除）、组织 117
- registered-no-profile 325 条按验收口径保留

## 各项处理

### 1. 字段规范（PHASE 1）
- 383 处修复（`country` 折叠 110、schema 外字段 187、key_people 清理 86）

### 2. ID 关联（PHASE 4）
- 幽灵 ID 置空 **54**、错链置空 **15**（宽松扫描 + 括号原文精确匹配二次甄别）
- **2 条误杀已恢复**：两个文件的关系条目「娜塔莉·莫里约 (Nataly Morillo)」→ EC-PERSON-000079（规范化全等）
- 其余保持置空：半岛圣埃伦娜州立大学等子机构、市议会等

### 3. key_people 链接
- 436 条中 249 条悬空 → 链接既有画像 1 条，248 条指向 registered-no-profile 人物按口径留空

### 4. 骨架画像（方案 A）
- **32 个骨架降级**：引用置空 83 处（key_people 36、person_relationships 44、family_members 3）、registry deprecated 32、备份至 `output/_id_audit/skeleton_downgrade_backup/ec/`

### 5. 头像
- 两轮慢速补下共 **101 张**（一轮 90 + 二轮 60 分钟冷却后 11）
- **最终 194/218（89%）**、死路径 0
- 剩余 23 张（Wikimedia 二轮 429 遗留 + 厄瓜多尔站点死链），重跑 `scripts_tmp/ec_avatar_retry.py` 自动续传
- 清单：`output/_id_audit/ec_avatar_final_missing.json`

### 6. 收尾验证
- **strict 0 errors**（271 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0
