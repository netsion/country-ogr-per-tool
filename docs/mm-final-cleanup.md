# 缅甸（MM / Myanmar）采集收尾报告（2026-11-30）

按 dataset-finalization-sop.md 执行。数据由采集会话完成（含 P4 质量轮、P5 头像+社交回填），本轮为收尾清理。

## 数据面

- `output/mm/2026-11-27`：人物 195→192（3 骨架降级删除）、组织 138
- 采集会话已提交 P4/P5 轮（name_zh 补齐、外文污染清理、44/44 头像+社交任务）

## 各项处理

### 1. 字段规范（PHASE 1）
- 62 处修复（org_id_note→note 迁移 37、key_people 多余字段 25）

### 2. ID 关联（PHASE 4）
- 幽灵 ID 置空 0
- 错链置空 6，其中 **2 条经人工核对为匹配器误杀已恢复**：
  - MM-PERSON-000674「边境地区与少数民族发展事务部」→ MM-GOV-019（全称↔简称）
  - MM-PERSON-000052「缅甸民族院」→ MM-GOV-004（采集器书面约定两院挂联邦议会条目）
- 保留置空 4 条（SAC 主席办公室两部≠总统府、Thu 贸易公司≠图集团、旧电力部≠电力和能源部）
- registered-no-profile 301 条按验收口径保留
- key_people 601 条采集期全链接（0 悬空）

### 3. 骨架画像（方案 A）
- 3 个骨架（804/820/821 一批）降级：引用置空 7 处、registry 移 deprecated 3 条、备份至 `output/_id_audit/skeleton_downgrade_backup/mm/`

### 4. 头像
- minio-store 误清事件波及 MM（P5 下载的图未上传远端即被删）：死路径置空 33
- 直连+代理下载 101 张
- **浏览器会话二次抢救 63 张**：Wikimedia 58（含 12–15MB 原图 8 张、页面 DOM 解析 3 张）、og:image 5（mnhrc/irrawaddy/archive 等）
- 最终在盘 164 张、死路径 0
- **8 张确认无解**：6 张缅甸政府站站点不可达（mora/construction/most/moh/constitutionaltribunal/firstprivatebank）、2 张源本身就是无图维基文章页（PARTY-008、SOE-003，采集时录错源）
- 清单：`output/_id_audit/mm_avatar_missing.json`、`mm_avatar_stragglers.json`

### 5. 校验规则修正
- validator 的 key_people 规则（person_id 为空即 ERR）与方案 A 冲突：按用户验收口径（没有注册 ID 可接受）放宽为**有 name 无 person_id → WRN**，空条目仍 ERR
- 此修正同时清零了此前 7 个降级数据集的隐性错误（BD 608→0、EG 227→0 等）

### 6. 收尾验证
- **strict 0 errors**（330 文件）
- 名称索引重建 4,616 条
- registry 碰撞 0、重复 QID 0

## 提交

- data(mm): final cleanup per SOP
- 已推送远端
