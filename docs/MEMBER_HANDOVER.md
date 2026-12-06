# 食序核心模块成员交付

核心成员维护 `algorithm/`、`data/`、`scripts/`、共享数据服务和 `/analysis`、`/analysis/comparison`、`/analysis/technology`。学生端成员维护首页、食堂探索、错峰就餐及其业务组件。公共路由、Pinia、样式和契约变更在合并前一起核对。核心分支为 `feature/core-vis`，学生端使用独立分支。

现有工作台具备真实彩色条形码、三时刻网图、尺度比较、预筛选、阶段推荐与实验对照。公共组件包括 `SiteLayout`、`DataStatus` 和图表组件。 `styles/base.css` 提供配色和容器变量，分析区按品牌 28、一级导航 20、二级导航 19、页标题 40、操作 17、图表坐标 16 CSS px 设计。学生端可复用配色、状态组件和容器。

## 方式 A · 本地复现

在仓库根目录使用受支持的 Node 22.12+ 或 24 及 Python 环境。Windows PowerShell 命令如下。

```powershell
python -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m scripts.simulate generate --scenario all
& $py -m scripts.simulate validate --scenario all
& $py -m scripts.simulate publish --scenario all
foreach ($scene in 'normal_lunch','class_release','window_closure','staggered_lunch') {
  foreach ($canteen in 'all','sim-c1','sim-c2') {
    foreach ($action in 'generate','validate','publish') {
      & $py -m scripts.zigzag $action --scenario $scene --canteen $canteen --mode presence
      if ($LASTEXITCODE) { throw "Zigzag step failed" }
    }
  }
}
& $py -m scripts.zigzag generate --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1 --membership-time-limit 50
& $py -m scripts.zigzag validate --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1
& $py -m scripts.zigzag publish --scenario class_release --canteen sim-c1 --mode paper --version 1.0.1
& $py -m scripts.stage05 stagger
& $py -m scripts.stage05 networks
& $py -m scripts.stage05 publish
Set-Location frontend
npm.cmd ci
npm.cmd run build
npm.cmd run preview
```

Linux/macOS 使用 `.venv/bin/python` 和 `npm`。求解耗时和预算可能影响能否获得经过验证的成员路径。演示或联调用方式 B 可得到指定版本的同一份文件。源码路径下可运行 `npm run dev`。

## 方式 B · 恢复数据包

在干净签出的项目中把 ZIP 内整个 `data/` 目录解压到 `frontend/public/`，然后执行 `npm ci`、`npm run build`、`npm run preview`。已有本地数据应先保留独立副本。ZIP 及校验值见[最终报告](STAGE_06_FINAL_REPORT.md)。可用 `python -m scripts.package_core_data data/results/stage06/Smart_Canteen_Vis_Core_Data.zip` 重新打包到尚不存在的路径。

含真实问卷汇总和新仿真场景的版本使用 `Smart_Canteen_Vis_Survey_Data.zip`。重新生成该场景的命令见[问卷数据指南](SURVEY_DATA_GUIDE.md)。

## 联调代码

以下示例可放在 `frontend/src` 下的联调模块。让调用方传入取消信号，切换场景时中止上一次请求，在完整校验成功后再更新状态。按业务需求删去无需读取的表。

```ts
import { loadScenarioCatalog, loadManifest, loadTable, loadExperiments } from './services/data'
import { useAnalysisStore } from './stores/analysis'

export async function loadDining(sceneId: string, canteenId: string, timeIndex: number, signal: AbortSignal) {
  const scenarios = await loadScenarioCatalog(signal)
  if (scenarios.status !== 'ready') return scenarios
  const scene = scenarios.data.scenarios.find(row => row.datasetId === sceneId)
  if (!scene) throw new Error('场景未发布')
  const manifest = await loadManifest('published', signal, scene)
  if (manifest.status !== 'ready') return manifest
  const source = manifest.data
  const [canteens, traffic, queues, occupancy, layouts, spatial] = await Promise.all([
    loadTable(source, 'canteens', signal), loadTable(source, 'traffic', signal),
    loadTable(source, 'queues', signal), loadTable(source, 'occupancy', signal),
    loadTable(source, 'layouts', signal), loadTable(source, 'spatialFrames', signal),
  ])
  if (signal.aborted) return
  const store = useAnalysisStore()
  if ([canteens, traffic, queues, occupancy, layouts, spatial].some(result => result.status === 'error')) {
    store.setDataset(null)
    return { canteens, traffic, queues, occupancy, layouts, spatial }
  }
  store.setDataset({ id: source.datasetId, version: source.datasetVersion })
  store.setCanteen(canteenId)
  store.setObservation(timeIndex, null)
  return { source, canteens, traffic, queues, occupancy, layouts, spatial }
}

export const readStaggerExperiment = (signal: AbortSignal) => loadExperiments('stagger', signal)
```

