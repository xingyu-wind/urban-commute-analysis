# 正式 C 工作台实施与验收交付报告

日期：2026-11-13，Asia/Shanghai。项目：`D:/WindXingyu/Code/urban-commute-analysis`。

## 1. 完成状态与范围

开始实际HEAD为 `21bb8960a5ee70c7499069d8f5d7f012c6ace281`，分支 `codex/local-demo-registration`，工作区干净；已检查项目、相关目录及祖先路径，没有适用AGENTS.md。保留既有提交，无reset、覆盖、推送、合并或发布。

本轮已实现并验证：正式C首页、五入口公共框架、跨页城市/数据集及适用日期、分步数据管理、常见下载/中文文件名、就近反馈、真实上传/入库/预测闭环。正式入口不再依赖preview hash。使用已安装 frontend-design，路径 `D:/WindXingyu/Code/urban-commute-analysis/.agents/skills/frontend-design/SKILL.md`，原始Anthropic来源提交 `2c5958ecac7cee2b583967a2c4981d0f4a75c579`，未重复安装技能或增加UI库。

遵循“不全面重做”边界：交通分析内部图布局、完整预测视觉及大屏内部布局不重做，保留原计算和图表。大屏保留原交通面板及紧凑预测区，公共框架中有全屏/退出及返回入口。未增加算法、数据源、安装器或公网部署。

有限后端改动除文件名校验及displayName响应外，**增加历史导入列表的城市/数据集只读投影**，取自已确认配置，以满足历史归属要求；没有改变入库、训练、鉴权或发布的语义，也没有数据库迁移。该只读补充明确列入范围，不隐藏为纯前端改动。

## 2. 正式入口、启动与最终服务

