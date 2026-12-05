# 食序 Smart Canteen Vis 第一阶段独立验收报告

验收日期：2026-12-05（Asia/Shanghai）

## 1. 总体验收结论

**CONDITIONAL PASS（有条件通过）**。工程初始化、依赖复装、类型检查、构建、六路由与本地静态子路径、Python 发布流程均有独立运行证据。项目原有自动化用例共 33 项通过。新增独立用例共 51 项，45 项通过、6 项失败。最直接影响第二阶段的是连续客流的守恒约束缺失，以及个人行为事件和聚合边界尚未定义。浏览器也会接受时间倒序清单。应完成第 7 节 P1 并复验后进入第二阶段。后续算法、图表和校园服务正式页面的占位状态符合第一阶段范围。

## 2. Git 与工程状态

| 项目 | 实查结果 |
| --- | --- |
| 仓库和分支 | `smart-canteen-vis`，`feature/core-vis` |
| 基线 | `HEAD`、本地 `main`、本地记录的 `origin/main` 均为 `f621632`。可见历史仅 Initial commit，`git rev-list --left-right --count main...HEAD` 为 `0 0`。远端实时状态未查询 |
| 原文件及差异 | `README.md`、`.gitignore` 仅追加，`git diff --check` 通过。原有未跟踪项为 `algorithm/`、`data/`、`docs/`、`frontend/`、`requirements.txt`、`scripts/`、`tests/`。索引无暂存差异 |
| 工程结构 | 六个指定目录齐全。核心成员维护算法、数据、测试、发布和分析视图，校园服务成员维护首页、食堂、错峰就餐及界面适配。公共布局、类型、路由需协调。占位目录 README 有明确用途。验收前 60 个 Git 可见文件均非空，未发现无关修改或明显重复实现 |
| 缓存和数据 | 历史仅跟踪初始两文件。现存 `.venv/`、`.npm-cache/`、`node_modules/`、`dist/`、测试及 Python 缓存均被忽略。Git 可见文件的常见密钥标记扫描无匹配。样例目录仅含接口测试清单、一个样例食堂及空学生和接触表，原始与生产数据目录仅有说明文件 |

## 3. 验收结果汇总表

| 验收项目 | 方法 | 实际结果 | 状态 | 证据 |
| --- | --- | --- | --- | --- |
| Git、目录和分工 | 查看历史、状态、差异、候选文件及目录 README | 基线正确，原内容保留，分工明确 | PASS | 第 2 节，`COLLABORATION_GUIDE.md` |
| npm 复装 | 隔离副本空缓存联网和已有缓存离线执行 `npm ci` | 分别退出 0，各安装 185 个包，锁文件未变更。235 个解析地址均使用腾讯镜像 | PASS | `npm-online.log`、`npm-offline.log` |
| 前端工程 | 核对配置、类型检查、构建和单测 | Node 24.19.0、npm 11.17.0 下成功 | PASS | `build.log`、`vitest.log`、第 4 节 |
| 完整依赖漏洞扫描 | 对锁定依赖执行 `npm audit --registry https://registry.npmjs.org --json` | 端点连接重置，退出 1，未得到审计清单。另比对官方公告版本范围 | NOT TESTED | `npm-audit.log` |
| Python 环境 | 系统与虚拟环境检查、在线 dry-run、导入和测试 | 默认系统缺 pytest。README 所述项目虚拟环境通过，在线 dry-run 可解析全部 20 个固定依赖 | PASS | `pip-online.log`、第 4 节 |
| Dionysus Windows 安装 | 限制二进制分发下载、核对上游文件 | Windows CPython 3.13 无匹配的 2.2.3 wheel | FAIL | `dionysus.log`、第 4 节 |
| Dionysus Windows 源码安装与最小 Zigzag 运算 | 调研官方 API 和分发平台 | 本机源码构建、导入和最小 Zigzag 运算仍待验证 | NOT TESTED | 第 4 节 |
| 数据单表、基础跨表、版本发布 | 原有测试与独立正反例 | 基础 ID、时段、外键、版本冲突和未来推荐证据均有拒绝证据，非空版本发布可保留历史 | PASS | `python-boundary.log`、第 5 节 |
| 数据跨表语义 | 注入客流不守恒、无来源图边和歧义算法记录 | 四类错误数据被 Python 接受 | FAIL | `python-boundary.log`、第 7 节 |
| 数据服务与状态 | Vitest 和浏览器 | 异常响应与版本隔离等场景通过，前端接受重复键和倒序清单 | FAIL | `frontend-boundary.log`、`browser-audit.log` |
| 浏览器路由与响应式 | Chrome 真机内核、生产构建、三个视口 | 18 种路由视口组合通过，导航历史、样例与错误提示有运行证据 | PASS | `e2e-workspace.log`、`browser-audit.log`、截图 |
| GitHub Pages 本地模拟 | 在仓库子路径供给生产构建和静态资源 | 页面、资源、刷新及 hash 路由正常 | PASS | 第 6 节 |
| GitHub Actions 和远端 Pages | 查找工作流、核对构建入口 | 仓库未包含工作流，未运行远端 runner 或实际站点 | NOT TESTED | `package.json`、`vite.config.ts` |
| 视觉与比赛定位 | 看页面截图、样例和样式 | 学生服务风格、中文、占位和测试数据标识清楚 | PASS | 第 6 节 |
| 文档与比赛要求 | 逐份比对源码、论文、作者仓库与赛规 | 主要说明一致，契约与运行时差异见 P1/P2。AI 用途已披露，赛规符合性未知 | FAIL | 本节下方、 第 7 节 |

