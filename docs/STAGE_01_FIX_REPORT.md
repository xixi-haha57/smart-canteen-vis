# 第一阶段问题修复与回归验收

验收日期：2026-12-05（Asia/Shanghai）

## 1. 结论与工作区

**CONDITIONAL PASS（有条件通过）**。原独立验收的六项失败均在修改前复现，修复后全部通过。最终运行 136 项自动化用例，136 项通过、0 项失败、0 项未执行。本机使用显式镜像完成了独立空缓存复装、测试和构建。npm 官方 registry 直连在本机失败，Linux runner、另一成员环境和实际 GitHub Pages 部署尚未验证。

项目位于 `smart-canteen-vis`，分支 `feature/core-vis`，HEAD 为 `f621632`。原工作区有未暂存的 `.gitignore` 和 `README.md` 改动，以及未跟踪的第一阶段目录、配置和验收报告。修复与新增文件留在工作区，索引无暂存项。未执行 commit、push、merge 或 reset。独立验收历史报告的 SHA-256 与修复前一致。

## 2. 原始问题与复现

问题来自 [第一阶段独立验收报告](STAGE_01_ACCEPTANCE.md)。原验收临时目录中的 Python 负例、Vitest 用例、Chrome 脚本、夹具与日志均已读取。先在隔离基线重跑原断言，得到 Python 12 通过、4 失败，Vitest 6 通过、1 失败，Chrome 27 通过、1 失败，合计 45 通过、6 失败。回归继续使用同一批 51 项独立用例。

| 严重度 | 问题 | 当前处理 |
| --- | --- | --- |
| P0 | 无 | 本次未发现需要重建基础架构的阻断 |
| P1-01 | 缺少个人事件、聚合口径和客流守恒 | 增加 1.1.0 契约及离线一致性校验，新增通过和拒绝样例 |
| P1-02 | 浏览器接受倒序及无效时间清单 | 在统一读取入口校验采样网格，桌面和移动端均验证错误与恢复 |
| P1-03 | 锁文件固定镜像，跨环境复装未验证 | 切到官方解析地址。Windows 空缓存镜像复装通过，官方直连和 Linux/协作成员验证仍未通过或未执行 |
| P2-01 | 算法结果有悬空事件、无证据边和重复键 | 三类均由发布校验拒绝，另加有效分量转移和历史/因果窗口边界测试 |
| P2-02 | 浏览器可静默接受重复 JSON 键，HTML 回退诊断有限 | 重复键已拒绝。保留原清单 HTML 200 空状态兼容，部署误回退仍需另行区分 |
| P2-03 | 验证和文档缺口 | 增加 Linux 构建检查和命令说明。本机 Playwright 回收、全量依赖审计、实际部署及赛规核验仍见第 8 节 |
| P2-04 | D3、ECharts 当前未导入 | 保留既有依赖和锁定版本，接图表时再评估用途 |

### 六项原失败逐一核对

| 原用例 | 改动前结果和原因 | 涉及文件与修复 | 改动后 |
| --- | --- | --- | --- |
| `disconnected-traffic` | FAIL。相邻时刻零进出，在场从 0 变成 20，原校验只看单行 | `algorithm/contract.py`、`algorithm/observations.py`。按同一食堂或楼层及相邻时刻校验守恒 | PASS，拒绝不守恒 |
| `event-ref` | FAIL。条形码事件引用不存在的组件，校验只检查事件索引 | `algorithm/contract.py`。按作用域、算法版本、窗口和相邻采样解析前后分量 | PASS，拒绝悬空引用 |
| `unobserved-snapshot` | FAIL。接触表为空，快照仍可使用合法学生 ID 构造无来源边 | `algorithm/contract.py`。对窗口、地点及作用域中的真实接触时间索引查证 | PASS，拒绝无来源边 |
| `computed-duplicate` | FAIL。相同上下文和时刻的快照重复，原来仅核对单行 | `algorithm/contract.py`。快照键包含上下文与时刻，另验证同上下文的尺度和区间键 | PASS，拒绝重复结果 |
| `rejects duplicate JSON keys in the browser reader` | FAIL。同一 `seed` 重复，原生 JSON 解析保留了最后一个值 | `frontend/src/services/data.ts`、`strictJson.ts`。在接受响应前逐对象检查键，解码转义后比较 | PASS，响应返回 error |
| `reverse range` | FAIL。HTTP 200 倒序清单通过 Schema 后被显示为已读取 | `frontend/src/utils/time.ts`、`services/data.ts`、`views/analysis/AnalysisView.vue`。在读取层验证时间语义，清理旧状态后仅接收通过校验的数据 | PASS，Chrome 显示读取失败 |

