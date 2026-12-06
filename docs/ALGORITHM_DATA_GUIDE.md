# 算法数据及联调

## 计算与发布

先按第二阶段命令生成并发布仿真活动数据。在仓库根目录运行：

```powershell
.\.venv\Scripts\python.exe -m scripts.zigzag generate --scenario class_release --canteen sim-c1 --mode presence --resolutions 2:90:2
.\.venv\Scripts\python.exe -m scripts.zigzag validate --scenario class_release --canteen sim-c1 --mode presence --resolutions 2:90:2
.\.venv\Scripts\python.exe -m scripts.zigzag publish --scenario class_release --canteen sim-c1 --mode presence --resolutions 2:90:2
```

`--canteen all` 计算全食堂范围，`--mode paper` 只使用接触端点，`--grades year1,year2` 选年级，`--start` 和 `--end` 指定闭合索引范围。`--snapshots 180,360` 选择需要完整展开的图，缺省为选定范围的首、中、末索引。计算快照统计仍覆盖全范围。已有目录可通过 `validate --bundle <目录>` 或 `publish --bundle <目录>` 校验或发布。修改计算语义时更新实现版本，改变结果修订时使用 `--version`。

计算文件默认位于 `data/results/stage03/<analysisId>/<resultVersion>/`。analysisId 来自仿真版本和相关输入文件哈希、场景、范围、节点模式、候选、快照索引及算法版本。缓存复用先校验源身份和结果。发布到 `frontend/public/data/zigzag/<analysisId>/<resultVersion>/`，再原子更新 `data/zigzag/index.json`。已发布的仿真目录和根清单保持原样。发布发生在本地静态资源目录。未来静态部署时先生成、校验和发布仿真及算法目录，再执行 Vite 生产构建。

## 接口

| 文件 | 内容 |
| --- | --- |
| `analysis.json` | 范围、候选、源仿真版本与指纹、算法实现版本、结果版本与时间基准 |
| `resolutions.json` | 相邻跨度及原始距离、时间偏移阈值、归一化分数、峰值显著性、右端推荐、条带数量和归属状态 |
| `barcodes.json` | 全部扫描尺度的数学区间，选定观察尺度的校验状态、有效成员条带和年级人数 |
| `snapshots.json` | 观察尺度下每帧节点、边和分量数，按需展开的真实节点、年级、分量、条带 ID 和窗口边 |
| `events.json` | 选定尺度的并集过渡事件，含合并、分裂、左右索引及可回溯的分量 ID |

结果伴随表由共享的 `data/zigzag.schema.json` 定义。仿真输入保持 1.2.0。所有伴随表携带同一 `analysisId`、`resultVersion`。条带 ID 在分析和尺度内解释。无法验证的成员状态使用 `unavailable`，快照条带 ID 为 null。孤立节点仍存在于快照。结构事件可用原始窗口和并集分量重建，供下一阶段展开交互。

人群演化和多尺度探索通过统一数据服务中的 `loadZigzagCatalog`、`loadZigzagTable` 读取，筛掉与活动仿真版本不同的分析。工作台按当前场景和节点模式读取 `barcodes`、`events`、`snapshots`、`resolutions`、客流预览、学生及接触表。完整在场模式额外读取 `spatialFrames` 以保留孤立节点。页面在快照提供的闭合边界内重建去重接触边，并在展示前核对网络统计、验证条带的成员集合与年级人数。年级按钮只改变高亮。标有“未发布”的节点口径没有匹配的结果组合。

同一分析可以发布更新的结果版本。第四阶段用较长求解时限重新验证集中下课、模拟食堂 1、接触端点模式。执行以下命令后重新构建前端。

```powershell
.\.venv\Scripts\python.exe -m scripts.zigzag generate --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1 --membership-time-limit 50
.\.venv\Scripts\python.exe -m scripts.zigzag validate --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1
.\.venv\Scripts\python.exe -m scripts.zigzag publish --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1
```

结果版本 1.0.1 将接触端点模式的 r=10 标为 `verified`。r=14 仍保留数学区间和快照，单帧参考 r=0 仅展示网络快照。结果目录保留旧版本，索引指向当前版本。[第三阶段报告](STAGE_03_REPORT.md) · [第四阶段报告](STAGE_04_REPORT.md)

第五阶段的年级与时段结果使用同一伴随 Schema，独立发布到 `experiments/1.0.0/zigzag`。网页根据实验索引提供预计算选项，脱离活动场景版本的作用域不可选。[实验数据与复现](EXPERIMENT_DATA_GUIDE.md)
