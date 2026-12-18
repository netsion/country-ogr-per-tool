# 委内瑞拉（VE / Venezuela）采集收尾报告（2026-12-18）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors、KP 533 条全链接、name_zh 全齐），本轮为收尾清理。

## 数据面

- `output/ve/2026-12-09`：人物 254→250（4 骨架降级删除）、组织 139
- registered-no-profile 517 条按验收口径保留

## 各项处理

### 1. 字段规范（PHASE 1）
- 316 处修复（`country` 折叠 123、schema 外字段 26、key_people 清理 167）

### 2. ID 关联（PHASE 4）
- 错链置空 **33**（untracked 无基线，宽松扫描 64 命中 + 括号原文精确匹配二次甄别）
- **10 条误杀已恢复**（括号原文与画像声明名称/别名规范化全等）：
  - 全国代表大会/国会 (Asamblea Nacional de Venezuela / Congreso Nacional) → GOV-014（6 条，含国会历史别名）
  - 《宇宙报》(El Universal) → VE-MEDIA-007
  - 家庭成员 路易斯·曼努埃尔·法里亚斯 → VE-PERSON-000215（全名精确）
  - 家庭成员 阿尔韦托·C·福尔默 (Alberto C. Vollmer) → VE-PERSON-000001（本人）
- 保持置空：制宪大会 ≠ 全国代表大会（历史实体不同）、子公司/基金会 ≠ 母公司（Banesco USA、Bandes Uruguay、西斯内罗斯基金会等）、大学下属院系/研究中心、银行业协会 ≠ 银行
- KP 533 条采集期全链接 ✓

### 3. 骨架画像（方案 A）
- 4 个骨架降级：引用置空 9 处、registry deprecated 4、备份至 `output/_id_audit/skeleton_downgrade_backup/ve/`

### 4. 头像
- 176 张采集期已在盘；两轮慢速补下共 **133 张**（一轮 124 + 二轮 60 分钟冷却后 12）
- **最终 309/325（95%）**、死路径 0
- 新代理后补扫，**最终 314/325（97%）**；剩余 5 张委国死站（inti.gob.ve SSL、tsjlegitimo 403、chevron 等）
- 清单：`output/_id_audit/ve_avatar_final_missing.json`

### 5. 收尾验证
- **strict 0 errors**（388 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0
