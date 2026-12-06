# smart-canteen-vis
基于 ZigzagNetVis 的校园智慧食堂时序网络可视化与智能决策系统

「食序 Smart Canteen Vis」面向中央民族大学首届校园模拟提案大赛「幸福校园·品质提升」赛道。第一阶段提供 Vue 导航、统一数据接口及离线发布工具。

## 前端

需要 Node.js 22.12+ 或 24 LTS。Windows PowerShell 若拦截 `npm.ps1`，可把命令中的 `npm` 换成 `npm.cmd`。

```sh
cd frontend
npm ci
npm run dev
```

打开 [人群分析](http://127.0.0.1:5173/#/analysis) 或 [首页](http://127.0.0.1:5173/#/)。可在人群分析页加载明确标注的接口测试样例。

```sh
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

浏览器测试自启构建预览并验证仓库子路径。也可使用已安装的 Chrome 或 Edge，分别设置 `CANTEEN_BROWSER_CHANNEL=chrome` 或 `msedge`。手动预览运行 `npm run preview`，访问 [子路径人群分析](http://127.0.0.1:4173/smart-canteen-vis/#/analysis)。项目路径默认为 `/smart-canteen-vis/`，可在构建与预览时通过 `CANTEEN_BASE` 指定其他以斜杠起止的路径。

锁文件使用 npm 官方 registry 的解析地址。请在另一台机器的独立副本中，从 `frontend/` 执行一次空缓存复装。Linux 或 macOS 示例如下。

```sh
verify_dir="$(mktemp -d)"
touch "$verify_dir/user.npmrc" "$verify_dir/global.npmrc"
npm ci --registry https://registry.npmjs.org/ --cache "$verify_dir/cache" \
  --userconfig "$verify_dir/user.npmrc" --globalconfig "$verify_dir/global.npmrc"
npm run typecheck
npm test
npm run build
```

Windows PowerShell 同样从 `frontend/` 运行。

```powershell
$verifyDir = Join-Path ([IO.Path]::GetTempPath()) ("canteen-npm-" + [guid]::NewGuid())
New-Item -ItemType Directory $verifyDir | Out-Null
New-Item -ItemType File "$verifyDir/user.npmrc", "$verifyDir/global.npmrc" | Out-Null
npm.cmd ci --registry https://registry.npmjs.org/ --cache "$verifyDir/cache" --userconfig "$verifyDir/user.npmrc" --globalconfig "$verifyDir/global.npmrc"
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
```

若官方 registry 在所在网络不可达，可在同一命令中显式选择团队可访问的镜像，例如 `--registry https://mirrors.cloud.tencent.com/npm/`。该选项只作用于当前安装，`npm ci` 仍按锁定版本和完整性字段校验。使用镜像的结果请按实际下载源记录。 [Linux 构建检查](.github/workflows/frontend-build.yml)

Windows 沙箱如在 Playwright 已输出各用例结果后仍等待退出，检查 4173 端口上的进程是否为本次预览子进程。验收也可用独立静态服务器挂载 `frontend/dist` 的仓库子路径，再通过仅调整预览启动方式的临时配置运行同一批用例。

## Python

在仓库根目录使用 Python 3.13。Windows 示例：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

在 Linux 或 macOS 使用 `.venv/bin/python`。将完整、已校验的离线导出放到独立目录后，运行 `python -m scripts.publish_data <导出目录>`，然后重新构建前端。发布数据和工作数据在本地管理。

## 第二阶段仿真

第二阶段可直接生成四套校园场景仿真。以下命令在仓库根目录运行。

```powershell
.\.venv\Scripts\python.exe -m scripts.simulate generate --scenario all
.\.venv\Scripts\python.exe -m scripts.simulate validate --scenario all
.\.venv\Scripts\python.exe -m scripts.simulate publish --scenario all
cd frontend
npm.cmd run build
npm.cmd run preview
```

打开 [模拟食堂人群演化](http://127.0.0.1:4173/smart-canteen-vis/#/analysis)。数据默认生成到 `data/processed/stage02` 并发布到 `frontend/public/data`，这两个生成位置均由 Git 忽略。浏览器回归可从 `frontend` 运行 `$env:CANTEEN_SIMULATION_E2E='1'; npm.cmd run test:e2e`，需要先生成和构建。仿真及联调细节见[设计](docs/SIMULATION_DESIGN.md)、[配置](docs/SCENARIO_CONFIG.md)、[数据指南](docs/SIMULATION_DATA_GUIDE.md)和[阶段报告](docs/STAGE_02_REPORT.md)。

## 第三阶段算法

发布仿真数据后，在仓库根目录按[算法联调指南](docs/ALGORITHM_DATA_GUIDE.md)生成、校验和发布观察尺度、数学条形码及网络快照。示例使用集中下课和模拟食堂 1：

```powershell
.\.venv\Scripts\python.exe -m scripts.zigzag generate --scenario class_release --canteen sim-c1
.\.venv\Scripts\python.exe -m scripts.zigzag validate --scenario class_release --canteen sim-c1
.\.venv\Scripts\python.exe -m scripts.zigzag publish --scenario class_release --canteen sim-c1
```

重新构建前端后，在人群演化或多尺度探索页查看结果。[算法说明](docs/ZIGZAG_ALGORITHM.md) · [第三阶段报告](docs/STAGE_03_REPORT.md)

## 第四阶段可视化

人群演化将彩色条形码与三个可独立调整的接触网络联动。多尺度探索在同一时刻对比两种观察跨度。普通模式显示客流、排队和座位统计，专业模式提供时间索引、分辨率、成员验证状态和瓶颈距离曲线。技术探索说明数据来源、算法流程与验证依据。

使用已发布的仿真数据和算法结果启动页面。集中下课、模拟食堂 1 的接触端点结果可按联调指南发布至 1.0.1。构建前确认 `frontend/public/data/scenarios.json` 和 `frontend/public/data/zigzag/index.json` 存在。[算法联调与发布](docs/ALGORITHM_DATA_GUIDE.md) · [第四阶段报告](docs/STAGE_04_REPORT.md)

## 第五阶段实验

人群工作台可切换预计算年级或时段，多尺度页可查看全局与分时段推荐。技术探索展示筛选、节点口径及五组错峰仿真结果。通过 `scripts.stage05` 生成并发布实验后重新构建网页。[生成命令与统计口径](docs/EXPERIMENT_DATA_GUIDE.md) · [第五阶段报告](docs/STAGE_05_REPORT.md)

## 最终交付

成员可用活动数据压缩包恢复网页，或依据命令在本机复现。接口示例、数据包、测试结论及 Pages 准备见[成员交付指南](docs/MEMBER_HANDOVER.md)与[最终报告](docs/STAGE_06_FINAL_REPORT.md)。

技术探索开头展示 80 份校园问卷的脱敏汇总。人群工作台另提供独立的问卷引导仿真。数据来源、分母、模型假设和复现命令见[问卷数据指南](docs/SURVEY_DATA_GUIDE.md)。

## 双成员集成

学生端首页、食堂探索和错峰就餐已接入同一套活动场景清单，并与三个人群分析页面共用导航。推荐功能演示单独标注，当前活动仿真仍未发布正式就餐建议。[集成验收与部署准备](docs/FINAL_INTEGRATION_REPORT.md)

## GitHub Pages 部署

部署工作流从 `deploy-data/Smart_Canteen_Vis_Survey_Data.zip` 恢复已验证的活动数据，并校验同目录下的 SHA-256。压缩包包含五种仿真场景、23 组算法结果、五种子实验和 80 份真实校园问卷的脱敏汇总。问卷原始材料存放在本地。远程构建使用已发布的算法结果。

在干净的检出目录中使用 Python 3.11 或更新版本和 Node.js 24 执行以下命令。若恢复脚本发现目标目录有旧版本或不同内容，会报错并保留现有文件。可用另一份干净的检出目录完成预览。

```sh
python scripts/restore_deploy_data.py
cd frontend
npm ci
npm run build
npm run preview
```

打开 [本地 Pages 子路径](http://127.0.0.1:4173/smart-canteen-vis/)。构建输出位于 `frontend/dist`，Vue Router 使用 Hash 路由，可直接打开或刷新各页面。

1. 在 GitHub 仓库的 **Settings → Pages → Build and deployment** 中，将 **Source** 设为 **GitHub Actions**。
2. 将包含集成代码和部署文件的版本合并到 `main` 并推送。推送会自动触发 **Deploy Smart Canteen Vis to Pages**，也可在 **Actions** 中选择 `main` 后手动运行。
3. 首次部署成功后，以 **github-pages** 环境显示的链接为准。当前仓库的预计公开入口为 [Smart Canteen Vis](https://xixi-haha57.github.io/smart-canteen-vis/)。

## 工作区

| 目录 | 用途 |
| --- | --- |
| `algorithm/` | 数据校验及离线算法 |
| `data/` | 共享 Schema、原始数据、预处理和计算结果 |
| `deploy-data/` | 正式部署压缩包及 SHA-256 |
| `frontend/` | 应用及静态资源 |
| `tests/` | Python 测试和共用的最小 JSON 样例 |
| `scripts/` | 发布工具 |
| `docs/` | 项目与协作文档 |

参阅 [数据契约](docs/DATA_CONTRACT.md)、[协作指南](docs/COLLABORATION_GUIDE.md)、[第一阶段开发报告](docs/STAGE_01_REPORT.md)和[修复与回归报告](docs/STAGE_01_FIX_REPORT.md)。
