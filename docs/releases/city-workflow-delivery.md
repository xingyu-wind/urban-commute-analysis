# 供规划与验收对话使用的交付报告

> 本地保存补记（2026-11-07）：已将原有启动工作与闭环增量分开保存为本地提交；[提交归属与证据映射](city-workflow-save.md)，[最短手工演示](../guides/city-workflow-demo.md)。下文HEAD和“未提交”描述保留验收当时事实，当前提交以保存说明和Git日志为准，未推送/合并/发布。

首次实施：2026-11-06；续做交付：2026-11-07（Asia/Shanghai）。本轮城市级核心闭环已在本机实际跑通；以下为实施自验，供独立规划验收复核，不自行标记独立 ACCEPTED。交付形态为当前源码开发版 `city-workflow-v1`，没有重新制作安装器、推送、合并、Release 或正式标签。

本次续做重点：阻止显式单位/时区/采样与空间层级被静默覆盖；文件已有采集时间时不得用即时采集绕过原模型门槛；复用原审计表保留预测失败/重试/重启历史；仅后台训练使用30分钟，其余固定动作45秒。原数据、原模型和V1–V6迁移均保留。

## 1. 实施结果

原先上传只生成隔离研究输入，城市/观测未进入正式统计，网页不能发起训练。本轮接通：CSV/平面JSON → 预览/下拉字段与元数据人工确认 → 质量报告 → S5事务入库 → 城市/数据集/实际日期联动 → 网页后台实际S7训练/评估/独立重算发布 → 七点表与图 → 重启查询。两城均真实训练成功，三个展示特色（质量、模型比较与选择理由、上传到模型追溯）有真实数据支撑。

未实现：独立短历史预测任务、真实来源城市表单准入、Excel、真实外部API、公网、多实例调度和新Windows安装器。原高级研究JSON保留；它本身仍不冒充正式城市统计接入。区域/道路和独立数仓模块保留。

与提示词相比的明确取舍：

- 城市普通表单本轮仅接入明确确认的 `synthetic_test`，不把来源/单位尚未核实的参考数据当成实测。其他授权来源的城市表单闭环未交付。
- 通过有界城市适配器补齐S5要求的城市/层级等常量字段，生成私有适配JSON后交给原S5清洗器；原文件SHA和适配文件SHA分别保存并在不可变来源清单关联。没有复制第二套观测/模型数据库。
- 为保留原S5隔离门禁，开发启动器在既有受控MySQL实例中新建专用持久 `s3test_…` 库/单库账号；普通手动DB_URL配置不足以启用城市工作进程。本轮固定可复用入口是便携MySQL＋模型venv路线。
- 入库仍是2MiB/20,000行内的同步操作，训练在后台。未放宽365日、四时段和同日采集门槛；短历史只用于统计并明确拒绝预测。

仅只读查看参考SQL的城市/区域/道路/已存预测表结构，未复用其数据或预测；本轮无需依赖“9000条/15城市”等旧统计结论。未复制参考原始资料、用户或密码到仓库。

## 2. 功能验收表

下列路径相对于项目根 `D:\WindXingyu\Code\urban-commute-analysis`；机器证据根为 `D:\WindXingyu\Code\urban-commute-analysis\docs\stage-reports\evidence\City-Workflow-20261107`。

