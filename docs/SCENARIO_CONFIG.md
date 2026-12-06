# 场景配置与复现

默认配置见 [config.json](../algorithm/simulation/config.json)。种子 42，600 名匿名学生，2 座模拟食堂，每座一层，12 个窗口、4 个区域、120 个座位。就餐时长 600–1500 秒，窗口三种服务区间分别为 32–75、45–105 和 24–60 秒。时段为 2026-06-15 11:00–14:00，采样间隔 20 秒，接触阈值 1.5 米。

| 场景 | 干预 |
| --- | --- |
| normal_lunch | 四个年级的到达峰中心分别在起点后 2400、3000、3600、4200 秒，普通到达分布标准差 1450 秒 |
| class_release | 固定随机输入选择约 70% 学生进入高峰组，峰中心 12:00，标准差 225 秒 |
| window_closure | 沿用正常午餐的学生及到达时刻，模拟食堂 1 的窗口 1–4 在 11:40–12:10 关闭 |
| staggered_lunch | 沿用集中下课场景的时刻，为其中高峰组约 60% 抽取 −1200、−600、+600 或 +1200 秒的偏移并截在有效时段内。学生表记录实际偏移 |

控制组共享学生生成种子、服务抽样规则、容量与设施配置。清单包含完整配置、哈希、随机种子和生成器版本，业务 JSON 不写入执行耗时。耗时只在聚合报告里记录。若改参数后重发已有数据，使用新的 datasetVersion。

```powershell
.\.venv\Scripts\python.exe -m scripts.simulate generate --scenario all --seed 42 --students 600 --version 1.0.1
.\.venv\Scripts\python.exe -m scripts.simulate validate --scenario all
.\.venv\Scripts\python.exe -m scripts.simulate publish --scenario all
```

单场景指定 `--scenario window_closure` 等。替换配置使用 `--config <JSON路径>`，改变生成位置使用 `--output <目录>`，改变发布位置使用 `--destination <目录>`。发布之前会自动校验。独立重生到另一目录后可以对照每个业务 JSON 的 SHA-256。