- `canteens.rows` 包含食堂、楼层、区域和窗口稳定 ID。 `layouts.rows` 可按食堂与楼层获得米制边界、通道、窗口和座位坐标。
- `traffic.rows` 的 `floorId: null` 表示食堂总量，可用 `presentCount`、`entries`、`exits` 绘制时间轴。轻量 `preview` 每食堂每帧一行，可用于首页。
- `queues.rows` 按窗口与时刻读取 `queueCount`、`estimatedWaitSeconds`、`open`。等待时间可为空。 `occupancy.rows` 按区域及时间读取 `occupiedSeats`、`seatOccupancyRate`，容量从 `canteens` 匹配。
- `spatialFrames.rows` 按食堂、楼层、时刻筛选，其 `nodes` 为 `[studentId, x, y, state]`。热力图可在同楼层米制边界内将坐标分箱。
- `stagger` 返回 `pairs` 和 `summary`，其中 `difference` 表示错峰减集中下课。当前仿真数据 1.0.1、契约 1.2.0、实验版 1.0.0，均为校园场景仿真。完整说明见[仿真接口](SIMULATION_DATA_GUIDE.md)和[实验接口](EXPERIMENT_DATA_GUIDE.md)。

## 真实问卷应用

使用统一数据服务读取脱敏汇总。问卷自报与问卷引导仿真分开加载，来源和统计口径见[真实校园问卷指南](SURVEY_DATA_GUIDE.md)。

```ts
import { loadCampusSurvey } from './services/data'

const result = await loadCampusSurvey(signal)
if (result.status === 'ready') {
  const { sample_size, questions, highlights } = result.data
  const home = { sample_size, intent: highlights.willing_to_use, problems: questions.dining_problems.items }
  const explore = questions.usual_locations.items.flatMap(usual => {
    const crowded = questions.perceived_crowded_locations.items.find(item => item.label === usual.label)
    return crowded ? [{ usual, crowded }] : []
  })
  const stagger = {
    lunch: questions.dining_periods.items.slice(1, 7),
    dinner: questions.dining_periods.items.slice(7),
    tolerance: questions.acceptable_total_wait.items,
    intentions: questions.adjustment_intentions.items,
  }
  // Render home, explore or stagger on the corresponding student page.
}
```

首页适合展示调查样本与主要痛点。食堂探索可对照荟贤一楼、荟贤二楼、聚雅一楼和聚雅二楼的常去与感受拥挤比例。错峰页可并列展示午晚餐多选时段、可接受等待及调整意愿，并把五种子仿真放在独立标注的实验区域。

## 静态部署准备

联调入口是 `/smart-canteen-vis/#/analysis`、`#/analysis/comparison`、`#/analysis/technology`。采用经过验收的预生成包供未来构建，在 CI 解压到 `frontend/public` 并进行版本与 SHA-256 核对，再运行 `npm ci` 和 `npm run build`，发布 `frontend/dist`。Vite 生产基路径默认 `/smart-canteen-vis/`，不同仓库名用 `CANTEEN_BASE` 配置。两人共同完成数据包托管、权限、CI、最终页面集成与 Pages 开通。当前无需向仓库提交生成数据。有 50 个尺度保留数学条形码降级，实时校园数据和真实实施效果仍待验证。