## 3. 个人就餐事件与客流契约

1.0.0 的十表、原始样例及发布路径保留。1.1.0 可登记 `diningEvents`，使用 `traffic.floorId = null` 表示食堂级数据，座位表可提供 `seatOccupancyRate`。所有文件均核对 schemaVersion、datasetId、datasetVersion。迁移时给同一次导出的清单及表统一版本，并以新 datasetVersion 发布。1.1.0 仿真清单要求实填种子，真实匿名统计不登记个人事件。

事件身份包括匿名学生、食堂、楼层、采样索引及索引内唯一顺序。日志支持初始在场、入场、选择窗口、排队、服务取餐、寻找座位、开始及结束就餐、跨层和离场。窗、区域按状态提供稳定 ID。索引 0 是起点快照，允许有人，1.1.0 此时进出为 0。其余索引将 `(上一采样时刻, 当前采样时刻]` 内事件全部应用，再取状态快照。最后一帧仍可以有人。食堂进出记录跨过食堂边界，楼层进出也包含楼层间移动。

守恒分食堂、楼层和连续段验证，等式为当前在场人数等于上一帧在场人数加当前区间入场数减离场数。首个样本直接以观测为基线，缺采样时不跨缺口比较。有事件日志时逐个核对登记的客流、队列和座位观测，仍可发现缺帧前后各自的聚合错误。完整日志中的每位在场学生属于唯一状态，实测聚合的在场值须等于各状态人数之和。队列、取餐、寻找座位、就餐人数均是瞬时值，接触窗口累计节点人数单独计算。座位不得超容量，占用率按占座数除容量校验，容量为零时已提供的比率须为 null。记录对不齐、超限或引用不存在的实体会阻止发布。

最小 1.1.0 样例由 `tests/data/test_dining_observations.py` 的夹具构造，用两名匿名测试学生验证初始在场、排队、取餐、找座、就餐、离场以及同区间进出。另测跨层守恒、多食堂、缺帧、负值、越界、同版身份限制、座位与队列约束及发布拒绝。未生成正式仿真数据。

## 4. 浏览器时间及切换语义

前端先解析严格 JSON，再用 Ajv 验证数据形状和边界字段。统一清单读取层进一步按 Asia/Shanghai 验证日历日期、偏移、顺序、正整数秒采样、网格整除、时段边界及重复时段 ID。计算按微秒精度对齐 Python，`timeAt` 使用相同网格，返回毫秒精度的 Date。

浏览器在切换数据集时中止旧请求，清理已有身份或 invalid manifest，拒绝和清单 schemaVersion、datasetId、datasetVersion 不一致的表。样例清单及所需表通过后才进入选中状态。Playwright 中实际从合法样例切到 HTTP 200 倒序清单，确认错误可见、旧数据版本消失，然后恢复到合法新版。

## 5. 依赖复装与跨环境结果

- `package.json` 无变动。`package-lock.json` 的 235 处下载前缀由腾讯镜像改为 npm 官方 registry，其他内容逐字节相同，版本、依赖图和 integrity 值均保留。
- Windows Node 24.19.0 与 npm 11.17.0 下检查了有效 registry 及用户/全局配置路径。复装显式使用两个独立的空 npmrc 文件和新缓存。官方地址对 tarball 请求返回 ECONNRESET，`npm ci` 退出 1。改用单次命令的 `--registry https://mirrors.cloud.tencent.com/npm/` 及另一全新缓存，`npm ci` 退出 0，安装 185 个包。后续测试和构建使用这套干净安装。未更改全局配置。
- WSL 可执行文件存在，但没有可用的 Linux 发行版，Docker 命令不可用。未访问另一成员的机器。已准备 [Ubuntu Node 22/24 工作流](../.github/workflows/frontend-build.yml) 和 [空缓存复验命令](../README.md)，工作流尚未提交、推送或运行。官方 registry 内容在受限网络外、Linux、Node 22 与 GitHub Actions 实机验证均待完成。
- `npm audit` 对官方审计端点仍未取得报告，退出 1。完整依赖审计待补。

## 6. 自动化与浏览器回归

