# 交通分析与总览合并交付记录

日期：2026-11-15（Asia/Shanghai）。起始 HEAD `9e0fce5`，现有分支 `codex/local-demo-registration`；开始时工作区干净，未发现适用的 AGENTS.md。已阅读根与前端 README、C 工作台设计、使用指南和历史 C 报告，使用仓库 frontend-design 技能延续现有视觉。

## 页面及实现

- 正式侧栏仅有交通分析、智能预测、数据管理；无 hash 默认进入 `#traffic`，旧 `#overview` 使用 replace 跳转并保留查询条件，Logo 返回分析。其他四个业务 hash 保留直接访问。
- 大屏改由右上角“进入大屏”打开，保留原深色交通和紧凑预测展示、浏览器全屏/退出、Esc 和拒绝全屏提示；“返回分析”及“调整分析条件”保留同一城市/数据集/历史日期。
- TrafficDashboard 集中呈现三指标、上下对齐的速度折线/拥堵柱、UTC 周末与实际极值描述。日/小时切换、tooltip、缩放条、滚轮、趋势表、区域对比与点位联动、道路筛选及分页均保留；只有一套公共历史日期。
- 保留数据集、来源、全量分层范围、窗口、统计口径和请求追溯，长说明折叠；保留数仓快照与同窗比较。CITY-only 只显示真实城市观测，空间区域、地图及道路为空态，不补造明细。
- 分析提供“前往智能预测”，沿用城市与数据集，明确窗口由已发布模型数据截止日决定。没有修改后端接口、指标计算、权限或训练发布逻辑，没有引入自动训练。
- App 不再加载独立 OverviewC 或重复请求统计。清理已无调用方的 embedded/注入路径；历史 A/B/C 预览异步加载，历史设计报告和截图保留。补充了历史预览 hash 的归属处理，避免正式路由规范化抢先覆盖预览入口。

## 验证及证据

| 检查 | 结果 |
|---|---|
| `npm.cmd run build` | 通过，包括 vue-tsc；仍有主图表依赖 chunk 超过 500 kB 的体积提示，无构建错误 |
| `npm.cmd test -- --reporter=dot` | 14 个文件、134 项测试全部通过 |
| `node frontend/scripts/verify-formal-shell.mjs frontend/outputs/unified-analysis-20261115`（仓库根目录） | Chrome 157.0.8103.52、本机已有 Java/Vite 服务，真实接口只读验证通过，没有成功响应 Mock，没有写请求或页面异常 |
| 默认地址、旧链接、直接 hash | 默认分析；旧链接规范化保留 city/dataset/from/to；traffic/prediction/management/screen 直接访问通过 |
| 条件与导航 | 城市/所属数据集、日期跨页与大屏往返、Logo、后退/前进、刷新恢复通过 |
| 全屏 | 实际 requestFullscreen / exitFullscreen 通过；拒绝分支由组件测试覆盖 |
| 分析能力 | 实际日/小时切换，168 小时桶/7 日表，观测文案与真实值、CITY-only 空态通过；区域/关键词/每页条数/分页请求由组件契约样例测试覆盖 |
| 响应式 | 1920×1080、1366×768、390×844 全页无横溢；窄屏图表内部至少 650px 并可横向滚动；截图检查后修正数值挤压与缩放条重叠 |
| 历史预览 | C 预览可正常进入并返回合并分析，预览相关组件测试通过 |
| 差异检查 | `git diff --check` 通过 |

证据：[构建](evidence/Traffic-Unification-20261115/build.txt)、[测试](evidence/Traffic-Unification-20261115/tests.txt)、[浏览器结果与源码哈希](evidence/Traffic-Unification-20261115/formal-browser.json)。

截图：[1920 桌面](evidence/Traffic-Unification-20261115/traffic-1920x1080.png)、[1366 桌面](evidence/Traffic-Unification-20261115/traffic-1366x768.png)、[390 窄屏](evidence/Traffic-Unification-20261115/traffic-390x844.png)、[大屏](evidence/Traffic-Unification-20261115/screen.png)。这些均为当前源码与原创合成数据，不代表真实城市交通或真实交通预测准确率。

## 验证限制

当前运行服务的 ALPHA/BETA/SHORT 演示数据没有区域和道路观测；有数据的区域点位联动、道路筛选分页通过契约样例组件测试，本次没有真实空间数据的浏览器联调。当前 ALPHA 数据集无已发布 Hive 快照，浏览器确认数仓真实空态；有快照及同窗比较的计算由既有 warehouse 测试覆盖。本次未重新执行上传入库、训练发布或重启后端完整链路；相关组件测试全部通过，现有发布结果可读，不把页面调整验证冒充重新训练或真实精度验证。当前浏览器验证为本机 Chrome，不宣称其他浏览器/平台已测。

本次没有安装包、正式 Release、部署或 PR 合并；未停止或重启已有服务，也没有业务写入。

## 文档与脚本同步

已更新根 README、frontend README、文档索引、C 工作台使用说明、工作台通用指南、竞赛演示步骤、C 框架与上下文设计。历史阶段报告保持当时事实。当前正式只读验收脚本已按新结构更新；完整隔离产品验收及重启检查脚本的旧导航/指标选择器同步更新，但本次未重跑会写入及训练的完整隔离产品验收。