| 要求 | 实现状态 | 关键文件 | 验证证据 |
|---|---|---|---|
| 显式元数据/采集时间和CITY层级不得被覆盖 | 通过 | city_workflow.py、CityUploadWizard.vue | declarations.json（真实HTTP422及表单禁用）、最终24项边界专项 |
| 失败/恢复记录在重试成功后仍保留 | 通过 | CityForecasts.java、ForecastTask.vue、原security_audit | failures.json、restart.json、reconciliation.json中的forecastEvents |
| CSV/保留JSON，单位/时区/采样/版本明确 | 通过 | scripts/city_workflow.py、s8_adapter_bridge.py | browser.json、134项Python测试；原CSV/JSON研究回归 |
| A/B完整样例、问题样例与下载 | 通过 | scripts/generate_city_demo.py、frontend/public/demo | 每城4368条/1092日；质量13=9+1+3 |
| 预览、字段下拉、人工确认与质量报告 | 通过 | CityUploadWizard.vue、OperationsPanel.vue | browser.json、quality.png、quality-mobile.png |
| 城市登记、S5事务观测/血缘入库 | 通过 | city_workflow.py复用commute_etl.clean/store | reconciliation.json；原始/适配SHA逐批对齐 |
| 导入后分析自动选择实际城市/数据集/日期 | 通过 | App.vue、既有TrafficDashboard.vue | browser.json、alpha-analysis.png；CSV独立核算 |
| 正式模型准入与后台真实训练 | 通过 | CityForecasts.java、city_workflow.py、原ml/forecast.py | 两城真实任务，未删除原门槛；checks.json（整套134 Python＋最终24专项） |
| 等待/运行/成功/失败、重复点击控制 | 通过 | V7迁移、CityForecasts.java、ForecastTask.vue | 同一请求返回同一任务；failures.json |
| 实际模型比较、选择理由、评估 | 通过 | PredictionPanel.vue、原S7训练代码 | 八组评估SQL/API逐项相同；model-comparison-trace.png |
| 历史/七日图、七点表与发布一致 | 通过 | PredictionPanel.vue、原预测查询 | alpha/beta-prediction.json含实际ECharts实例、表格、API；reconciliation.json |
| 原文件→导入→批次→模型/截止追溯 | 通过 | managed_import、S5来源/血缘、V5发布、V7任务 | reconciliation.json、model-comparison-trace.png |
| 重复文件/异值冲突/无模型/短历史 | 通过 | 原S5事务和S7准入、城市边界 | 新增0/既有4368；冲突422回滚；短历史统计4条、预测422 |
| 模型进程异常、失败重试、不破坏指针 | 通过 | AdapterWorker.java、CityForecasts.java | failures.json：实际终止本任务受控进程，失败、指针不变、重试成功 |
| 正常停止、重启持久化与未完成任务恢复 | 通过 | dev-runtime.py、根目录bat、CityForecasts.java | restart.json；中断任务 b5169f48-c945-47fe-8ce5-be8fdae7eb19 标为SERVER_RESTARTED后网页重试 |
| ADMIN允许，未登录/只读禁止写 | 通过 | 原SecurityConfig/CSRF＋新有限路由 | browser.json：401/403；security.json：465个HTTP检查 |
| 原统计、预测、区域道路、数仓查询与研究能力回归 | 通过（本轮执行范围） | 原测试＋仅更新V7迁移预期/高级折叠区定位 | 118后端、134Python、98前端；原管理浏览器CSV/JSON及390px |
| 实际运行Hadoop/Hive集群 | 未执行，也未宣称 | 独立数仓原模块 | 本轮没有触发集群；原数仓查询集成测试通过 |
| 短历史独立预测、真实来源城市表单、Excel、新安装器 | 未实现 | — | 明确范围限制，不填通过 |

## 3. 实际数据路径

1. `POST /api/v1/operations/uploads`：沿用会话/ADMIN/CSRF、文件名/MIME/2MiB检查，固定Python工作进程分析；`managed_import`保存原文件SHA、提议与上传者，私有原文件不公开。
2. `POST /api/v1/operations/imports/{id}/confirm`：保存绑定文件与操作者的配置SHA；城市表单不要求手写JSON。时间和两个指标分别映射；空间层级必须明确CITY。质量报告提供有效/重复/缺失/错误行原因，错误文件整份拒绝写入。
3. `POST .../execute`：固定适配器生成私有 `etl/adapted.json`，复用 `commute_etl.clean.clean()` 和 `store.load()`；写原 `dataset_registry/city/traffic_observation/etl_source/etl_batch/etl_batch_observation`。同值EXISTING，异值冲突整批观测回滚，成功状态与血缘原子提交。`web-<上传UUID>` 稳定关联原文件与批次。原文件SHA在来源清单 `original_sha256`，批次 `file_sha256` 对应适配输入，二者不可混称。
4. 原 `/cities`、`/traffic/availability`、`/traffic/summary`、`/traffic/series` 按城市/数据集/层级过滤；前端“查看分析”刷新目录并选择本次身份和最近有效七日。
5. `GET /api/v1/operations/forecasts/check` 或 `POST /api/v1/operations/forecasts`：固定动作重用S6 snapshot＋S7 admit/daily，核验已成功S5批次及全行血缘，拒绝不满365日/缺日/四时段不足/晚采集。请求不传命令或Python路径。
6. V7 `city_forecast_task` 持久保存WAITING→RUNNING→SUCCEEDED/FAILED；单后台执行线程、最多8个等待；唯一活动scope和请求SHA防止重复并发。重试CAS仅允许FAILED，使用新工件目录。
7. 失败、恢复、重试、成功事件复用原security_audit，状态变更与审计事务提交；`events`返回最近100条，重试不擦除已记录的失败原因。固定 `city_train` 调用原 `forecast.train()`、`publish()`；真实比较naive/seasonal7/随机森林/XGBoost、验证选模、测试评估，发布前按原逻辑重新准入及独立重训逐点校验。原V5 `prediction_model/job/evaluation/result/current` 完成事务发布，未另造结果表，也未运行Hive。
8. 原 `GET /api/v1/predictions?cityId=…&datasetId=…` 读当前PUBLISHED；网页读取相同发布，任务成功后刷新。服务重启将未完成队列任务明确标为SERVER_RESTARTED；已提交预测仍可读，显式重试可恢复。

