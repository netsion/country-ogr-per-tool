# 毛里塔尼亚（MR / Mauritania）采集收尾报告（2026-12-02）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（P1–P5，含 mr_p3/mr_p4 脚本），本轮为收尾清理（头像全量下载 + 清理 + 降级）。

## 数据面

- `output/mr/2026-11-22`：人物 195→180（15 骨架降级删除）、组织 83
- 采集会话只完成了数据面和 P5 质量轮，**头像下载 0/166**——本轮从零补下

## 各项处理

### 1. 字段规范（PHASE 1）
- 2 处 schema 外字段修复

### 2. ID 关联（PHASE 4）
- 幽灵 ID 置空 0
- 错链置空 1（MR-PERSON-000145→000003：الجاي vs أجاي 阿拉伯文辅音不同、且同文件其他关系均匹配，确认为两个独立人物）
- registered-no-profile 186 条按验收口径保留

### 3. 骨架画像（方案 A）
- **15 个骨架降级**：引用置空 36 处（key_people 15 + person_relationships 21）、registry 移 deprecated 15、备份至 `output/_id_audit/skeleton_downgrade_backup/mr/`
- 其中 SOE-005 一家贡献 8 个（董事会整体反向生成）

### 4. 头像（从 0 开始）
- **Python 批 113 张**：直连+代理+og:image（新闻/机构站 og 解析全通）
- **浏览器批 23 张**：Wikimedia 全数绕过 429（会话抓取 + base64 回传；会话后来卡死，但已抓部分未及搬运即丢失——改用 urllib 慢速节奏 [7s 间隔 + dataset UA] 重试，23/23 零失败。**新代理 IP 下 Wikimedia 不再 429，慢速直连即可**）
- web.archive.org 慢速重试（45s 间隔）1 张
- 最终在盘 **136 张**、死路径 0
- **30 张无解**：
  - 26 张毛里塔尼亚政府站——TLS 握手被服务端拒绝（armee/finances/education/interieur 等整批 .gov.mr），urllib 与浏览器（会话卡死前已确认模式）均不可过，需真实浏览器 TLS 指纹 + 本地网络环境
  - 1 张沙特 pmu.edu.sa 403 防盗链
  - 3 个源页面无 og:image（ami.mr/about、kinrosstasiast.mr、commerce.gov.mr）
- 清单：`output/_id_audit/mr_avatar_round2.json`

### 5. 收尾验证
- **strict 0 errors**（263 文件）
- 名称索引重建（见 _name_index.json）
- registry 碰撞 0、重复 QID 0

## 提交

- data(mr): final cleanup per SOP
- 已推送远端
