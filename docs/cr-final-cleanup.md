# 哥斯达黎加（CR / Costa Rica）采集收尾报告（2026-12-16）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成，本轮为收尾清理。

## 数据面

- `output/cr/2026-12-09`：人物 198（0 骨架）、组织 66
- strict 初始 17 errors → 0

## 各项处理

### 1. 字段规范（PHASE 1）
- 451 处修复：
  - `country` 字段折叠 179
  - key_people `notes` → description 折叠 8
  - education 各类注记（start/end/org_id_note、遗留 org_id）折叠 5
  - person_relationships `note` → `notes` 1、work_experience `description_note` 1
  - schema 外字段 52、key_people 清理 31
  - **152 个文件的顶层逐字段考据注记**归档至 `collection_meta.notes`（PS/SY 同款采集行为）

### 2. ID 关联（PHASE 4）
- 错链置空 **8**（untracked 无基线，宽松匹配反向扫描 40 命中逐条甄别）
- **1 条误杀已恢复**：000262 公共安全部派出所所长 → CR-GOV-004（精确同部）
- 甄别排除典型陷阱：000217 父亲「René Picado **Esquivel**」≠ 000215（其兄弟 René Picado **Cozza**，已正确链接），父子实为两人
- 其余保持置空：子公司 ≠ 母公司（BN/BAC/BCR 系）、大学下属中心 ≠ 大学本部、总检察院 ≠ La República 报社（子串撞车）、合并雇主串
- KP 74 条悬空全部指向 registered-no-profile 人物（253 条池），按口径留空

### 3. 头像
- 全量 226 张从零下载
- 首轮快速扫触发 Wikimedia 429（浏览器 UA 无节奏），全挂
- 冷却 10 分钟后慢速配方（dataset UA + 7s 间隔）救回 180 张
- 二轮（40 分钟冷却 + 16 秒慢速）再救 11 张，**最终 191/226（85%）**
- 新代理补扫后 **最终 197/226（87%）**；剩余 29 张（Wikimedia 24——多国累计下载致新 IP 也进入深度 429，隔夜冷却后重跑 `scripts_tmp/cr_avatar_retry.py` 续传 + 哥国机构站死链 5）
- 清单：`output/_id_audit/cr_avatar_final_missing.json`

### 4. 收尾验证
- **strict 0 errors**（264 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0（registered-no-profile 253 条按口径保留）

## 提交

- data(cr): final cleanup per SOP（二轮头像完成后补终数提交）
