# 阿塞拜疆（AZ / Azerbaijan）采集收尾报告（2026-12-19）

按 dataset-finalization-sop.md 执行。数据面由采集会话完成（strict 初始即 0 errors、KP 529 条全链接、name_zh 全齐），本轮为收尾清理。

## 数据面

- `output/az/2026-12-14`：人物 358→357（1 骨架降级删除）、组织 96
- registered-no-profile 345 条按验收口径保留（注册池大）

## 各项处理

### 1. 字段规范（PHASE 1）
- 320 处修复（`country` 折叠 111、schema 外字段 22、key_people 清理 101、关系 note→notes 8）

### 2. ID 关联（PHASE 4）
- 错链置空 **110**（untracked 无基线，采用两段式甄别：宽松扫描 + 括号原文精确匹配）
- **44 条精确匹配误杀已恢复**（关系描述与目标画像职位交叉核验 100% 吻合——Trend/APA/Report 通讯社领导层、边防局长、总统/总理/各部长等著名人物，断裂原因系采集后期修剪人物致 ID 变幽灵）
- 6 条**显式从属标记错链**回退（「内阁下属管理局」「央行下属金融监测局」等挂到母机构本体，系恢复规则误伤）
- 118 条采集期自带的**复合实体链接**（国民议会机关→国民议会、物理研究所→国家科学院等）经审计为采集期固有模式，予以保留
- KP 529 条采集期全链接 ✓

### 3. 骨架画像（方案 A）
- 1 个骨架降级：引用置空 1 处、registry deprecated 1、备份至 `output/_id_audit/skeleton_downgrade_backup/az/`

### 4. 头像
- 300 张采集期已在盘；三轮慢速配方补下共 **114 张**（换代理后两轮 115+117，含孤儿文件对账回收 67——被中断的后台任务已下载但 JSON 引用未更新，全部补挂）
- **最终 414/430（96%）**、死路径 2（源文件已消失）
- 剩余 14 张：AZ 本地站点死链（kapitalbank/report.az/vhp.az 等页面型源）+ 少量 Wikimedia 429 尾巴（重跑 `scripts_tmp/az_avatar_retry.py` 自动续传）
- 清单：`output/_id_audit/az_avatar_final_missing.json`

### 5. 重复 QID
- 4 组（法里德·盖伊博夫部长、沙欣·巴吉罗夫海关主席、达格贝伊·伊斯马伊洛夫 AZERTAC 副董、马廷·艾努拉耶夫 AIH 执行主席——均为转写变体双重收录）：保留信息更全档案，另一档 QID 置空并备注指向主档

### 6. 收尾验证
- **strict 0 errors**（454 文件）
- 名称索引重建
- registry 碰撞 0、重复 QID 0（4 组已裁决）

## 提交

- data(az): final cleanup per SOP（二轮头像完成后补终数提交）