- [正常首页](http://127.0.0.1:5173/) / [总览](http://127.0.0.1:5173/#overview)
- [交通分析](http://127.0.0.1:5173/#traffic)、[智能预测](http://127.0.0.1:5173/#prediction)、[数据管理](http://127.0.0.1:5173/#management)、[大屏](http://127.0.0.1:5173/#screen)
- [固定ALPHA比较条件](http://127.0.0.1:5173/?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19#overview)

项目根目录启动/正常停止：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1 -Stop
```

最终正式开发服务保持运行：启动器PID 43036，Java 8080/PID 39880，Vite 5173/PID 21836，项目MySQL由该受控实例管理。PID仅为本次记录。Windows正在运行的JAR不可重打包，曾出现rename失败；核对原受控启动器及Java命令后，用项目Stop入口正常停止并重新构建启动，没有按端口杀未知进程，持久数据保留。

写入验收的Java/Vite位于独立端口及新schema，最终全部由其测试驱动停止；正式5173没有用于故障注入、上传或训练。使用项目已配置包的MySQL/runtime及数据，运行的是当前源码JAR/Vite，不把旧包内UI当成果。

## 3. 公共框架、上下文与URL

`App.vue`拥有唯一正式导航及分析上下文；调用 `createOverview` 一次并provide给嵌入首页。`OverviewC embedded`仅渲染内容，没有第二套导航、目录和筛选状态。`PreviewRoot`保留A/B/C开发入口，但它们不进入正式产品导航。

| 行为 | 实现与实际验证 |
|---|---|
| 城市与所属数据集 | 常显城市下拉；切城市先选择其目录内数据集，不组合旧城市的数据集。真实ALPHA/BETA及各自数据集切换通过 |
| 统计日期 | 总览、交通分析、大屏共享UTC半开窗口；交通分析内部日期通过prop/event回写公共条件 |
| 预测 | 仅共享城市/数据集，按键重建清理旧结果；窗口仍由模型截止日决定，页面明确不采用统计日期 |
| 管理表单 | KeepAlive保留独立表单；当前筛选切BETA时，待操作的ALPHA导入信息不被覆盖 |
| 导入后入口 | 用户点击“查看分析/前往预测”后才刷新目录并切到导入的城市/数据集及最近实际有效日期；不自动训练 |
| URL及历史 | URL保存city/dataset/from/to，hash保存入口；用户筛选/导航push，初始规范化replace；刷新、前进后退通过 |
| 不合法链接 | 城市不存在、数据集无归属、无效日期会恢复有效项并显示“已恢复”说明，不悄悄伪装原条件成功 |
| 请求竞争 | 查询版本与历史恢复版本保护；实际暂缓ALPHA请求、先完成BETA再释放旧请求，选择及BETA数值保持正确 |
| 权限 | 沿用服务端会话与commute-auth-changed，登录/退出后预测权限重查；不把密码、Cookie或token写入localStorage/URL |

按需查询与页面请求失败替代原首页的常驻健康提示；不在未查询或失败后保留“服务正常”。对应App测试改为正式C及共享上下文断言，没有以删除安全/契约断言获得通过。原S8浏览器脚本只调整新控件定位、反馈区域及历史入口，保留原HTTP拒绝、不可未确认执行、成功导入和无溢出断言。

## 4. 数据管理操作流

1. **选择文件与预览**：当前步骤清楚；下载样例在次要详情区。上传反馈紧贴按钮。完成后折叠摘要，可选择新文件。
2. **字段与来源**：分时间/指标、单位/时间解释、城市/数据集、来源/覆盖四组；保留采集时间、单位、时区、CITY、使用权的人工确认。预览表局部滚动，确认成功只读，需要修订必须重传。
3. **质量报告**：真实总数、有效、文件内重复、缺失、错误计数；错误行可展开。REJECTED阻止入库。解释文件内重复与数据库既有记录的区别，统计可入库不等于可预测。
4. **成功结果**：真实新增/既有/文件内重复计数；新增0且既有4368明确为正常去重。提供查看分析、前往预测，后者仍须明确发起训练。
5. **历史任务**：与本次导入分标签；旧DATA_CONFLICT只在历史中标为历史失败，不混入本次结果。保留时间、状态、可提供的城市/数据集、失败重试及折叠追溯JSON/复制。研究或旧记录没有归属时明确说明，不推断为当前城市。
6. **高级研究路径**：独立折叠JSON确认与隔离研究导入，未改为正式城市入库。两种确认不可变约束保留，确认高级路径后不能再改城市映射绕过服务端限制。

新选文件清空旧提案、配置、质量及导入结果。上传响应有版本保护，子步骤卸载后晚响应不再emit旧确认/导入。提交中按钮禁用；加载/成功/失败有role=status反馈，没有伪造阶段或百分比。网络失败保留当前文件以便重试。

## 5. 文件名及私有存储

新增 `UploadFilename` 校验器：完整名称最多100个Unicode码点，首字符为字母/数字/下划线，后续允许Unicode字母/数字/组合标记及ASCII空格、括号、点、短横线、下划线；CSV/JSON扩展名不区分大小写。拒绝路径分隔符、连续双点、控制/格式字符、非法扩展名及超长名称。

原ASCII白名单使普通空格/括号及中文被拒绝，本轮把它们转为正例，而不是前端改名掩盖拒绝。后端仍真实校验，大小2 MiB、20,000行、400列、MIME、CSV/平面JSON内容检查均保留。

服务端只使用UUID私有目录和固定 `input.csv/json`，不把展示名拼入路径。响应新增displayName并更新OpenAPI成功schema；前端文件控件显示用户选择名，原始私有存储名独立。最终隔离库检查保留7个合法上传目录，原始文件名全为固定input名、父目录全为UUID，multipart临时文件为0，无escape.csv越界文件。

验证包括：

- 真实UI `alpha-synthetic (1).csv`、`城市交通 数据 (1).csv`；另以API导入 `BETA 城市数据.csv`。
- 服务端拒绝 `../escape.csv`、`a..b.csv`、非法exe、101码点名称、>2MiB、错误MIME及损坏CSV。
- 20项JUnit包含正例、反斜杠/正斜杠、冒号、换行/NUL/双向格式字符、扩展名、空格、完整长度边界。
- S8真实安全回归另核对反斜杠穿越、HTML伪CSV、伪JSON、嵌套JSON、重复键、解析失败、临时文件清理及无权限写入。

## 6. 关键文件与后端边界

| 文件 | 职责 |
|---|---|
| `frontend/src/App.vue` / `workbench.css` | 正式C公共框架、五入口、公共筛选、URL与导入上下文 |
| `frontend/src/preview/useOverview.ts` | 单一上下文工厂/注入、查询版本、URL恢复与无效条件恢复；开发预览仍可独立使用 |
| `frontend/src/preview/OverviewC.vue` | 可嵌入分析内容、正式“交通运行趋势”标题，保留原C真实数据表达 |
| `frontend/src/components/TrafficDashboard.vue` | 仅增加受控日期及回写事件，原图布局/聚合算法不重做 |
| `OperationsPanel.vue` / `CityUploadWizard.vue` | 当前/历史分区、分步确认、就近反馈、去重说明、权限与高级路径 |
| `backend/.../security/UploadFilename.java` | 展示名安全白名单与长度/扩展名校验 |
| `backend/.../security/Operations.java` | 调用文件名校验、返回displayName，补充历史只读归属投影；存储/确认/execute/训练语义不变 |
| `contracts/openapi.yaml` | 上传规则及新增displayName契约 |
| `frontend/tests/App.test.ts` / `ManagementFlow.test.ts` | 正式框架、归属、URL、导入状态与晚响应测试 |
| `scripts/run_product_acceptance.py` / `frontend/scripts/verify-product-rollout.mjs` | 新隔离schema真实浏览器闭环与截图矩阵 |
| `frontend/scripts/verify-formal-shell.mjs` | 正式演示服务只读复核及源码哈希 |

没有数据库迁移变更，没有修改ML、清洗入库、鉴权、发布实现，也没有更改依赖或框架。新空测试schema由已有V1–V7迁移初始化，正式演示库仍为已有版本7。

## 7. 实际测试与对账

| 层级 | 结果及边界 |
|---|---|
| 类型/构建 | 最终 `npm.cmd run build`含vue-tsc，通过；仍提示775.05kB主chunk大于500kB，未做分包/部署 |
| 前端单元 | 14文件、122项通过；最终机器JSON已保存。包含新6项管理流及大屏保留预测回归；原App布局断言按新产品行为迁移 |
| 后端文件名 | 20项JUnit通过，0失败/错误/跳过；随后package成功 |
| 静态契约 | OpenAPI validator通过；24正例、16反例、63个OpenAPI示例符合预期；不将静态检查冒充HTTP联调 |
| 完整浏览器 | full-final新schema运行退出0；真实上传、确认、入库、去重、切页、日期、历史、注册/登录/退出、读写权限、高级研究、故障及预测全部完成 |
| 原安全回归 | security-03退出0：495个真实HTTP检查、数据库/私有文件/Chromium验证通过；并发导入200/409、未登录/READER拒绝、不可变确认、失败重试及空闲会话失效保留（测试专用1分钟，正式20分钟配置未改） |
| 正式演示服务 | 只读脚本退出0，裸`/`直接显示正式C；三个视口、BETA跨页、日期、图表resize及大屏紧凑预测存在；writes=[]、newErrors=[] |

闭环数据影响仅发生在新隔离schema。最终该库ALPHA/BETA各4368条，重复导入不增加观测；故意冲突留下失败任务但不改变原城市观测。本次高级研究只产生隔离研究结果。原演示库没有本轮上传、训练或故障写入，没有清理已有账号、数据或预测。

独立从CSV按UTC `[2026-10-12,2026-10-19)` 计算ALPHA：28条，平均速度46.922857142857146，拥堵4.519285714285714；API分别46.922857、4.519286，页面46.92 km/h、4.52/10，与精度一致。BETA也保存独立对账。真实重复上传显示新增0、既有4368、文件内重复0。

从本轮成功导入明确发起实际训练/评估/发布：最终模型random_forest，8条回测评估，数据截止2026-10-19T00:00:00Z，页面显示7个预测日期（10/19至10/25）。实际结果和输入/批次追溯保存于actual-prediction.json。合成回测结果不代表真实交通准确率。

已有失败重跑没有删除：full-01为脚本过早释放路由；security-01为旧DOM定位；security-02发现真实长哈希窄屏溢出并修复；full-02未等待退出完成就并行发权限探针，出现500，改为等待登录表单及auth/me=401后测试。full-03及最终full-final、security-03均通过。该退出进行中并行直接API的500没有作为匿名拒绝通过证据，也没有扩展修改鉴权逻辑；专项竞态诊断留给独立验收决定。详见attempts.json及原输出目录。

## 8. 截图、日志与机器证据绝对路径

证据根目录：

`D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/C-Workbench-20261113`

正式服务当前源码截图：

- `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/C-Workbench-20261113/formal/formal-overview-1920x1080.png`
- `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/C-Workbench-20261113/formal/formal-overview-1366x768.png`
- `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/C-Workbench-20261113/formal/formal-overview-390x844.png`

数据管理截图目录绝对路径：`D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/C-Workbench-20261113/workflow/`。

| 状态 | 1920×1080文件 | 1366×768文件 | 390×844文件（完整长页） |
|---|---|---|---|
| 选择文件 | management-file-1920x1080.png | management-file-1366x768.png | management-file-390x844.png |
| 字段确认 | management-fields-1920x1080.png | management-fields-1366x768.png | management-fields-390x844.png |
| 质量报告 | management-quality-1920x1080.png | management-quality-1366x768.png | management-quality-390x844.png |
| 实际成功入库 | management-success-1920x1080.png | management-success-1366x768.png | management-success-390x844.png |
| 就近网络失败 | management-nearby-network-error-1920x1080.png | management-nearby-network-error-1366x768.png | management-nearby-network-error-390x844.png |
| 历史与当前分离 | management-history-1920x1080.png | management-history-1366x768.png | management-history-390x844.png |

其他截图有去重成功、问题样例质量拒绝和正式首页。字段截图为同视口完整长页，其他桌面步骤为实际视口当前区域；截图不含密码、Cookie或token。首轮空库的文件选择/字段确认阶段尚无分析城市，不能用静态ALPHA指标冒充已有观测；入库后首页均为真实ALPHA七日窗口。

关键机器文件（均在上述证据根目录）：

- `workflow/browser-results.json`、`alpha-reconciliation.json`、`beta-reconciliation.json`、`actual-prediction.json`。
- `isolated-summary.json`、`isolated-database.json`：真实行数、固定存储名、临时文件为0、专属schema、进程清理。
- `security/summary.json`、`http.json`、`filesystem.json`、`database.json`、`browser-summary.json`、`s9-denied-writes.json`。
- `formal/formal-browser.json`：正式服务只读证明、源码SHA-256、字体/布局和预期控制台状态。
- `validation/frontend-tests.json`、`frontend-build.txt`、`filename-tests.json`、`contracts.txt`、`openapi.txt`。
- `transcripts/workflow-java.txt`、`workflow-browser.txt`、`security-java.txt`、`security-browser.txt`。
- `manifest.json`：所有选取证据文件的字节与SHA-256；`attempts.json`：所有重跑结果及保留的隔离schema。

原完整输出保留在 `D:/WindXingyu/Code/urban-commute-analysis/outputs/product-rollout/`，模型/原始私有文件保留在 `data/private/product-acceptance-*`，未纳入Git。没有复制DPAPI秘密、环境凭据、原始Cookie、HAR或浏览器trace。

## 9. 版本、工作区与复现

本报告随本轮本地提交，提交号见最终回复及 `git log -1`。原C、A/B提交保留，没有修改其他任务已有内容（开始工作区为空）。未推送、合并、Release、安装器或公网发布。

复现使用说明：`D:/WindXingyu/Code/urban-commute-analysis/docs/guides/c-workbench.md`；设计/上下文：`D:/WindXingyu/Code/urban-commute-analysis/docs/design/workbench-c-integration.md`。

## 10. 已知问题、未验证与下一轮

- 尚未进行真实投影仪、屏幕阅读器或剪贴板授权场景的专项验收；原生焦点/语义和复制失败回退已实现，不声称完成正式无障碍审计。
- 每个真实演示城市目前仅一个数据集，已验证归属切换；多数据集选择由单元测试覆盖，未宣称真实多数据集端到端覆盖。
- 主chunk仍约775kB，后续可做按页分包；本轮未迁移依赖或部署。
- 分析、完整预测和大屏的内部视觉尚保留既有结构，下一轮按已选C规范逐页细化；不是本轮未完成的全面改版。
- 当前页面没有自动刷新跨用户/外部工具修改的目录；使用公共刷新按钮重新读取。预测页已发布结果按原逻辑更新，预测窗口不受统计日期强制覆盖。
- 退出进行中的并行直接HTTP写探针曾出现500，常规退出完成后的匿名401与READER403已验证。未扩展修改鉴权、没有把该并发边界宣称已修复。
  后续专项修复及隔离复现证据见 `docs/stage-reports/Logout-Upload-Race-20261113.md`；本条保留为该阶段当时的验收边界。
- 原阶段DOM验收脚本并非全部迁移；本轮以新闭环脚本、正式只读脚本及更新后的S8脚本为基准。不声称重跑旧安装器、集群、USB、故障杀进程/重启及全部科学测试；科学实现未改，实际受控训练发布已执行。

建议顺序：独立验收本轮状态/数据闭环及权限 → 评估退出并发边界 → 交通分析内部密度 → 预测比较/任务信息层级 → 独立大屏 → 分包和专项可访问性 → 经单独授权再讨论打包/发布。
