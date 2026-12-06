# 统一数据契约

第三阶段算法使用与仿真 1.2.0 分离的版本化伴随表。保留仿真发布和旧表，来源身份、范围、节点模式和实现版本固定在算法清单中。新算法表由 `data/zigzag.schema.json` 校验。参阅[算法数据及联调](ALGORITHM_DATA_GUIDE.md)。

## 1.2.0 仿真扩展

现行读取器同时支持 1.0.0、1.1.0 与 1.2.0。1.2.0 保留两代既有接口，并为仿真清单增加可选 `simulation` 元数据。元数据记录完整参数、配置版本及哈希、生成器版本、学生规模、算法与推荐状态。生成发布仍需核对三项版本身份。新增 `layouts`、`spatialFrames` 和 `preview` 表。目录 `scenarios.json` 仅记录场景、活动版本和显示名，场景切换读取不可变版本中的独立清单。

`diningEvents` 在仿真导出中提供 `atSecond` 和 `seatId`，事件 `cancel-queue` 表示因关窗离开原队列，随后可重新排队。仿真学生表包含设施偏好、到达秒、步速、用餐时长、错峰偏移和结束状态。队列的 `open`、`servingCount`、`serviceCompleted`、`waitSamples` 和 `actualWaitTotalSeconds` 区分即时状态、累计完成和实际等待。字段与联调用法见[仿真数据指南](SIMULATION_DATA_GUIDE.md)。

[共享 JSON Schema](../data/contract.schema.json) 定义每个字段的结构、类型、必需性和取值。Vue 使用 [TypeScript 类型](../frontend/src/types/data.ts)和 Ajv 检查响应。离线发布用 [Python 校验器](../algorithm/contract.py)验证整个数据集的跨表约束。

## 版本、来源与路径

`manifest.json` 和每张表均包含 `schemaVersion`、`datasetId` 和 `datasetVersion`，三项必须完全一致。表另有 `kind: TableName`、`origin: "observations" | "computed"`、`rows: Row[]`。读取器支持 1.0.0 和 1.1.0。1.1.0 增加可选的 `diningEvents`、食堂级 `traffic` 及可选座位占用率。原十表的文件名和既有字段继续可用。迁移时整个导出统一设置 schemaVersion，并递增 datasetVersion。旧版目录仍可读取。ID 使用小写字母、数字、连字符及下划线。食堂、楼层、区域、窗口共享场所 ID 命名空间，学生 ID 在数据集内唯一。跨版保持实体标识稳定。

| 清单字段 | 类型与说明 |
| --- | --- |
| label | string，数据集显示名称 |
| source | synthetic 仿真、anonymous-statistics 真实匿名统计、fixture 测试样例 |
| seed | 非负整数或 null。匿名统计为 null，1.1.0 仿真必须提供实际种子 |
| generationStatus | fixture、generated 或 validated，fixture 与来源一起出现 |
| timeZone | 固定 Asia/Shanghai |
| startTime、endTime | ISO 时间戳，含 +08:00，采样端点包含在范围内 |
| sampleIntervalSeconds | 正整数，基础采样间隔 |
| periods | 数组，每项为 id、label、startIndex、endIndex |
| availableTables | 已登记的表名数组，可为空 |

前端读取 `BASE_URL + data/manifest.json`，再从 `data/<datasetId>/<datasetVersion>/<kind>.json` 取表。缺失清单代表暂无发布数据，未登记表代表未提供，登记后缺失属于错误，`rows: []` 表示合法空表。Fixture 单独存放、显式加载。发布脚本拒绝 fixture，先写不可变版本目录，再原子替换根清单。清单与表的存档版本供相应页面按需复用。JSON 禁止非有限数、重复键和个人身份字段。前端对结构、标识和清单时间做运行时校验，跨表校验在发布前完成。为兼容开发服务器的 HTML 回退，清单返回 HTTP 200 HTML 时仍显示为空状态。

## 表字段

下表省略公共封装字段。所有 ID、标签、版本、消息为字符串。计数和索引为非负整数。时长是秒，服务能力的例外字段 `serviceCapacityPerMinute` 以人/分钟计。可空字段须明确传 null。

