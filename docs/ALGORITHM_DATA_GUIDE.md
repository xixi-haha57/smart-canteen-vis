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

人群演化和多尺度探索通过统一数据服务中的 `loadZigzagCatalog`、`loadZigzagTable` 读取，筛掉与活动仿真版本不同的分析。基础预览加载曲线及网络统计文件。完整条形码无需随页面下载。缺少发布数据时显示待计算或不可用。命令和数值见 [第三阶段报告](STAGE_03_REPORT.md)。