| 检查 | 执行方式 | 退出码 | 通过 | 失败 | 未执行 |
| --- | --- | ---: | ---: | ---: | ---: |
| Python 依赖 | 项目 Python 3.13.2，`-m pip check` | 0 | 检查通过 | 0 | 0 |
| 项目 Python | `-m pytest -q -p no:cacheprovider tests` | 0 | 56 | 0 | 0 |
| 前端类型检查与生产构建 | `npm.cmd run typecheck`、`npm.cmd run build` | 0、0 | 两项检查通过 | 0 | 0 |
| 项目 Vitest | `npm.cmd test` | 0 | 23 | 0 | 0 |
| 项目 Playwright | 本机 Chrome，`npm.cmd run test:e2e`，另用静态服务器复验最终产物 | 0 | 6 | 0 | 0 |
| 原独立 Python | 原始 `test_boundary.py` | 0 | 16 | 0 | 0 |
| 原独立 Vitest | 原始 `audit-boundary.test.ts` | 0 | 7 | 0 | 0 |
| 原独立 Chrome | 原始 `browser-audit.mjs` | 0 | 28 | 0 | 0 |
| **用例合计** | Playwright 交叉复验只计一次 | — | **136** | **0** | **0** |

另外验证了 Draft 7 Schema 可解析，Ajv 严格模式可编译清单及全部十一张表。原 Playwright 命令在六条成功断言后，预览进程在本机沙箱中未自动退出。关闭本次运行且已确认的本地预览子进程后，命令报告 `6 passed` 并退出 0。最终构建产物另用独立静态服务器复跑同批测试，结果为 6 expected、0 skipped、0 unexpected、0 flaky。

| 路由 | 1440 × 900 | 1280 × 720 | 390 × 844 |
| --- | --- | --- | --- |
| `/` | PASS | PASS | PASS |
| `/canteen` | PASS | PASS | PASS |
| `/assistant` | PASS | PASS | PASS |
| `/analysis` | PASS | PASS | PASS |
| `/analysis/comparison` | PASS | PASS | PASS |
| `/analysis/technology` | PASS | PASS | PASS |

独立 Chrome 158 验证了 18 个路由/视口组合的直接访问、刷新、布局、主次导航、历史和无效路由回退，生产资源均从 `/smart-canteen-vis/` 供给。正常路径无未捕获脚本异常或非预期静态资源失败，缺省清单 404 与刷新取消属既有空状态流转。独立脚本还核对了样例、503、网络中断、异常 JSON、缺字段、倒序和 HTML 回退。截图与本次证据见 `TEMP/canteen-stage01-fix-20261205`，含 13 张截图。

## 7. 文件清单

| 类别 | 文件 |
| --- | --- |
| 修改的文档 | `README.md`、`docs/DATA_CONTRACT.md`、`docs/ARCHITECTURE.md`、`docs/COLLABORATION_GUIDE.md` |
| 修改的校验与 Schema | `algorithm/contract.py`、`data/contract.schema.json` |
| 修改的前端 | `frontend/package-lock.json`、`frontend/src/types/data.ts`、`frontend/src/utils/time.ts`、`frontend/src/services/data.ts`、`frontend/src/views/analysis/AnalysisView.vue` |
| 修改的测试 | `frontend/src/services/data.test.ts`、`frontend/e2e/site.e2e.ts` |
| 新增校验 | `algorithm/observations.py`、`frontend/src/services/strictJson.ts` |
| 新增测试 | `tests/data/test_dining_observations.py`、`tests/data/test_result_provenance.py` |
| 新增工作流与报告 | `.github/workflows/frontend-build.yml`、`docs/STAGE_01_FIX_REPORT.md` |

`.gitignore` 是任务前已有的修改。校园服务页面、视觉样式及历史验收报告没有编辑。隔离构建副本和本次空缓存目录已清理，工作区保留正常的已忽略构建产物 `frontend/dist`。

## 8. 遗留事项与第二阶段准备度

匿名事件、采样与聚合、版本化发布和浏览器加载已通过本机回归，具备第二阶段数据生成的接口基础。第一阶段仍保留有条件通过，团队需要补验官方 registry 空缓存复装以及 Linux runner 或实际协作成员环境，再正式放行。

其余待办包括生产环境 HTML 回退的区分、Playwright 预览进程在正常 Windows 环境的退出确认、全量依赖审计、远端 Pages 发布、赛事 AI 条款及选定外部资产许可证核对。Dionysus 环境与正式算法仍属后续阶段，本次未进入第二阶段。