| 文件 | 一条记录的字段 |
| --- | --- |
| canteens.json | id、label、capacity、floors。每层含 id、label、capacity、areas（id、label、capacity）、windows（id、label、serviceCapacityPerMinute） |
| students.json | id、grade（year1 至 year4），匿名节点 |
| contacts.json | canteenId、floorId、timeIndex、sourceId、targetId，同场所同刻无向边去重 |
| occupancy.json | canteenId、floorId、timeIndex、areaId、presentCount、diningCount、occupiedSeats。1.1.0 可附 seatOccupancyRate |
| queues.json | canteenId、floorId、timeIndex、windowId、queueCount、serviceCapacityPerMinute、estimatedWaitSeconds（可空） |
| traffic.json | canteenId、floorId、timeIndex、entries、exits、presentCount。1.1.0 中 floorId 为 null 代表整座食堂，字符串代表对应楼层 |
| diningEvents.json | 仅 1.1.0 可选。studentId、canteenId、floorId、timeIndex、order、event、windowId、areaId、initialState |
| resolutions.json | scope、algorithmVersion、alignment、candidates、recommendedDurationSeconds（可空）。候选项含 durationSeconds、bottleneckDistance（可空）、normalizedScore（0 至 1 或 null） |
| barcodes.json | scope、window、algorithmVersion、intervalId、birthStep、deathStepExclusive（可空）、samples、events |
| snapshots.json | scope、window、algorithmVersion、timeIndex、nodes（学生 ID）、edges（sourceId、targetId）、windowContactNodeCount |
| recommendations.json | canteenId、periodId（可空）、generatedAt、targetStartTime、targetEndTime、methodVersion、basis（table、timeIndex、floorId）、message |

`scope` 含可空的 canteenId、floorId、periodId，以及 grades、startIndex、endIndex。floorId 有值时需要对应 canteenId。grades 为空代表所有类别。范围端点包含在内。预筛选改变算法输入与结果缓存键；图上高亮只改变渲染样式。缓存键包含数据集身份、算法版本、范围、筛选、窗口及观察时刻。

## 就餐事件与统计口径

`diningEvents` 仅用于仿真导出和接口样例。登记该表即声明它从初始时刻起完整覆盖整个数据集的匿名行为，空表表示全程无人在场。每个学生同一时刻至多有一个在场状态，可先离开再入场。事件以 `(timeIndex, order)` 升序重放，`order` 在同一个 timeIndex 内唯一，不要求从零开始或连续。

| 事件值 | 含义及所需关联 |
| --- | --- |
| initial | 仅在索引 0，每位初始在场学生一条，`initialState` 必填。其他事件的 `initialState` 为 null |
| enter | 穿过食堂入口，进入 `present` |
| choose-window | 选择窗口并进入 `window-selected`，需 `windowId`，排队前可重新选择 |
| start-queue | 在已选窗口开始排队，进入 `queuing` |
| start-service | 在已选窗口开始服务或取餐，进入 `serving`。可直接服务，也可从排队进入 |
| seek-seat | 服务结束，进入 `searching`，可提供正在寻找座位的 `areaId` |
| start-dining | 从寻找座位进入 `dining`，需 `areaId`，每人占一席 |
| end-dining | 结束就餐，释放座位并进入 `finished` |
| move-floor | 同食堂内从当前楼层移动到记录指定楼层，保持 `present`、`searching` 或 `finished` 状态 |
| exit | 从任意在场状态离开，释放窗口或座位，记录原所在楼层 |

每行均有学生、食堂和楼层的稳定 ID。未使用的窗口、区域填 null。初始状态可为表中的任一在场状态，窗口相关状态必须提供该楼层的窗口，就餐状态必须提供该楼层的座位区域。

