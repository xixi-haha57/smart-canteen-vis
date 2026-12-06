# 仿真数据联调指南

在人群演化页加载模拟午餐场景。所有图表和数据均应标识「校园场景仿真数据，非学校实时监测数据」。正式就餐推荐和拓扑分析在清单中均为 pending。

- 访问 `data/scenarios.json` 获取可用场景和版本。根 `data/manifest.json` 默认指向正常午餐。指定场景读取 `data/{datasetId}/{datasetVersion}/manifest.json`。网页使用 `loadScenarioCatalog`、`loadManifest` 和 `loadTable`，基路径随 Vite 配置。
- 食堂探索可按需读取 `canteens` 和 `layouts`。布局含米制坐标、主通道、窗口队列点、区域与桌椅。原有食堂和窗口 ID 可直接关联。
- 客流使用 `traffic`，`floorId: null` 为整座食堂。展示只选所需粒度，不能把楼层和总量相加。`preview` 每个食堂每帧一条，提供实时与累计进出、按年级在场、队列总量、就餐与占座、接触节点和边数，可直接用于趋势。
- `queues` 含窗口是否开放、排队人数、服务人数、估计等待、累计已启动等待样本和实际等待秒数之和，以及累计服务完成数。`occupancy` 提供区域占座及比率，空席为区域容量减占座。
- `spatialFrames` 每个楼层每帧一条，节点四元组为 `[studentId, x, y, state]`。保留全部在场节点和孤立节点。可按布局边界计算区域人数或位置密度。
- `contacts` 为同楼层同帧无向边，通过食堂、楼层、时间索引和学生 ID 关联到节点坐标。可直接组装即时图、窗口聚合图和年级诱导子图。正常窗口内的接触聚合节点和某个采样点的在场节点有不同语义。
- `diningEvents` 使用事件发生秒和采样区间索引，座位释放可追溯至同一 seatId。学生可由初始为未到达，经入场、选窗、排队、服务、找座、就餐、离开至离场。最后的数据状态保存在学生表。

在页面中先取得同一场景的清单，再按需读取所需的表。以下示例从发布索引选择错峰场景。

```ts
const catalog = await loadScenarioCatalog(signal)
if (catalog.status !== 'ready') return
const release = catalog.data.scenarios.find(item => item.datasetId === 'staggered_lunch')
if (!release) return
const result = await loadManifest('published', signal, release)
if (result.status !== 'ready') return
const [traffic, queues, occupancy, layouts] = await Promise.all([
  loadTable(result.data, 'traffic', signal),
  loadTable(result.data, 'queues', signal),
  loadTable(result.data, 'occupancy', signal),
  loadTable(result.data, 'layouts', signal),
])
// 处理各表的 ready、empty 或 error，再按 timeIndex 关联观测。
```

以上函数来自 `frontend/src/services/data.ts`。需要逐帧位置时再用相同清单读取 `spatialFrames`。开始处理前先运行 README 的生成和本地发布命令。活动版本、旧试产和中间数据均由 Git 忽略，联调传递活动目录及两份入口清单即可。

实际等待统计只计算进入服务的那次队列，从 `start-queue` 到 `start-service`。关窗取消的排队经历仍保存在事件表，统计个人累计排队负担时应按学生加上 `start-queue` 到 `cancel-queue` 的区间。

预览页面仅下载当前场景的清单、食堂和轻量 `preview`。用于算法的空间与接触表单独按场景发布，适合离线按帧分组。如后续要连续在浏览器渲染轨迹，需进一步按食堂和时间分片。单个观测表仍是独立 JSON 文件。
