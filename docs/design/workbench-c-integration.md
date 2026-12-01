# C 正式框架与跨页上下文

2026-11-15：总览并入交通分析。原 C 设计与实施经过保存在 [C 设计推演](overview-c-plan.md)、[原总览报告](../stage-reports/Overview-C-20261113.md)、[原工作台报告](../stage-reports/C-Workbench-20261113.md)，这些记录不改写为当前行为。

## 当前结构

```mermaid
flowchart LR
  URL[URL 城市/数据集/from/to 与 hash 历史] <--> App[App 公共目录与筛选]
  App --> Traffic[TrafficDashboard 指标/日小时趋势/区域/道路]
  App --> Prediction[PredictionPanel 城市/数据集]
  App --> Management[独立上传表单]
  App --> Screen[既有交通大屏与紧凑预测]
  Traffic --> Warehouse[按需展开数仓快照与同窗比较]
  Management -->|用户点击导入结果入口| App
```

- 主导航仅有交通分析、智能预测、数据管理；大屏位于右上角，Logo 和大屏返回均进入分析。默认及未知 hash 归入 `#traffic`，旧 `#overview` 原地 replace 为 `#traffic`，保留查询条件。四个有效业务 hash 可直接访问。
- App 调用 `createOverview({syncUrl:false,autoLoad:false,statistics:false})` 管理目录和日期；TrafficDashboard 是正式统计的唯一查询及展示入口。刷新公共目录时旧面板卸载，恢复后重新读取，保持请求版本保护。正式 App 不引用 OverviewC；PreviewRoot 异步加载历史预览，OverviewC 的嵌入模式和已无调用方的注入路径已清理。
- 日期仅在 App 呈现一套。TrafficDashboard 通过 dateWindow / windowChanged 受控联动；独立组件使用时可显示自己的日期输入。日/小时趋势共用同一接口与指标定义；日最长 366 天，小时最长 31 天。恢复城市/数据集时检查归属，无效日期恢复最近有效范围并提示。
- URL 初始化、刷新及旧链接规范化用 replace，用户条件和导航用 push；popstate/hashchange 恢复条件。离开大屏时同步退出浏览器全屏；拒绝全屏时提供提示和返回路径。
- 预测只接收城市和数据集，日期由已发布模型截止日决定。KeepAlive 保留独立上传表单；入库不触发训练，用户点击结果入口才切换分析上下文。训练发布、权限、接口和后端均不变。

## 视觉与信息顺序

延续 C 配色：正文石墨 `#20383e`、操作/速度蓝绿 `#176b6b`、浅底 `#f3f6f5`、周末 `#e6f1ec`、拥堵棕色 `#b16d37`、边线 `#d4dfdc`。本地 Microsoft YaHei/PingFang SC/Segoe UI，正文 14–16px、标题 26–36px、速度主指标 48–60px；三指标按权重排列而非重复卡片。

顺序为条件、三指标、城市剖面与确定性描述、空间细节、预测入口与折叠说明/数仓。速度折线与拥堵柱使用上下对齐、独立零起点轴，拥堵保持 0–10，UTC 周末着色；日小时共用，保留 tooltip、滚轮及底部缩放条。手机图表内部横向滚动到最低 650px，整体页面不横溢；导航转为顶部流式。

描述仅取实际观测极值，小时使用“时段平均速度”，缺失不补零或连线。空间层级独立；CITY-only 数据显示区域、点位和道路空态，保留预测入口。来源标记常显，完整范围与统计口径折叠，不推断通勤人数、个人 OD 或真实准确率。
