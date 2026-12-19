# 加蓬（GA / Gabon）采集收尾报告（2026-12-20）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors、KP 404 条全链接、name_zh 全齐），本轮为收尾清理。

## 数据面

- `output/ga/2026-12-17`：人物 198→197（1 骨架降级删除）、组织 71
- registered-no-profile 381 条按验收口径保留

## 各项处理

### 1. 字段规范（PHASE 1）
- 285 处修复（`country` 折叠 147、schema 外字段 21、key_people 清理 117）

### 2. ID 关联（PHASE 4）
- 错链置空 **45**；宽松扫描甄别：**1 条精确误杀已恢复**（GA-PERSON-000001 家庭成员「齐塔·奥利吉·恩圭马 (Zita Oligui Nguema)」→ GA-PERSON-000303，全名精确）
- 12 条宽松命中全部保持置空（联合国↔联合国中非区域办、道达尔↔道达尔能源加蓬、党青年联盟↔党本部、宪兵调查总局↔宪兵等——子机构/母公司/历史实体，按既定口径）
- KP 404 条采集期全链接 ✓

### 3. 骨架画像（方案 A）
- 1 个骨架降级：引用置空 4 处、registry deprecated 1、备份至 `output/_id_audit/skeleton_downgrade_backup/ga/`

### 4. 头像
- 全量 238 张从零下载（首轮网络抖动全挂后慢速配方重跑）
- **最终 169/238（71%）**、死路径 0、Wikimedia 全部清零
- 剩余 23 张全部为加蓬政府/机构站（aninf/国民议会/参议院/budget.gouv.ga 等）+ 5 杂项——毛里塔尼亚同款境外封锁模式
- 清单：`output/_id_audit/ga_avatar_final_missing.json`

### 5. 收尾验证
- **strict 0 errors**（269 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0

## 提交

- data(ga): final cleanup per SOP
- 已推送远端