- 采样索引从 0 到 `lastIndex = (endTime − startTime) / sampleIntervalSeconds`，两端都含在采样网格内，范围必须整除。索引 0 代表起点的初始快照，可有在场人员。1.1.0 索引 0 的 entries 和 exits 均为 0。旧版的第一个已提供样本保留原字段值并作为守恒起点。
- 索引 i > 0 的入场与离场分别统计 `(t[i−1], t[i]]` 内对应边界的穿越事件次数。先应用该区间内全部有序事件，再取 t[i] 的状态快照。楼层进出包含同食堂内部的跨层移动，食堂进出只统计穿过食堂边界。最后一帧应用同样口径，可保留仍在场的学生。
- 对同一食堂或楼层的每对相邻观测，须满足 `presentCount[i] = presentCount[i−1] + entries[i] − exits[i]`。缺一帧即中断这项相邻检查，后续可从新的连续段计算。有完整事件日志时，每个已提供观测仍和日志比对，即使中间缺少聚合采样。完整楼层快照的在场和须等于同刻已有的食堂总量。
- 在场为实时快照人数。排队是 `queuing` 的窗口人数，取餐是 `serving`，寻找座位是 `searching`，就餐是 `dining`。其余在场者处于 `present`、`window-selected` 或 `finished`。完整事件日志下各状态互斥并覆盖全体在场人员。公开聚合表只提供其中一部分，不强制其部分字段和等于在场人数。窗口队列合计不得超过对应的楼层或食堂在场量，1.1.0 的非空队列须有匹配客流观测或完整事件日志。
- 区域 presentCount 统计当时具备该区域位置的座位寻找者和就餐者，diningCount 统计区域就餐者。完整仿真日志每位就餐者对应一个占用席位，校验所有已提供的客流、排队和区域记录与日志重放一致。占座不得超过区域容量。有容量时 `seatOccupancyRate` 为 `occupiedSeats / capacity` 的 0 到 1 小数，校验绝对误差不大于 1e-9。容量为 0 时该字段如提供必须为 null，旧表可由直接字段派生。
- `windowContactNodeCount` 是接触窗口图边不同端点的累计人数，只用于窗口网络。它与瞬时在场、取餐、找座和占座各自有独立口径。

## 时间与算法数据

`timestamp = startTime + timeIndex × sampleIntervalSeconds`。内部时长统一用秒，显示分钟时除以 60。窗口 `{durationSeconds, alignment}` 使用半开区间。从观察时刻 `t` 计算，centered 为 `[t−duration/2,t+duration/2)`，trailing 为 `(t−duration,t]`。接触事件只从 scope 内的采样记录取值。中心窗口可包含观察时刻之后的记录，用于历史回顾。

条形码保留算法步 `[birthStep, deathStepExclusive)`，null 表示持续到该序列结束。此版约定相邻快照间放置一个桥接复形，从 0 起编号，`2 × (timeIndex − scope.startIndex)` 对应快照，夹在其中的奇数步对应桥接。后续对照作者实现时需验证该步映射，变更时提升契约版本。展示条以 intervalId 标识，samples 保存 timeIndex 与 components 数组，分量项含 componentId 及 memberIds。区间与分量按同一版本、筛选和窗口下的样本映射，可从 memberIds 得到规模和年级构成。仅在桥接步存在的区间可没有快照样本。events 的 timeIndex 代表转移后的采样时刻，fromComponentIds 须在上一采样解析，toComponentIds 须在该采样解析，作用域、算法版本和窗口相同。相同上下文下的尺度结果、快照时刻及条形码区间 ID 分别唯一。

快照每条边需要同场所筛选和时间窗口内的真实接触记录。快照 nodes 可含孤立节点，空节点与空边为合法空图。校验器检查边的证据，不重新计算完整算法结果。连通分量包含间接接触关系，校园拥堵判断单独使用现场客流、容量及队列数据。

未来就餐建议必须追溯到已有的客流、座位或排队记录，basis 以该食堂的表、楼层和采样索引定位支持观察。证据时刻不得晚于 generatedAt，目标时段在 generatedAt 之后或从该时刻开始。拓扑分辨率仅描述合适的观察尺度，学生就餐建议由独立规则与观测产生。

### 第三阶段伴随结果的展示约定

以上半开区间对应仿真契约内的旧算法表。独立 ZigzagNetVis 伴随结果使用采样索引闭合窗口 `[windowStartIndex, windowEndIndex]`，在分析范围边缘截断，专业参数 r 表示边界之间的采样步数。条带几何根据已验证的偶数步成员样本绘制，奇数步表示并集。按年级和分量高亮只更新展示。伴随结果 1.0.1 继续使用既有 JSON Schema，仿真契约保留 1.2.0。[工作台数据接口](ALGORITHM_DATA_GUIDE.md)

第五阶段预筛选沿用伴随表的 `grades`、`canteenId`、`startIndex` 和 `endIndex`。实验摘要由独立的 `data/experiments.schema.json` 验证，仿真导出继续使用 1.2.0，新实验目录不改变既有算法索引。[实验数据指南](EXPERIMENT_DATA_GUIDE.md)

真实问卷为独立聚合契约 1.0.0，`source_type: survey`，以 `data/survey.schema.json` 校验。问卷引导的合成观测继续采用仿真契约 1.2.0，清单以 `survey-informed-synthetic` 标示，与原四场景的 `synthetic` 区分。保留的实地监测标识暂无发布数据。[问卷数据接口](SURVEY_DATA_GUIDE.md)
