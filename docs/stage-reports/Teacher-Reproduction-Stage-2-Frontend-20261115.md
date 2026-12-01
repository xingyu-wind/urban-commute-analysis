# 第二阶段前端修复与实页复验

任务编号20261115，实际续作日期2026-11-16至2026-11-17（Asia/Shanghai）。承接第一阶段工作台、管理、预测和大屏，不重建架构；执行复验不代替总指挥最终验收。

## 针对独立复核的修复

`TeacherWorkbench.vue`原来只存字符串selected，区域和道路id没有命名空间；道路筛选又仅认regionId，实际输入没有相应字段。现在保留REGION/ROAD选择类型，使用`regionIds`、`regionId`及已有明确parentId匹配，缺关系时不会按相同数字或名称猜道路归属。最慢区域、效率列表、区域图层和区域柱图使用同一选择函数；地图道路自身点选只匹配道路id。重置/变更日期会清理旧选择。

关联由服务端基于官方区域边界提供，前端不制造地理关系。回归用例还覆盖道路id恰等于其他区域id、多区域显式关系、完全缺失关系及错误类型的regionIds，防止字符串包含被误当关系。

参考长度及通行分钟使用API实际值，未知物理量显示“—”，Chicago确认的km/min保持可读。没有在前端猜测米/千米或从原始字符串补回长度。

`App.vue`按logicalDatasetId兼容旧来源URL，默认北京优先选当前活跃版本；`#overview`仍规范为交通分析，其他URL条件保留。来源同步成功后刷新目录，使当前逻辑来源跟随新版本，日期窗口可读取逻辑来源的旧会话保存值。没有重新引入常驻来源警示。

另修复了实际上传路径的上下文问题：先选来源任务，再从原CSV导入结果点击“查看分析”，应进入刚上传的城市；现在清除旧reproduction选择，避免仍展示之前参考任务。原导入架构、原始身份和权限不变。

## 构建与组件回归

实际执行`npm.cmd --prefix frontend test -- --reporter=json --outputFile=outputs/teacher-stage2-tests.json`，142项全部通过、0失败；`npm.cmd --prefix frontend run build`包含vue-tsc与Vite，退出0。比原136项新增6项有业务含义的回归：三项区域道路匹配、旧逻辑来源规范化、来源同步版本更新、上传结果切回城市上下文。图表依赖原有chunk体积提示保留。

证据为`evidence/Teacher-Reproduction-Stage-2-20261115/browser/frontend-checks.json`。其中源码SHA绑定实际通过的前端文件。

## 实际浏览器状态

已准备`frontend/scripts/verify-stage2-reproduction.mjs`和`verify-stage2-local.py`，使用SERVICE_BASE/本机DPAPI内存账号，禁止成功响应Mock或凭据落盘。验收包括官方区域8矩形包含独立核对、真实127路段、各选择入口、无道路区域、未知参考单位、Chicago确认单位、Hive结果、七日和全部候选指标、来源URL/前进后退/刷新、全屏、1920/1366/390布局；凭据模式另执行上传质量入库、来源同步、修订恢复、地区2实际训练和账户头像改密。

实际在第二阶段隔离teacher-stage2环境运行：

| 命令 | 实际结果 |
| --- | --- |
| `ml/.venv/Scripts/python.exe frontend/scripts/verify-stage2-local.py --read-only --output frontend/outputs/teacher-stage2-readonly-run1` | 退出0、passed=true；12组检查，0页面异常及失败业务HTTP |
| `ml/.venv/Scripts/python.exe frontend/scripts/verify-stage2-local.py --output frontend/outputs/teacher-stage2-complete-run1` | 退出0、passed=true；17组检查，包含实际写入、训练和账户修改 |
| `ml/.venv/Scripts/python.exe frontend/scripts/verify-stage2-local.py --read-only --output frontend/outputs/teacher-stage2-candidate-readonly-run1` | 候选START.cmd启动的静态前端/打包Java环境，退出0、passed=true；同12组只读检查通过 |
| `node frontend/scripts/verify-stage2-retry.mjs frontend/outputs/teacher-stage2-retry-run1` | 候选静态环境实际网页点击重试，退出0、passed=true；FAILED→RUNNING→SUCCEEDED，attempt1→2 |

