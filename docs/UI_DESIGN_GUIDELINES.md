# 界面设计规范

品牌「食序 Smart Canteen Vis」。品牌文案为「让就餐更有序，让等待少一点。」统一设计变量位于 `frontend/src/styles/base.css`。

| 用途 | 颜色 |
| --- | --- |
| 森林绿、草木绿、米白、暖橙 | #173E32、#4D9773、#F5F6F0、#D7A16A |
| 大一、大二、大三、大四 | #6197BB、#64AB87、#D9B363、#A18BC5 |
| 空闲、适中、拥挤 | #77AE87、#DCC080、#D98C7A |

使用系统中文无衬线字体、Lucide 图标、共享间距和 18px 卡片圆角。导航允许换行，窄屏图表网格折为单列。交互目标至少 44px，状态以文字传达，选中导航还有下划线。图表采用 `panel chart-panel`，通过 `DataStatus` 展示加载、空数据或错误。后续图表应提供点击和触摸选择、键盘可达的控制及可读标签。

分析区使用 28px 品牌、20px 一级导航、19px 二级导航、40px 页标题、18px 正文副标题、17px 筛选与操作、22px 图表标题、16px 说明及坐标轴。主要控件为 44px 或更高，独立时间标记为 15px，网络标题与统计分别为 20px 和 18px。响应式 SVG 将视口宽度映射为实际绘制宽度，Canvas 以 CSS 像素设置字体后按设备像素比绘制。

| 专业模式 | 学生模式 |
| --- | --- |
| Temporal Network | 就餐人群网络 |
| Temporal Resolution | 观察时间范围 |
| Colored Barcode | 人群演化图 |
| Connected Component | 相互关联的就餐人群 |
| Node-link Diagram | 人群关系图 |
| Merge | 人群汇聚 |
| Split | 人群分散 |
| Suggestion Curve | 智能观察尺度推荐 |
| Bottleneck Distance | 网络结构变化程度 |

连通分量描述直接或间接接触。图例及解读需明确其时间范围，避免把跨时接触解释为同地同时聚集，拥堵判断另需在场人数、容量或排队指标。
