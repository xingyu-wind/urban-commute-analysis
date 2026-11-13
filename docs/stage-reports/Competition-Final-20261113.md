# 竞赛样机最终展示收尾

日期：2026-11-13，Asia/Shanghai。项目：`D:/WindXingyu/Code/urban-commute-analysis`。

**结论：已达到“本机竞赛样机可完整演示”。阻断项：无。** 三页统一、真实闭环、浏览器全屏、固定启动/停止、重启持久性及演示说明均完成；本轮到此收口。

## 范围与版本

初始HEAD `5a536326d8ec721459e86bc020228172638c1716`，分支 `codex/local-demo-registration`，工作区干净。检查项目及祖先目录，无适用AGENTS.md；已读取frontend-design及指定的C集成、C阶段、退出并发报告。沿用C色彩、字体和公共上下文，没有重新选型。

没有修改后端业务、身份快照、鉴权、数据库迁移、模型科学逻辑、评估或发布准入；没有增加算法、数据源、UI库或框架。没有清空演示库、安装器、PPT、视频、推送、合并或公网发布。本报告与本轮代码本地提交，准确提交号见 `git log -1` 及最终回复。

## 三页变化与截图

| 页面 | 修改前 | 修改后与实际截图 |
|---|---|---|
| 智能预测 | 任务长编号与说明占据阅读前部，评估表藏在技术详情中，沿用旧配色和密度。 | 截止时间→真实任务→历史实线/预测虚线及七点表→验证/测试比较→折叠追溯。运行/失败时保留旧发布有明确标签，成功自动刷新，无伪造进度。[1920截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/prediction-final-1920x1080.png)、[1366截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/prediction-final-1366x768.png) |
| 交通分析 | 重复日期表单常驻，主趋势与区域同排，无区域数据仍占大块空图。 | 公共日期常显，原粒度和日期查询折叠保留；指标→通栏主趋势→区域/道路，空状态紧凑；空间点位仅有坐标时显示，CITY/REGION/ROAD仍独立。[1920截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/traffic-final-1920x1080.png)、[390截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/traffic-final-390x844.png) |
| 全屏大屏 | 普通工作台侧栏、筛选和多分析面板延伸到展示视图，字号偏小。 | 独立深蓝绿投影视图，隐藏侧栏和常驻表单，突出城市/来源/时段、真实截止、指标、主趋势与已发布七日结果；通过“调整分析条件”返回分析。[1920截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/screen-final-1920x1080.png)、[1366截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/screenshots/screen-final-1366x768.png) |

手机模型比较采用表格内横向滚动，保持小数完整，不造成整页溢出：[最终390截图](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/formal-restarted/prediction-mobile.png)、[横向滚动后的误差列](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/formal-restarted/model-mobile-scrolled.png)。这两张来自正式源码服务的既有发布，只读复核，不计作本次新训练。

历史实拍参考：[旧分析内部布局](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/UI-Workbench/screenshots/traffic-1366.png)、[旧大屏](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/UI-Workbench/screenshots/screen-model-1366.png)、[旧预测](D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/City-Workflow-20261107/alpha-prediction.png)。这些为历史阶段截图，非同一批次或本轮重跑；修改前行为以初始HEAD源码为准。

## 固定入口与6分钟演示

