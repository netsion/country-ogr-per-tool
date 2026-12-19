# 南非（ZA / South Africa）采集收尾报告（2026-12-20）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成，本轮为收尾清理。

## 数据面

- `output/za/2026-12-18`：人物 197、组织 106
- 残留 `.inflight` 标记（0 字节，12-18 陈旧产物）已清除
- registered-no-profile 518 条按验收口径保留（注册池大）

## 各项处理

### 1. 字段规范（PHASE 1）
- **149 条顶层逐字段考据注记**归档至 `collection_meta.notes`（含 name_zh_note/birth_date_note 等十余种）
- 1 处顶层 `completeness_score` 漂移归位、1 处 `country` 折叠、5 处 schema 外字段、key_people 清理 41

### 2. validator 修正
- `name_local` 字段：非严格白名单已允许但严格 SCHEMAS 集缺失（validator 自相矛盾）——已补一致（92 处错误随之清零）

### 3. ID 关联（PHASE 4）
- 错链置空 **29**；宽松扫描 16 命中经人工甄别**全部为误恢复并已回退**——南非"Department of Health"类名称极度相似（省厅 vs 国家部委仅差省份前缀），子串匹配规则在本国失灵，已改用严格全等规则（复扫 0 恢复，即无可恢复项）
- 教训入库：**国家名制度性相似（省/联邦制）时，恢复规则必须全等**，子串规则会系统性误判
- KP 494 条采集期全链接 ✓

### 4. 头像
- 全量 297 张从零下载
- 首轮全挂（网络抖动窗口），慢速配方补下 **264 张**（含 172 张孤儿文件对账补挂——下载成功但 JSON 引用更新未持久化的文件全部找回）
- **最终 264/297（89%）**、死路径 0
- 剩余 32 张：南非机构站（宪法法院 concourt/国会 ancparliament/parliament.gov.za/gov.za 系）对境外 IP 全封锁 + IOL/MTN 等杂项，两轮均不可过
- 清单：`output/_id_audit/za_avatar_final_missing.json`

### 5. 收尾验证
- **strict 0 errors**（303 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0

## 提交

- data(za): final cleanup per SOP
- 已推送远端