只读运行实际以2025-02-01至02-07查询`CHICAGO_DAILY_V2`。依据官方region8边界west=-87.67459、east=-87.619112、south=41.910561、north=41.960669，独立检查API道路几何的每个点，得到应包含道路集合为`['127']`；区域效率点击与地图区域8点选均精确显示127。选择没有道路的区域1显示真实空态，切到道路图层点选127只显示该道路。不是只验证按钮存在，也没有把129或133硬塞到区域8。

参考北京道路任务的每行lengthKm/travelMinutes均为空，页面两列均显示“—”；Chicago的确认长度和推导分钟仍非空。实际读取新Hive发布`teacher-stage2-reference-chicago-20261116`的参考日结果60行。参考与Chicago地区1的预测显示连续7点和四候选在验证/测试上的8组四指标。

完整写验还从浏览器上传原有明确synthetic_test的CSV模板，实际字段确认、质量检查及4行MySQL入库后进入对应CITY分析；给参考原始观测填写原因后撤回，旧模型隐藏，恢复后原模型版本再次可见；重新触发固定来源清洗同步81213条；提交Chicago地区2任务并等待真正训练发布。新建独立reader后实际核查其没有上传、来源同步、原始修订和用户管理入口，随后保存名称/介绍、上传PNG头像、改密导致会话失效、用新密码登录，管理员精确搜索并软停用该账号。没有修改既有管理员密码。报告记录临时账号标识及已停用结论，不记录密码、cookie或浏览器存储。

真实浏览器还验证旧逻辑来源URL与`#overview`规范化、前进后退恢复来源和当地窗口、刷新、全屏进入/退出、管理进入分析、1920/1366/390宽度无整页横溢，页面未出现所检查的常驻否定说明。已人工查看`region8-road-linkage.png`、`reference-unknown-length.png`、`screen.png`、`upload-quality-import.png`和`account-profile.png`，未发现明显遮挡或错误的物理量回填。

精选证据位于本阶段`browser/`：`readonly-browser.json`、`complete-browser.json`、`candidate-readonly-browser.json`、`frontend-checks.json`及实际截图；完整本地输出仍在ignored的`frontend/outputs/`。候选模式另保存区域8联动与大屏截图。本次没有以旧Vite浏览器日志代替候选运行页面；候选进程/包身份由根执行对话的启动证据另行绑定。第一阶段历史证据没有覆盖。

失败/重试专用脚本为`frontend/scripts/verify-stage2-retry.mjs`。根执行对话实际用错误模型路径制造失败并恢复正确候选配置后，本域在真实Chrome中登录并定位任务`00d51c59-a87d-4d3f-ba2e-a0012abf8cda`，先截图其“训练失败/TRAINING_FAILED”状态，再点击该任务的“重试训练”按钮。浏览器响应记录捕获FAILED→RUNNING→SUCCEEDED，attempt从1增为2，显示7个未来点与8组候选四指标；不是通过测试夹具伪造状态，也没有用CLI成功代替网页重试。

本次重试数据任务为`REF_0b08dc37d649cf_HISTORY_V2`，实际modelVersion为`c5740fd9b83ee125f4cdaa8e167218fbc79db650d8ad269ab1020a0402210f3e`。测试集14标签，MSE0.0013124073、RMSE0.03622716、MAE0.03044845、R²=-2.17647032，负R²如实保留。前端没有将其改写为0或宣传固定准确率。

新增精选`browser-retry.json`、`failed-before-retry.png`、`retry-success.png`，与`frontend-checks.json`及`manifest.json`绑定。所有运行只通过内存环境向Node提供管理员凭据，不导出cookie、密码或浏览器存储；脚本密码填充与错误记录作脱敏处理。完整写验新建的reader已由该运行精确软停用，没有留下待清理失败账号。

当前前端阶段范围没有待执行浏览器项；跨进程再重启的数据库/模型/任务持久化由根执行对话的生命周期证据另行核验，本报告不以静态页面可读替代该结论。业务源码在142项测试和上述真实浏览器验证后已冻结。根对话可据本报告、源码SHA与本阶段精选证据完成总交付；最终是否验收通过仍由总指挥独立决定。
