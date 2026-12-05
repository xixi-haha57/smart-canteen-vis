# 第一阶段开发报告

## 1. 工作区与 Git

工作区为 `smart-canteen-vis`。开始时 `main` 工作树干净，基线与本地记录的 `origin/main` 同为 `f621632`，只有初始 README 和 Python .gitignore。基于该提交建立 `feature/core-vis`。第一阶段改动留在工作树供检查，无暂存、提交或推送。

## 2. 已完成的工程能力

Vue 应用已接通四个一级导航和三个人群分析子页。首页、食堂探索、错峰就餐均为待开发占位。人群演化包含数据来源面板、最小样例入口和待开发的图表容器。多尺度探索和技术探索保留导航及页面入口。

建立设计变量、公共布局、状态组件、统一数据读取、Pinia 跨页状态、Python 数据校验及版本化发布。构建默认生成含 `/smart-canteen-vis/` 路径的静态资源。

## 3. 最终目录

```text
smart-canteen-vis/
├── README.md
├── .gitignore
├── requirements.txt
├── algorithm/
│   ├── __init__.py
│   ├── contract.py
│   └── simulation/ preprocessing/ zigzag/ resolution/ experiments/
├── data/
│   ├── contract.schema.json
│   └── raw/ processed/ results/
├── frontend/
│   ├── public/data/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/common/ visualization/
│   │   ├── layouts/
│   │   ├── views/analysis/ comparison/ experiments/ home/ canteen/ assistant/
│   │   ├── router/ stores/ services/ types/ utils/ styles/
│   │   └── App.vue, main.ts
│   ├── e2e/
│   └── index.html, package.json, package-lock.json, tsconfig.json,
│       vite.config.ts, playwright.config.ts
├── tests/
│   ├── algorithm/
│   ├── data/fixtures/minimal/
│   └── integration/
├── docs/
└── scripts/publish_data.py
```

## 4. 已安装依赖

| 环境 | 实测版本 |
| --- | --- |
| Node.js / npm | 24.19.0 / 11.17.0 |
| Vue / Vue Router / Pinia | 3.5.47 / 4.6.5 / 3.0.4 |
| Vite / Vue 插件 / TypeScript / vue-tsc | 7.3.8 / 6.1.1 / 5.9.3 / 3.4.0 |
| D3 / ECharts / @lucide/vue | 7.9.2 / 6.1.0 / 1.88.0 |
| Ajv / ajv-formats | 8.20.0 / 3.0.1 |
| Vitest / Playwright | 3.2.7 / 1.65.2 |
| @types/d3 / @types/node | 7.4.3 / 24.19.4 |
| Python / pip | 3.13.2 / 24.3.1 |
| NumPy / Pandas / NetworkX / SciPy | 2.3.5 / 2.3.3 / 3.5 / 1.16.3 |
| pytest / jsonschema / rfc3339-validator / tzdata | 8.4.2 / 4.25.1 / 0.1.4 / 2025.2 |

前端锁文件包含依赖解析地址及完整性值。官方 registry 访问超时后改用可访问的腾讯 npm 镜像。当前 Lucide Vue 包名为 `@lucide/vue`。[Lucide 包名迁移说明](https://lucide.dev/guide/version-1)

## 5. 数据接口

共享 JSON Schema 覆盖一个清单及十张表，共用 schemaVersion、datasetId、datasetVersion。JavaScript 验证文件结构和版本，Python 发布前追加跨表检查。观测表与计算表用 origin 表示，数据源用 source 显式声明。校园时区为 Asia/Shanghai，采样索引从 0 起，内部时长用秒。前端以 BASE_URL 查找清单，再读取不可变版本目录。测试样例单独标识，发布工具拒绝 fixture。

包含空表、空图、无推荐、筛选与高亮隔离、条形码持续区间到界面成员的映射，以及未来就餐建议的独立证据。详见[数据契约](DATA_CONTRACT.md)。

## 6. 前端运行

在 frontend 下运行 `npm ci` 和 `npm run dev`。PowerShell 可使用 `npm.cmd`。开发服务已实测 [人群分析](http://127.0.0.1:5173/#/analysis) 和带 `?data=fixture` 的样例直达路由。生产构建预览由 `npm run preview` 启动，访问 [仓库子路径](http://127.0.0.1:4173/smart-canteen-vis/#/analysis)。

## 7. Python 运行

在仓库根目录创建 `.venv`，用 `python -m pip install -r requirements.txt` 安装依赖，运行 `python -m pytest -q`。Windows 可直接使用 `.\.venv\Scripts\python.exe` 执行等效命令。

## 8. 实际执行的检查

| 命令 | 最终通过 | 最终失败 |
| --- | ---: | ---: |
| `npm.cmd --prefix frontend ci --offline --cache .npm-cache --no-audit --no-fund` | 185 个依赖包安装成功 | 0 |
| `npm.cmd run build`，包含 `npm run typecheck` | 类型检查与生产构建均通过 | 0 |
| `npm.cmd test` | 10 | 0 |
| `python -m pip install -r requirements.txt`，使用已安装的锁定版本及 `--no-index` 核对 | 成功 | 0 |
| `python -m pip check` | 依赖一致 | 0 |
| `python -m pytest -q` | 19 | 0 |
| `npm.cmd run test:e2e`，使用本机 Chrome | 4 | 0 |

## 9. 浏览器实测

Playwright 使用 Chrome 158.0.8127.108 验证生产预览的桌面和 Pixel 7 模拟视口。两种视口均通过六个基础路由、主导航与子导航、占位状态、水平溢出检查、合法空状态、样例加载与刷新、加载中状态和 HTTP 503 错误展示。样例 JSON 与页面资源均从仓库子路径下实际加载，正常浏览路径无未处理异常。另用 Chrome 验证开发地址可直接加载样例。

Windows 沙箱下，Playwright 完成浏览器操作后无法自动回收预览进程。最终验收在允许回收该进程的环境中完成。

## 10. 重要文件

- [安装与启动](../README.md)
- [前端锁文件](../frontend/package-lock.json)及 [Python 依赖锁定](../requirements.txt)
- [JSON Schema](../data/contract.schema.json)、[TypeScript 数据类型](../frontend/src/types/data.ts)与 [Python 校验](../algorithm/contract.py)
- [数据读取服务](../frontend/src/services/data.ts)、[共享状态](../frontend/src/stores/analysis.ts)与[发布脚本](../scripts/publish_data.py)
- [浏览器验收](../frontend/e2e/site.e2e.ts)与[目录分工](COLLABORATION_GUIDE.md)

## 11. 后续阶段工作

后续范围包括校园仿真数据、核心 ZigzagNetVis 算法与依赖兼容性、可视化图表和联动、尺度推荐、多尺度对照、实验、正式校园服务页面及 GitHub Pages 发布。当前公共目录仅保留发布说明，最小接口样例不含任何真实校园客流或正式算法结果。

## 12. 成员接口约定

校园服务页面共用清单与同一数据集版本，经 `loadManifest` 和 `loadTable` 取表。读取端处理空表与错误状态，遵守校园时区、秒单位、匿名 ID 与数据来源标记。预筛选触发相应范围的数据选择或离线计算，高亮只影响样式。就餐建议应追溯到客流、座位或排队依据。公共布局和数据契约改动由两名成员协调。

## 13. 第一阶段验收

满足第一阶段工程初始化、数据契约、协作分工、构建测试与浏览器验收条件。GitHub Pages 子路径已在本地构建和浏览器验证，实际发布留待最终交付。