前端锁文件为 v3。实际安装的 Vue 3.5.47、Vue Router 4.6.5、Pinia 3.0.4、Vite 7.3.8、Vue 插件 6.1.1、TypeScript 5.9.3、Vitest 3.2.7、Playwright 1.65.2 与 Node 24 完成构建和运行。`package.json` 声明支持 Node 22.12+ 的 22.x 和 24.x，22.x 未实跑。`vite.config.ts` 的外部 Schema 和样例许可路径按文件 URL 求值，`tsconfig.json` 使用严格检查。镜像固定在锁文件的 `resolved` 字段，当前主机可访问并复装，另一成员网络或 Linux runner 的可达性尚无实测。npm 11.17.0 提示 esbuild 安装脚本审批警告，当前配置仍构建成功。D3 和 ECharts 在当前源码中无导入，构建体积表明静态产物保持轻量，但它们增加初次安装成本。Node 24 可以在 Actions 选配，工作目录需指向 `frontend` 并完整签出仓库以获取共享 Schema 和样例。 [GitHub Actions Node 示例](https://docs.github.com/en/actions/tutorials/create-an-example-workflow)

依赖安全抽查中，Vite 7.3.8 已包含所核对的严重公告以及 Windows 文件限制公告的修复。开发脚本和预览绑定 `127.0.0.1`。此次结果无法覆盖传递依赖全量扫描。 [Vite 7.3.8 修复公告](https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7) [Vite Windows 修复公告](https://github.com/vitejs/vite/security/advisories/GHSA-fx2h-pf6j-xcff)

### 文档逐份核对

| 文件 | 结果 |
| --- | --- |
| `README.md` | 前端安装、类型检查、构建、E2E、预览和 Python 项目环境命令可对应实测。缺少腾讯镜像可达条件及 E2E 回收诊断 |
| `PROJECT_OVERVIEW.md` | 面向学生与评委的定位、四入口和当前交付范围与页面相符 |
| `DEVELOPMENT_PLAN.md` | 分阶段计划合理，先仿真后算法和图表。第二阶段的同源联合验证需要落实 P1 |
| `ARCHITECTURE.md` | hash 路由、BASE_URL、Pinia、离线版本目录均有实现。当前真正加载清单的页面只有人群演化 |
| `DATA_CONTRACT.md` | 清单、十表字段与 Schema/TS 整体对齐。重复键、时间边界、事件分量可解析与当前各端校验范围存在差异。描述的算法缓存键目前属于契约约定 |
| `UI_DESIGN_GUIDELINES.md` | 颜色、布局、组件、导航目标高度与 CSS 及页面吻合。图表交互规范供后续复用 |
| `COLLABORATION_GUIDE.md` | 两名成员归属清楚，共享文件协调、功能分支和锁文件规则合理。未演练两人分支合并 |
| `REFERENCES.md` | 核对作者、标题、期刊年份和 DOI，作者仓库显示 MIT。原论文贡献为时序图观察尺度建议、彩色条形码和可视化原型，校园仿真和错峰就餐是本项目拟做内容。选定代码提交、示例数据与分发依赖许可证仍待核验。仓库披露 Codex 用途和人工复核责任，公开检索未找到本次比赛适用的 AI 专项条款，比赛符合性待赛事正式文件确认。 [论文](https://arxiv.org/abs/2304.03828) [作者仓库](https://github.com/raphaeltinarrage/ZigzagNetVis) |
| `STAGE_01_REPORT.md` | 原报告的 10/19/4 及构建、子路径结果已重现。独立负例补出验收缺口，原报告的总结不足以作为第二阶段放行依据 |

## 4. 自动化测试结果

| 检查 | 实际命令或运行方式 | 退出码 | 通过 | 失败 | 未执行 |
| --- | --- | ---: | ---: | ---: | ---: |
| 前端在线复装 | `npm.cmd ci --cache <新缓存> --fetch-retries=0 --fetch-timeout=8000` | 0 | 185 包 | 0 | 0 |
| 前端离线复装 | `npm.cmd ci --offline --cache <既有缓存> --no-audit --no-fund` | 0 | 185 包 | 0 | 0 |
| 类型检查与构建 | `npm.cmd run typecheck`、`npm.cmd run build` | 0、0 | 2 项检查 | 0 | 0 |
| 前端原单测 | `npm.cmd test` | 0 | 10 | 0 | 0 |
| Python 原测试 | `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` | 0 | 19 | 0 | 0 |
| 原浏览器测试 | `CANTEEN_BROWSER_CHANNEL=chrome`，`npm.cmd run test:e2e` | 0 | 4 | 0 | 0 |
| 原浏览器测试交叉核对 | 同一套测试由独立静态服务器供给子路径，隔离配置移除自启与清理环节，Playwright JSON reporter | 0 | 同一 4 项 | 0 | 0 |
| 独立 Python | `python -m pytest -q -p no:cacheprovider test_boundary.py` | 1 | 12 | 4 | 0 |
| 独立 Vitest | `npm.cmd test -- src/audit-boundary.test.ts` | 1 | 6 | 1 | 0 |
| 独立 Chrome | `node browser-audit.mjs <生产构建目录> <截图目录>` | 1 | 27 | 1 | 0 |
| **新增独立用例合计** | 三组用例 | — | **45** | **6** | **0** |

- `python --version` 和项目虚拟环境均为 3.13.2，退出 0。`python -m pip check` 两个环境均退出 0。直接调用系统 Python 的 pytest 返回 `No module named pytest`、退出 1、零项执行，随后用 README 指定环境执行了全部 19 项。虚拟环境导入测试退出 0，NumPy 2.3.5、Pandas 2.3.3、NetworkX 3.5、SciPy 1.16.3、pytest 8.4.2、jsonschema 4.25.1，另核对 rfc3339-validator 0.1.4 和 tzdata 2025.2。在线安装 dry-run 使用 `pip install -r requirements.txt --dry-run --ignore-installed`，退出 0，未改动安装。
- TEMP 中隔离副本的 Vite 配置加载遇到上级目录访问限制，初次测试和构建退出 1。移到仓库已忽略目录的隔离副本后，原命令正常运行。原 E2E 先输出四条 `ok`，预览子进程回收在本机沙箱中停滞。结束本次启动且确认监听 4173 的子进程后，命令输出 `4 passed` 并退出 0。独立静态服务器复跑原测试退出 0，JSON 报告为 4 expected、0 skipped、0 unexpected、0 flaky。
- Dionysus 2 的 PyPI 包名是 `dionysus`，官方 API 有 Zigzag 运算。Windows 当前环境执行 `pip download dionysus==2.2.3 --only-binary=:all: --no-deps` 退出 1。PyPI 2.2.3 有 CPython 3.13 的 Linux x86_64 glibc ≥ 2.39 和 macOS ARM64 wheel。Windows 源码编译、作者 Notebook 与 SciPy、NumPy 等联合运行待验证。第三阶段前可用独立 Linux x86_64（glibc ≥ 2.39）Python 3.13/3.12 环境锁定版本，先跑上游最小 Zigzag 示例，再对照作者 Notebook 行为。 [PyPI 分发文件](https://pypi.org/project/dionysus/2.2.3/#files) [Dionysus Zigzag 文档](https://mrzv.org/software/dionysus2/tutorial/zigzags.html)

## 5. 数据契约审查结果

共享 Draft 7 Schema 含一个清单和十张数据表定义，TS 的 `Manifest`、`Rows`、`DataTable` 给出对应结构。Python 使用 Draft7Validator 及格式校验，再执行数据集级检查。浏览器使用 Ajv 处理响应形状和表身份。Python 发布前治理范围大于单表校验。

| 约束 | 已实现与边界 |
| --- | --- |
| 1. ID 唯一与稳定 | 清单拥有数据集 ID，Python 验证学生、时段 ID 唯一，食堂、楼层、窗口与区域共享唯一命名空间。跨版本实体 ID 稳定性依赖数据生成约定。 |
| 2. 统一数据版本 | `loadManifest/loadTable` 是统一入口，表地址锁定到该清单的 ID 和版本并复核响应身份。现只有人群演化接入，其他五路由为占位，跨页真实消费同一清单待实现并验证。 |
| 3–5. 采样、单位、时区 | 索引从 0 起，时间为起点加采样秒数。Python 双向转换检查范围和采样网格，TS 提供索引到时间及秒转分。清单固定 Asia/Shanghai，时间含 +08:00。浏览器对倒序清单的独立负例失败。 |
| 6–7. 来源与计数 | 清单来源区分仿真、匿名统计、fixture。表 origin 区分观测、计算。现场人数、占座数、窗口累计接触节点数为独立字段，并校验区域占用上限及图边端点计数。 |
| 8–9. 筛选与可追溯性 | Scope 与高亮在状态上独立。表级数据身份及行级算法版本、范围和窗口提供追溯字段。推荐有 methodVersion、生成时间、目标时段与观测依据。算法结果键和观测派生正确性有缺口，目前无算法缓存实现。 |
| 10–11. 合法空输入和非法数值 | 独立测试用十表验证可选空表。现有测试覆盖空图、桥接步区间及无尺度推荐。Python 拒绝非有限数、重复 JSON 键、负值、越界和非对齐采样。浏览器拦截错误结构、缺字段及 malformed JSON，重复键会被原生解析覆盖。 |
| 12–13. 预测边界与两类推荐 | 观测窗口区分 centered 与 trailing，文档规定中心窗口用于历史回顾。就餐建议的 `basis.table` 限定为客流、占用、队列，Python 独立测试确认拒绝晚于 `generatedAt` 的证据。尺度推荐是独立表和独立语义。当前无实时推断接口，快照边是否真的来自声明窗口未校验。 |
| 14. 持续条形码与成员 | 有区间起止算法步、快照样本、分量成员和汇聚/分散事件。Python 校验时间、区间和成员筛选，未拒绝引用不存在分量的事件。 |
| 15. 发布事务与混版 | Python 校验清单及全部登记表，先在临时同级目录写版本，再切换根清单。原测试走重复发布、同版冲突、新版及拒绝 fixture。独立非空发布用例确认同版变更拒绝，切换清单后旧表字节保持。并发发布及 CDN 缓存时序未实测。 |

独立 Python 负例成功拒绝了不存在的 contact 学生和 queue 窗口、越界索引、重复学生 ID、错版算法表、未来推荐证据、负客流、离网格结束时间及重复 JSON 键。合法已发生证据、十表可选空数据和非空版本切换通过。四个期望拒绝的反例被错误接受，详见第 7 节。

数据服务对未登记表返回 empty 且不发请求，对登记后缺失、HTTP 失败、非 JSON、结构错误及跨数据集或跨版本表返回 error，已登记的空表返回 `no-rows`。未配置发布清单时将 404 作为 empty，HTML 200 也按 empty 处理。浏览器端没有硬编码本机绝对路径。Pinia 在同一实例内共享状态，ID 或版本切换会重置位置、时间、比较尺度和高亮，同时保留显示模式。改变预筛选会清除高亮，高亮动作不写预筛选。跨两个实际消费数据的页面仍缺运行覆盖。现有结构包含时间索引、秒制窗口、伴随筛选和左右比较尺度，适合后续联动。现有测试覆盖数据服务常规路径、版本切换和状态隔离，独立用例新增了 malformed table JSON、数据集 ID 不符、未登记无请求、重复键、浏览器倒序时间和 ID 切换。

## 6. 浏览器运行结果

Chrome 158.0.8127.108，生产文件挂载在本地 `/smart-canteen-vis/`，下表路由位于 URL 的 hash 内。每个单元格都验证 HTTP 200、标题可见及刷新。三组视口检查了页面宽度、面板溢出、导航目标至少 44px 和中心点击点可命中。

| 路由、页面 | 1440 × 900 | 1280 × 720 | 390 × 844 | 页面、控制台及资源 |
| --- | --- | --- | --- | --- |
| `/` 智慧首页 | PASS | PASS | PASS | 待开发提示，四主导航，无异常 |
| `/canteen` 食堂探索 | PASS | PASS | PASS | 待开发提示，四主导航，无异常 |
| `/assistant` 错峰就餐 | PASS | PASS | PASS | 待开发提示，四主导航，无异常 |
| `/analysis` 人群演化 | PASS | PASS | PASS | 桌面双列、移动单列。图表待开发，清单缺省时空提示。仅观察到预期清单 404 及刷新或导航时的取消记录 |
| `/analysis/comparison` 多尺度探索 | PASS | PASS | PASS | 待开发提示，三个子导航，无异常 |
| `/analysis/technology` 技术探索 | PASS | PASS | PASS | 待开发提示，三个子导航，无异常 |

- 三个视口都实点主导航及分析子导航，验证浏览器前进、后退和无效 hash 路由回首页。正常路径无未捕获 JS 异常，静态 JS/CSS 及所用样例资源无意外失败。独立测试初跑把缺省清单的刷新取消视作异常。复核日志后，仅将该清单的 `ERR_ABORTED` 认作预期行为，保留其他失败监视。
- 点击加载样例及刷新成功，显示 1 个样例食堂、无接触记录和接口测试样例来源标识。清单、食堂、接触三份带 hash 文件名的 JSON 实际从仓库子路径 `assets/` 获取。空发布、HTTP 503、网络请求中断、畸形 JSON、缺字段均得到对应提示。倒序清单出现 P1-02。
- 截图抽检 1440 桌面的人群演化页与 390 移动样例页，未见文字遮挡、导航不可用或卡片布局异常。森林绿、草木绿、米白为当前主要视觉颜色，暖橙已定义在设计变量中。界面中文为主，公共导航清楚，无登录注册、员工管理或菜品管理。三个校园服务占位均标为待开发，分析图有待开发提示，无硬编码图表或宣称真实的校园业务数据。
- 截图共 13 张，目录为 `TEMP/canteen-stage01-audit-20261205-154252-run/screenshots`。`1440-analysis.png` 为桌面空状态，`390-fixture.png` 为移动样例。GitHub Pages 的实际远端发布未执行。

## 7. 发现的问题

### P0

无。现有工程可以复装、构建、运行和发布合法数据，未发现需重建基础架构的阻断。

### P1

| 编号 | 文件与触发条件 | 影响 | 建议修复 |
| --- | --- | --- | --- |
| P1-01 仿真观测缺少联合验证 | `algorithm/contract.py`、`data/contract.schema.json`、`DATA_CONTRACT.md`。同一楼层相邻采样的 entries/exits 均为 0，presentCount 从 0 增至 20，校验仍通过。契约没有入场、排队、取餐、就餐及离场的内部事件约定，synthetic seed 允许 null，也没有规定空或缺样间隔的守恒口径 | 数据可在来源不一致时进入发布。没有事件与聚合边界，固定种子、窗口等待和接触共用同一仿真轨迹难以客观验证 | 先约定内部匿名事件与状态机、每采样区间归属、跨层流动及缺样口径。对连续完整的仿真采样校验守恒，明确种子与生成配置记录，加入同源非空正例及反例 |
| P1-02 浏览器接受倒序数据集清单 | `frontend/src/services/data.ts`、`frontend/src/views/analysis/AnalysisView.vue`、`frontend/src/utils/time.ts`。发布入口返回格式正确但结束早于开始的清单，页面未显示读取失败 | 错误时间网格被标为已读取成功并进入共享状态，后续时间轴和范围选择会失效 | 在 `loadManifest` 成功分支保留与 Python 一致的时间顺序、采样对齐和时段边界校验，并覆盖真实页面响应 |
| P1-03 安装受固定镜像及复验环境影响 | `frontend/package-lock.json`、`README.md`。网络无法访问腾讯镜像时，235 个解析地址仍指向该镜像。另一成员和远端 runner 未验证 | 当前成功复装无法用于证明团队所有环境都能复装 | 两人确认可达的 registry，按一致配置生成并审核锁文件，在第二台机器或 Linux runner 用空缓存复装、构建并保留日志 |

### P2

| 编号 | 文件与触发条件 | 影响 | 建议修复 |
| --- | --- | --- | --- |
| P2-01 算法结果的引用和唯一性不足 | `algorithm/contract.py`、`data/contract.schema.json`、`DATA_CONTRACT.md`。输入未知分量的条形码事件、空接触表但有接触边的快照，或重复相同上下文和时刻的快照，均通过校验 | 后续着色、联动、缓存匹配及历史窗口解释可出现歧义或错误数据 | 第三阶段前定义计算结果唯一键、合并/拆分事件的前后分量解析规则，以及按 scope 和窗口查验快照边的规则。为历史与因果路径分别加反例 |
| P2-02 传输解析与诊断 | `frontend/src/services/data.ts`。含重复 seed 键的合法外形清单最终为 ready。生产清单端点若收到 200 HTML，显示暂无发布数据 | 服务端数据篡改、误发布或回退配置错误容易漏报 | 文档明确 strict JSON 在发布边界的责任，并决定是否在前端增加重复键检测。将 HTML fallback 特判限定到确需兼容的开发路径 |
| P2-03 验证和文档缺口 | `README.md`、`STAGE_01_REPORT.md`、`frontend/playwright.config.ts`、`REFERENCES.md`。本机 E2E 回收需干预，无 Actions 工作流，全量安全扫描服务失败，赛规文件未取得 | 团队复验、部署和比赛合规证据不完整 | 记录预览进程退出的复验办法和验证环境。部署前补正常 runner 验证、依赖扫描、许可证及比赛 AI 条款核验 |
| P2-04 暂无使用者的可视化依赖 | `frontend/package.json`。D3、ECharts 均为直接依赖，当前无源码导入 | 增加本阶段安装体量和待审计面 | 接入图表前确认各自的用途，再决定依赖保留与拆分方式 |

## 8. 第二阶段准备度

| 能力 | 接口准备度 |
| --- | --- |
| 学生、场所和基础容量 | 学生匿名 ID 和四个年级枚举，食堂、楼层、窗口服务能力、区域容量及关联 ID 已可用。稳定 ID 需由生成端保持。 |
| 行为状态 | 现有十表能记录按时采样的接触、入离、在场、排队及座位聚合结果。个人入场、排队、取餐、就餐、离场状态及转换时间需要内部事件模型或明确定义的中间表示。 |
| 接触与现场指标 | 同场所同刻接触外键、无向去重及范围校验可用。客流表支持 entries/exits/presentCount，队列表支持长度、服务能力及可空估算秒数，座位占用率可由 occupiedSeats 和区域 capacity 派生。应在第二阶段前确定分母为零与缺采样的语义，以及队列等待统计口径。 |
| 可复现和发布 | 清单支持 seed 与版本，非空版本发布流程已经证实。需补 P1-01 的种子、生成配置及联合校验。 |
| 后续算法输入 | 学生属性、观测接触、时间网格和筛选足以定义基础时序图输入，未来算法结果语义参见 P2-01。Dionysus 环境问题归第三阶段准备。 |

因此具备设计和校验仿真接口的基础，但正式编写数据生成器与共享数据制品应等待 P1 修复复验，避免在不一致的统计规则上建立仿真。

## 9. 工作区完整性检查

验收只新增本报告。验收前的 60 个 Git 可见文件与独立快照逐一核对 SHA-256，差异为 0。既有测试及正式前端、算法、数据和配置均保留。验收未创建暂存、提交、推送、合并或重置。

独立脚本、npm 与发布/浏览器日志、源文件快照和 13 张截图保留在 `TEMP/canteen-stage01-audit-20261205-154252-run`。工作区曾在已忽略的 `.npm-cache` 中建立构建副本和定位文件，验收结束清理。现有 `.venv` 和已有依赖缓存保留。最后 Git 状态仍为 `.gitignore`、`README.md` 修改，及原有的未跟踪目录和 `requirements.txt`，报告包含于未跟踪 `docs/`。索引无暂存差异。

## 10. 最终建议

- **第一阶段有条件通过。** 原测试与本地运行结果达到第一阶段工程基线，独立验收仍发现数据与交接缺口。
- **需要修复。** 优先完成 P1-01 到 P1-03，再执行针对性回归。
- **可以本地提交当前阶段快照及验收报告**，提交说明中应保留有条件通过结论。由项目成员自行决定提交，本次验收未操作 Git 历史。
- **暂不进入第二阶段正式开发。** P1 通过复验后再启动校园就餐仿真和统一数据生成。

