# 第五阶段实验数据与复现

从仓库根目录运行下方命令。要求已按前阶段指引生成活动仿真和 13 个算法发布包。网络实验用活动集中下课结果和已验证的 R32 基线。发布只写入 `frontend/public/data/experiments/1.0.0`，保留原 `data/zigzag` 目录。可用 `--public` 和 `--output` 指定隔离目录。若发布同一版本，摘要内容必须一致。

```powershell
.\.venv\Scripts\python.exe -m scripts.stage05 stagger
.\.venv\Scripts\python.exe -m scripts.stage05 networks
.\.venv\Scripts\python.exe -m scripts.stage05 publish
```

- `networks.json` 含场景版本、种子、输入与配置摘要、候选、各范围瓶颈距离、推荐、规模、时间与时长分布。持续时长按数学层的半采样间隔换算，序列末尚存区间按右删失计。分段结果用于对照，禁止跨段连接路径。端点和接触记录为原始逐帧输入统计，窗口结构指标按 r=32，扫描时间不含彩色求解和发布。
- `zigzag/index.json` 记录新增预计算组合，每一份使用[原 ZigzagNetVis 伴随表](ALGORITHM_DATA_GUIDE.md)。浏览器对照活动场景、数据版本、输入摘要、食堂及节点口径后才提供该组合。年级与时段的交叉组合尚未计算。
- `stagger.json` 汇总两个食堂、完整午餐范围。峰值在场是同刻两食堂之和的最大值。平均、中位数、最近秩 P90 按已开始服务者的最终一次排队统计。累计排队合计完成、取消以及截至仿真终点仍在排队的观察时间。找座至就座取完成该过程的学生，包含走动。实际座位队列以 `waiting-seat` 采样数乘 20 秒，满座时长在食堂级按左采样累计并排除终点帧，最高占用率取两个食堂所有帧的最大单食堂比例。接触记录按同楼层同帧无向边累计，同一对学生可跨帧重复。
- 同种子配对校验配置、几何、学生属性、窗口与座位输入。服务时长按开始取餐至开始找座，记录共同完成服务者的选窗和耗时差异。新增种子的轨迹仅在生成进程中用于聚合。

PrimarySchool 的代表性曲线对照可用以下命令复现，输入与参考均为项目本地保存的论文材料。输出留在本地结果目录。

```powershell
.\.venv\Scripts\python.exe -m scripts.compare_primary_school .npm-cache/stage03-reference/PrimarySchool.dat ../ZigzagNetVis-Reproduction/results/algorithm/primary-school data/results/stage05/primary-school.json
```

[第五阶段报告](STAGE_05_REPORT.md)