## 4. 修改清单

- 分支：`codex/windows-v1-desktop`；HEAD：`91ed51bd59bb12dc804b26e52cb449b975e855a5`。本轮及续做的所有修改尚未提交，未推送、未合并、未建Release/标签。
- 新增：CityForecasts/CityForecastController、V7迁移、城市适配器与确定性生成器、CityUploadWizard/ForecastTask/operations客户端、浏览器/故障/重启及独立对账脚本、样例、说明和精选证据。
- 修改：Operations/AdapterWorker/SecurityConfig、App/OperationsPanel/PredictionPanel、固定桥接脚本与OpenAPI/契约校验；后端测试只更新新增V7的两处精确版本预期，原管理浏览器回归适应高级配置折叠区。
- 整个任务仅新增 `database/migrations/V7__city_forecast_tasks.sql`；本次续做复用原V6审计表，没有新增或修改已应用迁移。V1–V6未修改。新演示库 `s3test_d216318aceec4425ba642c0dae4b6e81`；自动化另建随机新测试库，未清空旧库或删除旧包。
- 开始时已存在的README修改及4个未跟踪启动文件均保留。start-dev.ps1/start-dev.bat/stop-dev.bat原文件保留；dev-runtime.py沿用原DPAPI、进程归属、日志与正常停止机制，新增专用库/模型依赖检查及当前源码身份。README保留历史说明并更新当前入口。
- 精确源文件SHA见 `source-sha256.json`；完整变更列表可执行 `git status --short` 复核。

## 5. 验证结果

| 实际命令/入口 | 退出与结果 |
|---|---|
| `backend/mvnw.cmd -f backend/pom.xml -B -ntp -o verify`（S3新隔离库） | 0；118测试，0失败/错误/跳过 |
| `python -m pytest ml/tests data-pipeline/tests scripts/tests/test_city_workflow.py -q`（同新库） | 0；134通过，包含真实MySQL事务/中断测试 |
| `npm.cmd --prefix frontend test -- --reporter=json --outputFile=../outputs/city-20261107-frontend-tests.json` | 0；98/98 |
| `npm.cmd --prefix frontend run build` | 0；含vue-tsc类型检查；仅保留原有体积警告 |
| `contracts/.venv/Scripts/python.exe contracts/validate_contract.py` | 0；24正例、16反例、63响应示例 |
| `python scripts/run_city_regression.py --output outputs/city-20261107-regression` | 0；独立库core/security两阶段均0，465 HTTP检查和原真实浏览器均通过 |
| `python scripts/run_city_browser.py outputs/city-20261107-browser` | 0；两城完整真实浏览器闭环、CSV/API/实际ECharts/表格、权限、重复与质量 |
| `python scripts/run_city_browser.py outputs/city-20261107-failures failures` | 0；短历史、真实冲突、受控进程终止、重试及训练中正常停止 |
| `python scripts/run_city_browser.py outputs/city-20261107-restart restart` | 0；持久查询、中断分类、网页重试、真实比较/追溯、390px表单 |
| `python scripts/collect_city_evidence.py --output outputs/city-20261107-reconciliation-final` | 0；全CSV/已提交观测/血缘/发布/八组误差/七点逐一核对 |
| 根 `start-dev.bat` / `stop-dev.bat` / 再启动 | 多次实际执行；停止0，重启READY，源码路径与后端SHA见running.json |
| `ml/.venv/Scripts/python.exe -m pytest scripts/tests/test_city_workflow.py -q` | 0；最终24项专项（其中3项采集时间保护是在134项整套后补充并通过） |
| `python scripts/run_city_browser.py outputs/city-20261107-declarations-02 boundaries` | 0；单位、区域、采集时间覆盖均422，正常表单READY、即时采集选项禁用 |
| 真实响应OpenAPI校验 | 0；实际捕获的预测与任务events响应匹配规范，见live-contract.json |
| `git diff --check` | 0 |

