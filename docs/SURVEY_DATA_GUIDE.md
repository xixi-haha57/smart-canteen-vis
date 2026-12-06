# 真实校园问卷与问卷引导仿真

调查于 2026-12-04 获得 80 份学生自报答卷。以原始 Excel 逐题复算，报告用来确认选项和适用样本口径。网页读取 `frontend/public/data/survey/campus_dining_survey_summary.json`，用共享 Schema 校验结构，并检查人数、分母、单选合计及百分比。Excel 和 DOCX 保存在 Git 忽略的 `data/raw/survey/`。网页发布仅包含聚合值。

单选题与多选题按全部 80 份答卷计算，多选比例相加可能超过 100%。最近一次高峰经历中，等待至少 10 分钟的人数按环节分别是排队至点餐或付款 **45/80**、点餐后等待取餐 **41/79**、找空闲座位 **15/74**。79 和 74 排除了各自不适用的答卷。大三占样本 87.5%，样本描述仅适用于受访者。错峰参考比例 40% 来自多选题中 32 人勾选愿意提前或推迟。

| 数据来源 | 来源标识 | 适用范围 |
| --- | --- | --- |
| 真实问卷自报 | 调查 JSON `source_type: survey` | 学生体验、痛点和意愿 |
| 原四场景 | 清单 `source: synthetic` | 已发布仿真及原五种子实验 |
| 问卷引导场景 | 清单 `source: survey-informed-synthetic` | 合成学生、设施和行为 |
| 未来实地监测 | 保留独立来源标识 `field-monitoring` | 尚无采集或发布接口 |

## 仿真模型与假设

`survey_informed_lunch` 复用单层模拟布局、空间邻近接触、校验及精确 H₀。设施使用模拟食堂 1，300 名合成学生、大一至大三等权、12 个模拟窗口、120 个模拟座位、20 秒采样。调查并未测量真实布局、容量或服务速度。问卷中的真实楼层名称仅用于调研图表。跨楼层和跨食堂迁移没有纳入本模型。

六个午餐多选人数 **9、28、43、30、20、6** 是生成到达区间的相对权重，开口区间分别取 10:50–11:00 和 13:00–13:30。生成时段内均匀取秒。模拟错峰参与概率默认 0.4，参与者向前或向后移 10 分钟，并受仿真边界约束。默认设置可由传给 CLI 的 JSON `surveyProfile` 覆盖，如 `"surveyProfile":{"participationShare":0.3}`。

菜品选择频数映射到米饭热餐、粉面和轻食三种现有模拟窗口。热餐合并自选套餐、盖饭炒饭、麻辣烫香锅、地方特色和快餐小吃。消费区间的代表预算及模拟价格进入窗口评分，价格是模型假设。最长可接受等待量表以代表值 300、450、750、1050、1350 秒映射到等待敏感度。拥挤时同楼层改窗的 51/80 用于抽取愿重选人群。合成学生抵达队首入口前，如估计排队与服务合计超过个人阈值，且另一个窗口至少少 30 秒，可重选。后续队列仍按 FIFO。

| 时间指标 | 仿真口径 |
| --- | --- |
| 实际排队等待 | 加入队列至开始服务 |
| 模拟服务时长 | 开始服务至取餐完成、进入找座 |
| 点餐后取餐等待 | 未单独建模，模拟服务覆盖合并环节 |
| 找座至就座 | 取餐完成至开始就餐，含走动 |
| 问卷可接受最长等待 | 排队至取餐的自报阈值，用作建模参考 |

`--survey-pressure` 在独立输出目录提高假设服务时长 50%，供敏感性检验。该参数不拟合问卷的最终比例。

## 复现与发布

在仓库根目录运行，已有正式活动目录使用相同版本与相同内容可安全复验。

```powershell
$py = '.\.venv\Scripts\python.exe'
$xlsx = Get-ChildItem data/raw/survey -Filter '*.xlsx' | Select-Object -First 1
& $py -m scripts.audit_survey $xlsx.FullName frontend/public/data/survey/campus_dining_survey_summary.json
& $py -m scripts.simulate generate --scenario survey_informed_lunch --output data/processed/survey
& $py -m scripts.simulate validate --scenario survey_informed_lunch --output data/processed/survey
& $py -m scripts.simulate publish --scenario survey_informed_lunch --output data/processed/survey
& $py -m scripts.zigzag generate --scenario survey_informed_lunch --canteen sim-c1 --mode paper --resolutions 2:90:4
& $py -m scripts.zigzag validate --scenario survey_informed_lunch --canteen sim-c1 --mode paper --resolutions 2:90:4
& $py -m scripts.zigzag publish --scenario survey_informed_lunch --canteen sim-c1 --mode paper --resolutions 2:90:4
```

新场景使用种子 42，扫描 23 个候选，发布 r=38 与 r=90 的彩色成员。r=10、18 的推荐峰值保留数学条形码与快照，成员模式降级。四个原场景及五种子实验输入和结论继续保留。成员可按[交付指南](MEMBER_HANDOVER.md)接入。

| 本地仿真校验 | 基础配置 | 服务时长 ×1.5 |
| --- | ---: | ---: |
| 峰值在场 | 62 | 63 |
| 平均实际排队（秒） | 11.54 | 18.26 |
| P90 实际排队（秒） | 53 | 74 |
| 逐帧接触记录 | 21,771 | 21,995 |
| 模拟成功调整到达时刻 | 113 | 113 |

两个配置均通过行为、守恒和接触空间校验。基础配置与压力配置均未触发超阈值的到达入口重选。另在受控长队下确认愿重选的合成学生会改选较短的可用队列。压力结果只用于本地验证。基础配置默认峰值为 11:53:20。数据包更新前，原交付包的既有数据逐字节核对一致，仅场景及算法索引新增引用。
