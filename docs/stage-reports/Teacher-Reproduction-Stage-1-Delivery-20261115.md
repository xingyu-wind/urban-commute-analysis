# 老师资料复现第一阶段交付与自验

任务编号：20261115。最终续作与交付日期：2026-11-16，Asia/Shanghai。执行依据为[原实施提示词](../prompts/Teacher-Reproduction-Stage-1-Implementation-20261115.md)。本报告提交集成源码、运行证据和操作入口；是否通过最终验收，由总指挥独立判定。

## 交付结果

已承接此前C版页面、左侧四导航和文案清理，完成参考与公开交通来源的实际清洗入库、专题API/图表、真实HDFS/Hive与DataX、RF/XGBoost训练评估、地图大屏、账户与数据管理闭环。当前服务为 [工作台](http://127.0.0.1:5173)，Java监听127.0.0.1:8080，MySQL由项目受管便携实例提供。现有数据、原模型、旧数据库及旧安装器保留。

| 项目 | 实际结果 | 精选证据（均相对于本报告所在目录） |
| --- | --- | --- |
| 数据 | 53个活跃数据集、81213条有效观测、1592个空间实体；原参考9353条完整保留 | `evidence/Teacher-Reproduction-Stage-1-20261115/mysql-import.json`、`data-warehouse/quality-summary.json` |
| 网页清洗入库 | 原缓存重新适配→质量报告→逐源不可变内容比对→MySQL幂等提交，实际81213条 | 同证据根 `unified-demo.json`、`browser/complete-browser.json` |
| DataX | 官方引擎实际TXT→TXT、MySQL JDBC→TXT各81213行，0失败，逐行一致 | `data-warehouse/datax-*-reconciliation.json`及日志 |
| 本批HDFS/Hive | 参考9353+Chicago6678=16031行；ODS16031、DWD16031、DWS12010、ADS日1053；11547个值独立核对通过 | `data-warehouse/hive-reference-{runtime.log,reconciliation.json,publication.json}` |
| 离线模型 | 15参考城市、29Chicago区域、1UCI流量共45任务；RF/XGB均实际拟合，360组指标、315未来点通过独立重算 | `models/summary.json`、`models/independent-verification.json` |
| 网页训练 | 参考北京、Chicago城市/地区1、UCI实际HTTP发起、持久化、重复点击合并；地区2又由真实网页提交 | `api/integrated-run1/summary.json`、`browser/complete-browser.json` |
| 故障恢复 | 错误模型路径导致真实FAILED→恢复配置与重启→第二次拟合SUCCEEDED→再重启同id/模型版本；撤回/恢复失效检查通过 | `recovery.json` |
| 管理 | 注册登录退出、资料/介绍/受限图片头像、改密踢会话、创建/搜索/角色/停用、五类目录及修订审计 | `api/accounts-run1/summary.json`、`browser/` |
| 构建与回归 | Java149项、前端136项、Python132项全部通过；真实Chrome完整写验及最终只读均通过 | `api/backend-tests-run2/surefire-summary.json`、`browser/frontend-checks.json`、`python-tests.json` |

上表子路径省略的共同根目录为 `docs/stage-reports/evidence/Teacher-Reproduction-Stage-1-20261115/`。完整命令、退出码、输入/代码/工件SHA和截图可由下述清单逐项读取，不以本报告的文字代替运行证据。

## 源码与交付入口

- 完整工作区源码归档：`dist/teacher-reproduction-stage1-source-20261116-final.zip`；包含原有未提交界面成果和本轮增量，不包含私有原始数据、凭据、运行时、虚拟环境、node_modules或编译输出。
- 文件级SHA及Git基线：证据根 `source-manifest.json`；ZIP SHA、字节数和逐文件回读核验见 `source-delivery.json`。本阶段源码未创建正式Release、未合并PR，未覆盖旧安装器。
- [统一演示与核验说明](../guides/teacher-reproduction-stage1.md)。`teacher_stage1.py demo`实际执行清洗入库与三类训练；`sync`只执行清洗入库；`recovery`执行受管服务故障恢复演练。输出均用新目录，旧证据保留。
- [逐项复现矩阵](../design/Teacher-Reference-Reproduction-Matrix-20261115.md)已追加D/A/V/M/U/Q每项的实施文件、实际结果、证据及外部条件；其后实施前基线保留为历史。
- 专项报告：[数据与数仓](Teacher-Reproduction-Data-Warehouse-20261115.md)、[模型](Teacher-Reproduction-Models-20261115.md)、[前端与浏览器](Teacher-Reproduction-Frontend-20261115.md)。

当前分支沿用 `codex/local-demo-registration`，原HEAD为 `9e0fce5a2d97992e1330d5f7e192465901646098`。工作区原有改动没有重置、覆盖或撤销。源码清单定义这次可审查的交付快照；不把该旧HEAD冒充本轮已提交版本。

## 数据身份、清洗与追溯

| 来源 | 活跃观测 | 当前处理与使用 |
| --- | ---: | --- |
| 老师交通白名单 | 9353 | 历史9000、行政区203、道路150；独立按城市/类别登记，历史日聚合用于参考指数任务，快照保持单时点 |
| Chicago | 12406 | 区域日2552、小时2016、区域原观测4176、原路段有效前缀1552、本轮完整指定道路七日2110 |
| NYC V2 | 18879 | 近期2000、单路段历史16879；采用追加的单位纠正版本，原始V1保留但普通目录及分析拒绝其过时契约 |
| UCI I-94 | 40575 | 原48204行去掉7629个同小时相同车数天气重复，零流量2行保留；独立流量任务 |

总计81213是活跃目录观测数。物理库还保留被替代的18879条NYC V1、隐藏的一行百度测试夹具及修订/任务审计，不能把物理总数当有效来源规模重复宣传。

原规范包 `data/private/teacher-stage1/normalized.json` SHA256：`492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832`，未被后续同步覆盖。NYC纠正包 SHA256：`855975ab683098a71cfc32d8da163f60953ae4a579541fb6ca874563edb74bf2`。原文件与凭据持续位于Git忽略目录，老师原件仍在项目外原位置。

源码 `scripts/teacher_data_prepare.py`按来源解释字段，保留raw、sourceRowId、sourceFiles与SHA。未知可选比例、负变化率、NULL等隔离语义而不删除合法速度/指数，也不把负值统一改0；道路指数14.389保留。日级参考历史没有伪造四个采样点。`localDate`绑定Asia/Shanghai等实际业务日，真实输入有时间才填写observedAt。

Chicago mph与miles均乘1.609344转换；-1是无估计而非零速。原5000路段记录只覆盖约40分钟，没有当完整一天；新增指定路段127/129/133的2025-02-01至02-08排它窗口，匿名取3003行、complete=true，剔除893个无估计后有效2110。区域日窗口有88个有效日；1月19、20日缺失，训练选择其后70连续日，不插值测试真值。

NYC官方字段元数据未明确旅行时间物理单位，V2令travelTimeSeconds为空而保留raw.travel_time。速度mph解释采用同源研究作者依据，metadata明确research_source_not_official，报告不称官方单位确认。未知参考坐标系的经纬度/平面坐标不当WGS84；实际地图由Chicago/NYC明确空间记录承担。

UCI保留源当地小时，天气重复不重复相加；缺时不补成真实标签。日流量预测只使用24个唯一小时完整日期的求和，选择2017-04-14至07-01共79连续日。小时分析单位为辆/小时，预测为辆/日。作者John Hogue，DOI `10.24432/C5X60B`，CC BY 4.0；去重、完整日聚合与片段选择作为数据修改记录。

## 分析、数仓与地图实际闭环

新增V8–V10来源/观测/实体、训练队列、清洗队列、修订、账户扩展及Hive发布表；V1–V7没有修改。新来源使用[独立契约](../../contracts/reproduction-v1.md)，不把所有指标塞入旧0–10或UTC每日四时段约束。

`ReproductionAnalysis.java`及`TeacherWorkbench.vue`接通part1–part10等价专题和扩展分析：区域分布、同城与同源全局最慢区域Top20、日趋势、路段压力、当地工作日/周末、24小时双曲线与高峰、观测路段长度比例、区域效率、日/周/月严重实体去重、最近指标与同源城市比较、周/月变化、长度/速度推导的时间和关联。全局排行从369个实际参考历史实体候选中取20，速度升序并以数据集/实体稳定处理并列；点击可进入相应城市。大屏保持当前同城，不混入全局排行。

速度聚合按原始sampleCount加权；不平均已经舍入的均值。参考严重阈值按原量表>1.8；Chicago项目研究定义严重<10mph、缓行<20mph。长度比例逐观测时次有效道路去重，分子是缓行道路长度、分母是同次有效观测总长度。零速不产生有限通行耗时；正速度用length/speed推导。通行耗时比采用固定40km/h基准，未使用测试期自由流估计回填特征。它是观测道路推导指标，不是百度原生指数或个人通勤时长。

Chicago DAILY工作区仅联查同源同城、当前日期窗口内的小时与道路输入，并显示其真实coverage：小时2025-02-01至02-28、道路02-01至02-07。主日趋势覆盖01-01至03-31，不将附属小窗口宣称为整个季度完整路网。缺日仅在绘图层插null断线。参考日历史与单时点快照分属不同任务，小时、高峰、里程/耗时缺输入时保留简洁空态。

本批真实HDFS/Hive采用锁定Apache镜像，显式ci-container模式，隔离NameNode/DataNode与Derby Metastore、Tez local；没有伪造CI环境或清理既有HDFS。实际两次运行：

- Chicago6678行：[CI run 43730773466](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43730773466)，独立核对6567值，发布 `teacher-chicago-hive-20261115`。
- 参考9353+Chicago6678共16031行：[CI run 43731590349](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43731590349)，独立核对11547值，发布 `teacher-reference-chicago-hive-20261115`；48个数据集的ADS已实际进入MySQL和页面，重放reused=true。

仓库为公开仓库。参考白名单规范交通数值通过12片临时加密Actions secret送入隔离runner，逐条TSV没有提交Git或放入artifact。运行后12个secret全部删除并经API确认；artifact只保留聚合结果、日志、HDFS往返SHA/行数。公开Chicago输入可以留在专用CI证据分支。发布前重新校验成功run/commit、输入/工件SHA、HDFS往返、每个ADS值和本机数据库源身份；三类损坏导出实际被拒绝。

页面的Hive面板读取真正PUBLISHED结果；在线分析和发布的Hive数值分别展示。预测当前读取MySQL中经过来源核对的规范日标签，不宣称模型训练直接启动Hive。数据撤回后在线分析重算，相关预测指纹失配即隐藏旧release，Hive相应来源也不展示过期发布；原结果与审计保留。

地图是实际WGS84道路/区域的离线坐标与热力视图，支持图层、拖动/按钮平移、缩放、点选和复位，没有随机点。它不是百度在线底图。老师原大屏固定KPI、工作日比例、曲线和热力点没有作为本项目结果接用。已人工查看精选深色大屏、390px实数据页及Hive数表；没有明显重叠或整页横向溢出，宽表在自己的滚动容器内显示。

## 模型与后台任务

`ml/teacher_forecast.py`新增7日历史复现配置；旧forecast.py与旧已发布模型保留。至少49连续真实日标签，最初至少21日训练、14日验证、14日测试，验证/测试各两个不重叠七日起点。每个起点仅用此前历史重新拟合；窗口内用自身预测递归，下一起点可使用已经发生的前窗口观测。特征仅含过去7日、统计与已知日历，无论文hidden_proxy目标混入，无测试集选模。

候选为RF、XGBoost、naive、seasonal7；按验证MAE/RMSE与固定顺序选择，ML改善不足1%回退最佳基线。统一保留MSE、RMSE、MAE、R²、sampleCount及所有候选；负R²不截断，常数真值R²为null。45项离线任务两次训练的科学数值一致，13项RF、13项XGB、10项naive、9项seasonal7。

网页在线结果与离线研究身份分别保存，不能混用mph与km/h指标分数。四项实际HTTP任务的独立14标签测试结果如下，完整候选和逐起点预测见`api/integrated-run1/summary.json`及私有任务工件：

| 网页任务 | 选中模型 | 单位 | MSE | RMSE | MAE | R² |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 北京参考日指数 | RF | 指数 | 0.0064347881 | 0.08021713 | 0.05389947 | 0.15807575 |
| Chicago城市日速度 | naive | km/h | 0.14418504 | 0.37971705 | 0.28919111 | -0.06157802 |
| Chicago区域1日速度 | XGB | km/h | 0.70425875 | 0.83920126 | 0.58815209 | -0.44798859 |
| UCI完整日流量 | RF | 辆/日 | 25464284.4763 | 5046.2149 | 3699.2093 | 0.75024266 |

这些是所选历史片段的滚动回测，不作为未来城市普遍准确率承诺。部分任务R²为负或基线胜出，保持真实结果。预测连续7天从各自dataAsOf之后开始；历史数据截止与真实训练/发布时间均保存，不把旧历史预测日期改成今天。

`ReproductionTasks.java`的MySQL队列保留WAITING/RUNNING/SUCCEEDED/FAILED、目标targetId、重试次数、科学指纹、输入和结果。目标唯一约束控制重复提交；HTTP不接受任意模型路径或命令。指纹按规范排序JSON计算，跨JVM顺序稳定。失败每次尝试有独立工件，旧成功模型不覆盖。真实恢复演练使用故意不存在的配置路径触发失败，恢复正常配置后第2次真实拟合成功，再重启仍复用同任务id/模型版本；期间原已发布结果保持不变。

## 数据与用户管理

数据目录提供历史、区域、道路、区域排名、每日趋势等五类等价查询，以及全部/日/小时筛选、名称/实体搜索、分页/总数。排名和趋势从原始观测重算，派生行只读。原始观测通过填写原因的撤回/恢复处理，记录操作者和审计，不改写raw或直接替换老师part结果表。同步输入变更必须建立新版本，不能静默覆盖旧源。

账户复用现有认证、CSRF、ADMIN/READER和审计。支持注册登录退出、个人名称/介绍、四种预设或受限PNG/JPEG头像、旧密码校验和修改。图片<=128KB且<=512×512，实际格式检查并重编码PNG。管理员可创建、搜索分页、维护角色、启停；删除语义为软停用，保护最后管理员及自身误操作。每次请求核对当前角色、启用状态和密码戳，旧会话会对改密/降权/停用即时失效。真实验收只创建随机独立账号，完成后精确停用，不修改原管理员密码或批量操作用户。

## 验证与失败现场

| 实际命令或入口 | 结果 |
| --- | --- |
| `backend/mvnw.cmd -f backend/pom.xml -B -ntp -o package -DskipTests` | 编译/打包退出0，`backend-build.log` |
| `teacher_backend_checks.py --output ...` | 全新随机schema和单库账号，149项通过、0失败/错误/跳过；含8项真实上传/退出竞态 |
| `python -m pytest ml/tests scripts/tests -q` | 132 passed，退出0，含旧模型/采集/导入等价边界 |
| `npm.cmd --prefix frontend run build`及前端test | 类型检查/构建退出0，136项全部通过 |
| `teacher_api_verify.py --local-dev --extra-bundle ... --output ...` | 15组独立检查、4实际训练、32组候选评估和28个未来点；MySQL与HTTP结果一致 |
| `teacher_account_verify.py --local-dev --output ...` | 8组账户/权限/头像/改密/审计真实验证通过 |
| `teacher_stage1.py demo --output ...` | 重新清洗/质量/幂等入库与三类训练发布PASS |
| `teacher_stage1.py recovery --output ...` | 5组真实失败、重试、重启、撤回/恢复与幂等PASS |
| `teacher_final_checks.py --output ...` | 6组最终核对PASS：53源/81213、369候选全局20、五类分页、实际名称匹配51行、Hive60日一致、过时源和非法日期拒绝 |
| `teacher_delivery_checks.py --output ...` | 只读核验当前健康/目录/Hive/模型、最终前端源码SHA、各正式证据结论、原输入SHA和12个临时secret清理证明全部通过，`delivery-checks.json` |
| 真实Chrome完整写验及最终只读 | 同步81213、地区2实际训练、账户写流程、Hive发布、地图/大屏、跨城排行、五类分页、刷新/全屏/390px均通过，0页面异常或失败业务HTTP |

完整浏览器与最终只读各自保存捕获时间、源码SHA和请求记录，未Mock成功响应、未导出cookie/密码。此次收口又核对最终只读源码SHA与工作区相符；只读健康/目录/Hive回读与归档完整性检查不替代前述实际写流程。

保留的失败与修正：首次Hive输入CRLF/LF导致SHA不符，固定LF后真实重跑；DataX反斜杠路径解析失败，改正斜杠后通过；启动恢复在数据库断连时原会使上下文失败，延迟恢复后隔离回归通过；MySQL二进制JSON对派生浮点的1ULP规范化使同步等价检查拒绝，修复为最多1ULP表示差异，原始数字文本/NULL/结构仍严格相等，超过该范围拒绝；读取大JSON发布时SQL排序异常改为先排主键再逐个回读；最终名称搜索检查最初误假定每个实体都有60行，按实际实体计数51行修正。旧失败摘要与日志未删除，不能把失败文件名误当最终结论。

## 来源说明、限制及未完成项

1. 真正尚未实调的是百度：没有合法AK及服务权限。本轮采集器已具配置、超时限流重试、原响应归档、质量、定时轮次、离线适配及增量MySQL；5项采集测试和3次同SHA夹具入库不增行通过。夹具为隐藏synthetic_test，不作为真实百度采集证据。
2. 老师数据身份为teacher_reference_unverified，不能凭论文描述称已核验实测；日历史是点位/区域观测的城市算术均值，非车辆加权路网均速。参考日数据60日，不支持全年季节性验证。单时点区县/道路没有复制为训练序列。
3. Chicago是官方历史估计速度代理，日样本权重和实体覆盖均有限；道路只有指定实体窗口，长度比例不是全市里程。小时、日、道路各自窗口准确保留。NYC速度单位使用明确研究依据，原生旅行时间物理单位尚未核实，不显示为秒/分钟。
4. UCI流量是独立站点任务，不是中国城市拥堵或通勤人数。零值保留、缺标签不插值，24小时完整日筛选与当地民用时间口径保留。
5. 地图采用可操作离线空间图层；未知CRS不做无依据转换。未配置/验证百度在线底图。无OD/个人行程，不宣传个人通勤人数、个人耗时或实时全路网覆盖。
6. 本次Hadoop/Hive为真实隔离CI单节点执行，本机没有安装Docker/WSL集群；不是多节点容量或YARN性能验证。DataX真实执行，Spark/DataEase没有部署，其角色由Hive/后端专题及Vue/ECharts承担，未以术语出现就宣称采用。
7. 正常页面保留单位、实际日期、状态、校验和空态；来源身份、源SHA、模型适用性、算法修正、依赖版本及上述限制转入本报告和元数据，没有重新塞入常驻警示或折叠限制区。
8. 当前为源码、实际运行服务和证据交付，不更新旧安装器或正式Release。便携运行时、原始缓存、DPAPI及私有模型工件在原忽略目录内；源码ZIP迁移到新机器后仍需按说明准备合法输入及依赖。部署为单一受管本地后端队列，不宣称生产分布式多写者调度。

公开来源与署名依据详见[数据数仓报告](Teacher-Reproduction-Data-Warehouse-20261115.md)的官方链接。总指挥可从统一入口、源码SHA清单及逐项矩阵开始独立验收；本阶段没有自行标记为其ACCEPTED结论。