A=`alpha-synthetic.csv`（655,374字节）、B=`beta-synthetic.csv`（642,270字节），均4,368条/1,092日，UTC观测范围2023-10-23至2026-10-18，预测截止为2026-10-19T00:00:00.000Z。问题样例13条=9有效+1重复+3错误，其中1缺失；不登记成功观测。测试短城市4条仅用于负例统计。

全文件独立均值：A速度46.1172710623 km/h、拥堵4.7206822344；B速度51.5828663004、拥堵3.3542834249。最近七日窗口 `[2026-10-12,2026-10-19)` 各28条：A速度46.9228571429、拥堵4.5192857143；B速度47.55、拥堵4.3625；与API及页面四舍五入值一致。

完整浏览器那轮服务器实测：A训练/准入/独立重算发布 **28.563秒**，B **18.328秒**（不含请求前检查与排队；非性能保证）。均选择random_forest。A测试MAE=0.107514930、RMSE=0.130473031；B测试MAE=0.127090755、RMSE=0.161408318。仅是合成回测误差，不能称真实交通准确率。

实际候选验证集误差：

| 城市 | 模型 | 验证MAE | 验证RMSE |
|---|---|---|---|
| A | naive | 1.438482 | 1.656553 |
| A | random_forest | 0.113928 | 0.138886 |
| A | seasonal7 | 0.220536 | 0.258027 |
| A | xgboost | 0.120255 | 0.143864 |
| B | naive | 1.287054 | 1.485649 |
| B | random_forest | 0.091592 | 0.120468 |
| B | seasonal7 | 0.105714 | 0.132375 |
| B | xgboost | 0.124657 | 0.157544 |

按验证MAE/RMSE及固定顺序选择；随机森林均比最佳seasonal7基线改善超过1%，测试集不参与选择。实际七日预测（相对文件截止，非当前实时日历）：

| 日期 UTC | A 城 / 10 | B 城 / 10 |
|---|---|---|
| 2026-10-19 | 5.054962 | 3.808898 |
| 2026-10-20 | 5.126502 | 3.835985 |
| 2026-10-21 | 5.143543 | 3.982738 |
| 2026-10-22 | 5.166635 | 3.780335 |
| 2026-10-23 | 5.258167 | 3.829238 |
| 2026-10-24 | 3.355459 | 5.637311 |
| 2026-10-25 | 3.313862 | 5.661761 |

故障核验：重复上传新增0/既有4368；冲突返回DATA_CONFLICT且原4368条未变；短历史返回INSUFFICIENT_HISTORY_OR_COVERAGE且无假预测；实际终止本任务固定桥接进程得到WORKER_UNAVAILABLE、原成功发布指针不变，重试成功；此前失败原因仍在数据库及任务events中可查。训练中正常停止后重启，任务SERVER_RESTARTED，统计和预测仍可读，网页重试实际再训练成功。只读与未登录写入分别403/401，管理员正常授权操作成功。

完整本机证据绝对路径：

- 精选机器证据/截图：`D:\WindXingyu\Code\urban-commute-analysis\docs\stage-reports\evidence\City-Workflow-20261107`（含SHA清单、checks.json、browser/failures/restart/reconciliation.json）。
- 浏览器完整证据：`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-browser`。
- 故障与重启：`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-failures`、`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-restart`。
- 回归日志：`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-regression\core\backend-verify.log`、`python.log`、`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-regression\security\java.log`、`browser.log`。
- 最终前端/契约：`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-frontend-tests.json`、`city-20261107-build.log`、`city-20261107-contract.log`。
- 本次声明边界与审计契约证据：`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-declarations-02`、`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-live-contract.json`、`D:\WindXingyu\Code\urban-commute-analysis\outputs\city-20261107-boundaries.log`。
- 运行日志：`D:\WindXingyu\Code\urban-commute-analysis\dist\ui-workbench-install-03\state\dev-backend.log`、`dev-frontend.log`；工件位于私有 `data/private/dev-launcher/uploads/forecast-<任务ID>/run-<尝试UUID>`，未提交模型权重/凭据。