- 启动：[根目录start-dev.bat](D:/WindXingyu/Code/urban-commute-analysis/start-dev.bat)；停止：[根目录stop-dev.bat](D:/WindXingyu/Code/urban-commute-analysis/stop-dev.bat)。运行当前源码，入口 [http://127.0.0.1:5173/](http://127.0.0.1:5173/)，不用preview或旧T2程序。
- 完整讲解、准备清单、样例位置、预期数值、错误处理和本机依赖：[competition-demo.md](D:/WindXingyu/Code/urban-commute-analysis/docs/guides/competition-demo.md)。顺序：启动登录→上传ALPHA→确认与质量→入库→统计→明确生成预测→等待时讲质量和模型比较→结果及追溯→BETA隔离→大屏。
- 样例位于 `D:/WindXingyu/Code/urban-commute-analysis/frontend/public/demo/`，页面也可下载。A/B是原创合成数据，不含预置预测；解析、入库、训练、评估、发布实际执行。预测从模型截止日开始，不代表当前日期后的实时交通。
- 本机依赖Java 21 JDK、Node.js 24、项目Python科学计算环境及锁定依赖、MySQL 8.4和既有受控运行时/DPAPI配置；不是可直接分发到新机器的安装包。

## 本轮真实闭环与数据对账

最终隔离库：`s3test_142171d4531d4fe1bcec01422ee31f6b`，专属账号和随机Java/Vite端口，未向原演示库上传或训练。复用 `run_logout_upload_regression.py --suite product`、`run_product_acceptance.py`、`s3_database.py` 和既有浏览器流程，没有用Mock成功响应替代核心链路。故障检查仅中断请求，旧响应检查仅延迟真实请求。

1. 当前源码JAR/Vite启动；管理员登录，实际注册自设账号、再登录退出通过。匿名401、只读403及无训练按钮通过。
2. 浏览器下载ALPHA，核对下载文件名 `alpha-synthetic.csv` 和原文件字节；UI上传 `alpha-synthetic (1).csv`，确认字段、CITY、使用权及质量READY，首次实际入库4368条。
3. 中文文件名重复导入：新增0、既有4368，页面明确正常去重。BETA实际入库4368条；最终数据库两城各4368，临时multipart为0，7份合法暂存文件保留。
4. 2026-10-12至2026-10-19（右开）UTC，A/B各28条CITY观测。ALPHA速度46.92285714285715 km/h、拥堵4.519285714285714；BETA速度47.55 km/h、拥堵4.3625。CSV独立计算、API及页面一致。
5. 明确点击生成，本次真实训练任务 **`a3e2ec31-2b2c-414f-a71a-25c5575e4518`**，SUCCEEDED；发布任务 **`bdf6cca0bbb3d14298333bc1371d72da`**，模型random_forest，实际耗时14.297秒。数据截止 `2026-10-19T00:00:00.000Z`，七日覆盖10月19日至25日。测试MAE 0.10751493045839496、RMSE 0.13047303076755112；七点表及8行真实验证/测试评估逐值与API核对，图表序列另有前端精确值测试。
6. BETA切换无ALPHA预测残留，空发布状态明确；城市/数据集/日期跨页、历史前后退、刷新、旧响应不覆盖新城市通过。
7. 问题样例REJECTED且不能入库；网络错误就近可见可重试。大屏真实进入/退出浏览器全屏，以及拒绝Fullscreen API后的正常回退通过。请求失败时旧指标移除，重试恢复。
8. 同一隔离库停止并重新启动Java/Vite，统计及发布data逐字段一致，匿名浏览器仍可查看。之后又通过根目录固定入口完整启动→正常停止→重新启动，原演示库响应一致、启动器PID确实变化，最终只读浏览器无页面异常。MySQL实际停启后补充只读SQL核对，本轮隔离库仍为两城各4368条及同一发布任务。

## 实际测试、尝试与边界

| 本轮执行 | 结果 |
|---|---|
| `npm.cmd --prefix frontend test` | 最终14文件、123测试通过；增加旧成功发布标签/失败重试检查，保留鉴权和旧响应测试。 |
| `npm.cmd --prefix frontend run build` | 类型检查和构建通过。约776kB主chunk警告保留，不影响本机演示。 |
| 当前后端源码 `mvnw -o -DskipTests package` | 成功；后端代码未改，没有重复全量重型后端测试。固定启动入口也实际重新构建源码。 |
| 真实隔离浏览器流程 | final passed=true、pageErrors=[]；1920×1080、1366×768、390宽无整页横向溢出；大屏七点结果在两种桌面尺寸完整可见。 |
| 正式源码只读浏览器 | formal与重启后检查均通过；五入口、已有数据、模型表局部滚动和resize可用；formal记录writes=[]、newErrors=[]。预期匿名auth/me 401与favicon 404单列。 |
| 脚本与差异检查 | 两个浏览器脚本node语法检查、Python准备器py_compile、git diff --check通过。 |

product-01实际训练成功，但1366大屏七点表底部为818.97px，验收失败；修复后product-02完整通过。压缩预测重复说明后product-final完整通过并增加逐数值对账；最后手机表格换行问题只改为局部滚动，并再次构建及正式只读浏览器复核。补充SQL脚本首轮中文JSON默认GBK读取失败，显式UTF-8后通过；没有数据库写入。全部尝试保留，不以历史测试冒充本轮通过。

没有运行真实投影仪/屏幕阅读器专项、安装器、集群、大数据全量或新的安全专项测试。区域/道路/点位在前端既有契约测试中验证，真实A/B样例只有CITY，因此本轮不宣称真实导入空间数据；不制作假地图。

## 文件、证据与最终服务

关键实现：`frontend/src/components/PredictionPanel.vue`、`ForecastTask.vue`、`TrafficDashboard.vue`、`frontend/src/App.vue`、`frontend/src/workbench.css`。验收扩展：`frontend/scripts/verify-product-rollout.mjs`、`verify-demo-restart.mjs`、`scripts/run_product_acceptance.py`；前端测试及两份使用指南同步更新。

持久证据：`D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Competition-Final-20261113/`。包含三页尺寸截图、训练/空态/错误/比较/追溯、CSV/API对账、实际发布响应、隔离库和重启结果、正式只读检查、源码哈希、日志及manifest。完整原输出：`D:/WindXingyu/Code/urban-commute-analysis/outputs/final-demo/`；私有原始样例和训练文件仍在 `data/private/product-acceptance-*`，未纳入Git。未归档密码、Cookie、CSRF、HAR或浏览器trace。

复跑：`ml/.venv/Scripts/python.exe scripts/run_logout_upload_regression.py --output outputs/final-demo-repeat --suite product`（输出目录须不存在）。新随机隔离schema/专属进程，不清空原演示库；环境要求见使用指南。

最终受控Java、Vite、MySQL及所有测试服务均已停止，8080、5173及本轮测试端口无监听，启动器running.json不存在；数据与预测保留。分支仍为 `codex/local-demo-registration`，本轮修改本地提交，提交后工作区干净，无推送/合并/发布。

**阻断项：无。非阻断项：** 主chunk构建警告；真实投影仪与正式无障碍专项尚未做；运行依赖本机现有配置，不保证新机器直接使用。以上留待后续，不再扩展本轮。
