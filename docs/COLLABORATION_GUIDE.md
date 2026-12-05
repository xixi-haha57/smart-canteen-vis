# 协作指南

核心成员维护 `algorithm`、`data` 契约、`scripts`、`tests`、共享数据服务和人群分析的三个页面。校园服务成员负责 `views/home`、`views/canteen`、`views/assistant` 的完整页面及整体界面优化和移动适配。公共布局、设计变量、共享类型和路由改动先在两人间协调。

从确认过的 `main` 基线开发，核心工作分支使用 `feature/core-vis`，服务页面使用独立功能分支。各分支提交前运行相关检查。锁文件随依赖配置一起变动。合并前双方核对契约和路由影响。

页面用 `loadManifest` 和 `loadTable(manifest, kind)`。处理 ready、empty 与 error，接受清单中的来源和版本。跨页共享筛选通过 Pinia 更新。高亮单独调用 `setHighlight`。算法预筛选变动后匹配同一范围的预计算结果或重新离线计算。不得独立产生随机展示数据或将测试入口当成生产入口。

现有 1.0.0 数据仍可用于页面联调。使用 1.1.0 时给清单和全部登记表统一标注 schemaVersion，并递增 datasetVersion。校园服务页可先沿用聚合表，遇到 `traffic.floorId === null` 时按食堂总量处理，避免再和单层行相加。只有完整、匿名且来源允许的个人事件日志才登记为 `diningEvents`。

交换锁文件后按 README 用空缓存运行安装和构建，并记录操作系统、Node 版本及实际 registry。前端构建工作流在推送 `feature/core-vis` 时运行，包括首次发布，也会响应相关文件变更的拉取请求。工作流使用 Ubuntu 上的 Node 22 和 24 做空缓存验证。