2026-11-06的原精选证据目录保留，未覆盖。早期失败均保留；原因与修复见 `resolved-failures.json`。没有把旧T2构建或截图当作当前源码计算证明。

## 6. 启动与操作

固定入口：`D:\WindXingyu\Code\urban-commute-analysis\start-dev.bat`；打开 `http://127.0.0.1:5173`。停止：`D:\WindXingyu\Code\urban-commute-analysis\stop-dev.bat`。验收完成后正常停止本次前端、后端和MySQL，数据与结果保留。running.json是验收时运行快照。开发启动器会构建当前Java、使用Vite源码，并显示当前源码/专用库/正确网址；运行身份及SHA见running.json。

依赖：Java21 JDK、Node24、Python3.11模型venv及正式锁定依赖、既有受控便携MySQL。本轮不是跨机安装版。登录沿用本机包的DPAPI保护随机ADMIN/READER身份，查看方法见 `docs/guides/city-workflow.md`；报告不保存密码。

样例目录：`D:\WindXingyu\Code\urban-commute-analysis\frontend\public\demo`；生成命令 `ml/.venv/Scripts/python.exe scripts/generate_city_demo.py`。网页也可直接下载。

操作：启动 → 数据管理下载A并登录 → 上传/核对字段、单位、UTC、来源与CITY → 确认检查 → 确认入库 → 查看分析 → 智能预测“生成七日预测” → 等待约本机实测十几至二十余秒（期间可讲质量报告） → 展开比较/追溯 → B城重复并切换 → 停止。运行期间若有旧成功结果，页面明确标明它保留到本次成功后刷新。

本次续做另有24项最终边界专项通过（与整套134项中的既有用例有重叠，不相加冒充独立测试总数）。显式采集时间覆盖被真实HTTP拒绝为CONFIRM_COLLECTION_TIME。直接捕获的任务events和两城预测也通过OpenAPI实体验证。

## 7. 问题与限制

已解决：Windows隔离Python中文输入编码；旧便携Python缺完整模型锁元数据；V7迁移预期；数据库故障时延迟任务恢复；高级配置折叠区和浏览器导航时序；390px预览撑宽。修复后的独立证据均保留。

限制：仅本地单个受控后端，启动恢复不是多实例心跳/调度；任务当前状态与最近100条持久执行记录分别展示；复用security_audit保留本版本失败、恢复、重试和成功，旧版本历史不补造审计。没有完整阶段进度百分比，私有尝试目录分离。普通`.env`模式不自动获得S5专用身份；真实城市来源准入、短历史模型、Excel等未实现。现场需要保留本机运行包与venv。数仓本轮不跑集群。构建仍有约726kB前端块警告，不影响本轮功能。

无需用户补充信息即可复现本机合成演示。后续若需要真实来源导入或跨机部署，需要另外确定来源授权、单位/时区及目标运行环境；本轮不替其作真实性保证。

## 8. 验收复现

1. 双击固定启动入口，确认READY网址与源码路径。进入数据管理下载A/B/问题文件，按第6节完成两城演示。
2. 在项目根运行 `dist/ui-workbench-install-03/runtime/python/python.exe scripts/run_city_browser.py outputs/city-browser-new`；新目录不能已存在。它真实操作浏览器，训练并核对CSV/API/实际ECharts/七点表。
3. 独立数据库回归：`ml/.venv/Scripts/python.exe scripts/run_city_regression.py --output outputs/city-regression-new`。该准备器再建新隔离库，绝不在演示库运行数据库测试。
4. 普通重启后运行浏览器脚本的新目录并加 `restart`，验证持久数据、比较和移动表单。要复现进程故障/中断：先以新目录加 `failures`；该模式会明确停止当前受控开发实例；重新双击start-dev，再以另一新目录加 `restart`，检查SERVER_RESTARTED和网页重试。
5. 独立SQL/API对账：`dist/ui-workbench-install-03/runtime/python/python.exe scripts/collect_city_evidence.py --output outputs/city-reconciliation-new`。最后双击stop-dev停止。

只有输入CSV/JSON是原创确定性合成数据。质量计数、SQL统计、模型拟合/回测/比较、七日推理、独立重算发布及网页展示全部由程序针对本次导入实际计算；未使用预置预测、随机曲线、Mock响应或参考项目结果。
