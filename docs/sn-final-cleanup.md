# 塞内加尔（SN / Senegal）采集收尾报告（2026-12-09）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors），本轮为收尾清理。

## 数据面

- `output/sn/2026-12-05`：人物 197→194（3 骨架降级删除）、组织 121
- registered-no-profile 497 条按验收口径保留（注册池大、画像率低是本数据集特点）

## 各项处理

### 1. 字段规范（PHASE 1）
- 402 处修复：`country` 字段折叠 244、schema 外字段迁移 88、key_people 清理 70

### 2. ID 关联（PHASE 4）
- 错链置空 **53**（SN 为 untracked 无基线，宽松匹配反向扫描复核 26 命中，逐条人工甄别）
- **3 条误杀已恢复**：
  - 000034 家庭成员 Karim Wade → SN-PERSON-000397（PDS 副秘书长/前部长/1968 生全部吻合）
  - 000210 工作经历 谢赫·安塔·迪奥普大学 → SN-ACAD-001（精确同校）
  - 000014 工作经历 → SN-INTL-005（IDEP 即联合国经济发展与规划研究所达喀尔本部）
- 其余 23 命中甄别为误报或按先例保持置空（子公司≠母公司、历史部会≠现政府部会、Alioune≠Aliou、跨国人名等）
- registered-no-profile 按验收口径保留

### 3. key_people 链接
- 510 条中 269 条悬空 → 链接既有画像 **7 条**，262 条指向 registered-no-profile 人物（无画像可链）按口径留空（姓名/职务保留在组织条目）

### 4. 骨架画像（方案 A）
- 3 个骨架降级：引用置空 10 处、registry deprecated 3、备份至 `output/_id_audit/skeleton_downgrade_backup/sn/`

### 5. 头像
- 首轮撞代理抖动全挂（同 SY 模式），慢速配方重跑
- **96 直连 + 6 og:image = 102 张救回**
- 最终在盘 **261/280（93%）**、死路径 0
- 剩余 17 张：塞内加尔机构官网死链（laposte/uadb/ucad/expressotelecom 等）+ 2 个无图维基文章页
- 清单：`output/_id_audit/sn_avatar_final_missing.json`

### 6. 重复 QID
- Q117462784（能源与石油部长 Abdourahmane Diouf，El Hadji 尊称变体双重收录）：保留 000410（含 AWALE 党主席职位、comp 89），000012 QID 置空并备注，转写名并入主档别名

### 7. 收尾验证
- **strict 0 errors**（315 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0

## 提交

- data(sn): final cleanup per SOP
- 已推送远端
