# 城市交通分析与智能预测：最终交付报告

任务编号20261115，最终续作日期2026-11-17，Asia/Shanghai。执行依据为[第二阶段提示词](../prompts/Teacher-Reproduction-Stage-2-Acceptance-20261115.md)及[总指挥独立初审](../stage-reports/Teacher-Reproduction-Commander-Review-20261116.md)。本报告区分已实现、实际运行复验和仍需外部条件的部分；最终是否接受由总指挥裁定。

## 当前结论与交付物

已修复两项P2，并在新的隔离数据库profile中重新执行清洗入库、真实HDFS/Hive、DataX、模型训练、API和浏览器关键闭环。现有主架构、C版界面、左侧四导航和第一阶段成果保留。没有覆盖第一阶段原输入、旧数据库、旧模型、源码ZIP或安装器。

| 交付物 | 位置及性质 |
| --- | --- |
| 本机候选目录 | `dist/teacher-reproduction-stage2-demo-20261116/`；包含本次后端JAR、前端静态构建、源码入口留样、SHA清单、START/STOP/CHECK。目录名保留初审任务日期，真实构建及测试时间见candidate.json和证据 |
| 候选目录ZIP | `dist/teacher-reproduction-stage2-demo-20261116.zip`；与上述已实测目录对应，摘要见第二阶段证据delivery-checks.json |
| 完整源码ZIP | `dist/teacher-reproduction-stage2-source-20261117.zip`；源码清单与ZIP摘要见第二阶段证据source-manifest.json/source-delivery.json，原有未提交改动一并保留 |
| 验收记录 | [第二阶段复验报告](../stage-reports/Teacher-Reproduction-Stage-2-Acceptance-20261115.md)和`docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115/` |
| 现场演示 | [5分钟与10分钟演示指南](../guides/Teacher-Reproduction-Competition-Demo-20261115.md) |
| 竞赛材料 | [项目介绍](../competition/Project-Introduction-20261115.md)、[中文讲解稿](../competition/Presentation-Script-20261115.md) |

运行地址为 [本机工作台](http://127.0.0.1:5173)。候选实际使用其自己的backend/backend.jar及frontend静态资产，已由running.json的进程路径、JAR SHA与浏览器结果共同核对，运行时不使用Vite。Java后端仍通过同源代理提供API。

这是已验证的Windows本机候选，依赖当前项目源码路径、Java21、`dist/ui-workbench-install-03`便携MySQL/Python、锁定的ml/.venv、合法输入缓存及当前用户DPAPI。它没有携带原始数据或凭据，也没有验证在任意干净机器直接开箱运行。源码ZIP同样不等于便携运行时；移机准备和首次导入见演示指南。没有发布正式Release或合并PR。

## 两项P2的修复与实际结果

### 区域道路联动

原问题包含两层：来源缺道路归属，前端又将道路与区域共用字符串selected。现按Chicago官方Traffic Tracker区域矩形west/east/south/north，在WGS84下检查整段提供的端点均被边界包含。保留所有匹配regionIds，唯一时同时给regionId/parentId，附方法、来源URL和边界SHA；跨界不按中点、最近点或名称猜归属。

完整七日道路实际关系为127→区域8、129→区域4、133跨界→未归属。前端使用REGION/ROAD命名空间，效率、排行、柱图、区域图层使用同一选择语义。独立API从原始坐标以Decimal重算全部关系；真实Chrome在2025-02-01至02-07点击区域8 Lincoln Park-Lake View后精确显示道路127，区域1无对应道路时正确空态，道路自身点选也正确。没有将129/133硬塞到区域8。

### 未确认参考长度单位

核对参考SQL字段注释、Java实体和论文相关内容后，没有足够依据将具体length/congest_length存储值定为米或千米。因此全部9353条参考规范观测的lengthKm、congestedLengthKm、travelTimeSeconds置为null，原始值留raw；API和界面不再给出这些参考道路的km/min、长度比例或参考耗时比。Chicago有明确miles/mph换算，原有物理专题继续实际可用。

不是只改说明：已另建48个语义修正来源版本（45参考+Chicago日/两道路），旧id加_V2并保留logicalDatasetId/taskFamily/supersedes；旧观测和旧成功模型仍在，普通旧来源拒绝继续展示过时契约。独立API逐条验证15城150条参考道路的物理量及派生值为空、raw原样；前端截图显示“—”。作为纵深保护，API也不将未核实参考原版本的物理字段重新推导出来。

## 输入、来源、许可与覆盖

| 来源 | 活跃观测及覆盖 | 来源身份与用途 |
| --- | --- | --- |
| 老师三表 | 9000历史、203区县、150道路，共9353；15城各60日日历，历史2026-01-31至03-31，快照为04-01单时点 | teacher_reference_unverified；用户提供材料的交通白名单，不导入账户/密码，不把论文描述视作已核验实测 |
| Chicago | 日2552（29区/88有效日）、小时2016（3区28天）、原区域4176、道路前缀有效1552、指定3道路完整七日有效2110，共12406 | 官方历史估计速度；不是全体车辆实测均速。5000行旧路段原始样本只覆盖约40分钟，未当完整一天 |
| NYC V2 | 近期2000和单路段历史16879，共18879 | 官方公开历史；速度单位保留同源研究依据及非官方确认标识，原生旅行时间单位未核实，不转秒/分钟 |
| UCI I-94 | 原48204天气展开行→40575唯一当地小时 | 独立站点流量任务；John Hogue，2019，DOI 10.24432/C5X60B，CC BY 4.0；修改为去重、完整日聚合及片段筛选 |

活跃目录总计53数据集、81213观测、1592实体。当前隔离库另保留前版本，物理总数不能重复计入活跃规模。原第一阶段文件SHA仍为`492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832`；第二阶段纠正完整包SHA为`ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303`。两个新输出目录重建字节一致，旧文件没有覆盖。

官方来源/定义：[Chicago路段字典](https://data.cityofchicago.org/api/views/4g9f-3jbs.json)、[Chicago区域字典](https://data.cityofchicago.org/api/views/kf7e-cur8.json)、[NYC DOT字段元数据](https://www.nyc.gov/html/dot/downloads/pdf/metadata-trafficspeeds.pdf)、[NYC同源研究作者单位说明](https://medium.com/stanford-cs224w/using-a-spatial-temporal-graph-attention-network-and-dot-traffic-sensor-data-to-predict-nyc-traffic-d4301693a953)、[UCI数据与许可](https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume)。开放门户数据保留提供方和使用条款依据，未主张无条件商用许可。老师原件、逐条规范交通、完整模型和凭据留在忽略目录，不随公开Git或源码ZIP发布。

## 清洗、统计与空间口径

日级历史不伪造四次采样；业务日保留Asia/Shanghai等来源日历，实际有时间才存observedAt。合法核心速度/指数不因可选比例脏值被删除，负变化率/未知字段留raw，不统一改0。道路参考指数最大14.389保留，不裁为10。

Chicago速度mph和长度miles乘1.609344；-1无估计剔除，零速保留。区域聚合按sampleCount加权，不平均已舍入均值。日窗口缺1月19、20日，模型选其后70连续日，不补测试真值。UCI同小时相同车数不重复相加，7629行重复去掉、2个零值保留、11976缺小时不插值；1214个完整24小时日中选2017-04-14至07-01的79连续日，日标签为24独立小时求和。小时分析为辆/小时，日预测为辆/日。

专题覆盖part1–part10及扩展：区域分布、同源全局/同城速度排行、日趋势、道路压力、工作日周末、当地24小时双曲线和高峰、有效观测道路的长度比例、区域效率、严重实体去重、最近同源城市比较、周/月变化及长度速度推导时间关联。全局Top20按HISTORY任务族从369个实际候选实体取20；新增版本不会将快照混入历史排行。

参考严重阈值按原量表>1.8；Chicago项目研究定义缓行<20mph、严重<10mph。里程分子/分母按同一时次有效观测道路去重，不称全市路网覆盖。正速度用length/speed推导时间，零速不生成有限耗时。固定40km/h基准耗时比不使用测试期自由流参数，不称百度原生指数或个人通勤耗时。周末仅指当地周六日，未等同法定节假日。

Chicago日工作区联查同城同源且落在选择窗口内的小时与道路数据，页面保留小时02-01至02-28、道路02-01至02-07各自coverage。地图是可操作的WGS84离线坐标/道路与热力图层；参考未知CRS不乱转换，不用随机点，不冒称百度在线底图。没有OD或真实个人行程，不推断通勤人数。

## 本轮真实大数据链路

本轮使用纠正参考9353+Chicago6678共16031条输入，冻结TSV SHA为`1bdda93d38efae0617ea46d207ae8cc35440d833d86f720e79113fd500450c96`。新的[CI run43892430829](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43892430829)，commit `1a884d91e3ff5d12e2a8a3723f03e6e9f0a77625`，实际成功执行Hadoop3.4.1/Hive4.1.0，非旧日志改名。

ODS16031、DWD16031、DWS12010、ADS日1053；日/日期类型/小时/路段四类导出共11547值独立重算，0差异，HDFS往返SHA一致、fsck HEALTHY。删行、改样本数、重复聚合键三类损坏均被拒绝。核对成功CI、commit、artifact SHA、输入和本机源观测后，真实发布`teacher-stage2-reference-chicago-20261116`，重放reused=true，页面读到新版本参考60日。

本轮官方DataX TXT归档和MySQL JDBC归档各81213读/写、0失败，全行排序内容相同；拒绝0行空跑。DataX承担同步/归档，Hive ADS写MySQL由独立对账后的事务发布器承担。Hive覆盖16031，不能宣传全81213均经Hive；网页同步/训练不在每次请求启动Hadoop，这是独立离线批处理架构。

本机没有Docker/WSL集群；真实作业在受授权隔离CI运行，显式ci-container模式，单NameNode/DataNode、Derby及Tez local，未宣称多节点/YARN性能。公开仓库中的参考逐条数值只经12片临时加密secret送入runner，未进Git或artifact；本轮12个secret已全部删除并API确认。Spark/DataEase未部署，其相应分析/可视化角色由Hive/后端与Vue/ECharts承担。

## 算法、四指标与实际效果

保留原模型，新增来源版本重新拟合，不复制老师预存预测或论文分数。7日窗口及过去统计/已知日历特征，无hidden_proxy目标混入；最少49连续真实日，训练至少21日、验证14日、测试14日。各验证/测试起点只用过去拟合，窗口内递归追加自身预测；验证选模，测试独立报告，基线参与且改善不足1%回退。R²为负保留，常数真值R²为null。

第二阶段45个离线任务实际重训（15参考城、29Chicago区、UCI），RF/XGB各193次拟合共386次。独立验证360组指标、5040次窗口标签、315未来点，并检查递归输入；选中13RF/13XGB/10naive/9seasonal7。315未来点验证的是生成、身份和日期一致性，不是有真实未来标签的准确率。

另外4项网页任务由新隔离环境实际发起，不把45离线任务混称45网页任务。每项14测试标签，网页8行完整候选评估与7未来点，独立核对32组指标和28点：

| 网页任务 | 模型 | 单位 | MSE | RMSE | MAE | R² |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 北京日参考指数V2 | RF | 指数 | 0.00650436015 | 0.0806496134 | 0.0543265201 | 0.148972978 |
| Chicago城市日速度V2 | naive | km/h | 0.144185041 | 0.379717054 | 0.289191114 | -0.061578018 |
| Chicago区域1日速度V2 | XGB | km/h | 0.704258754 | 0.839201259 | 0.588152088 | -0.447988587 |
| UCI完整日流量 | RF | 辆/日 | 25464284.4763 | 5046.214866 | 3699.209262 | 0.750242658 |

这些是所选历史片段的滚动回测，不是全国泛化准确率。数据截止与真实发布时间均显示，预测从各自历史截止后连续7天开始，不把2025/2017历史任务日期改成今天。网页另实际训练Chicago地区2；故障重试任务R²为-2.17647亦原样保留。

## 用户管理、持久化与候选运行复验

原始/快照历史、区域、道路及重算排名/趋势有分页、检索和总数；派生行只读，原记录按原因撤回/恢复并追加审计，模型随输入指纹失效/恢复，Hive不展示撤回后的旧结果。注册登录退出、ADMIN/READER、资料/介绍、头像、改密、用户创建/角色/软停用均保留权限与审计，不导入老师账户。图片限PNG/JPEG、128KB、512像素，并重编码。

真实Chrome重新完成CSV模板4行上传/质量/入库/进入CITY分析、来源重清洗同步81213、参考记录撤回恢复、地区2训练及临时reader资料头像改密/权限/精确停用；没有成功响应Mock、凭据导出或修改既有管理员密码。还修复上传结果查看分析时残留reproduction上下文，以及新来源同步后的目录版本更新。旧#overview、逻辑来源URL、日期/前进后退/刷新、全屏、1920/1366/390有数据页均通过。

候选实际START/STOP/CHECK入口已执行，静态前端全套只读浏览器通过；所有外部网络请求被拦截时，本机分析、地图/小时、Hive和七日/8组指标仍可用。经候选代理还实际验证账户API的CSRF、PUT/PATCH/DELETE、头像multipart、角色/改密/注销及审计。候选初次启动曾因嵌入式Python不加入脚本目录而导入失败，修正为由明确依赖的ml/.venv执行来源CLI，包装器保留Python退出码；失败目录/现场保留，最终候选重新校验后实际启动。

故意缺失模型配置触发真实FAILED，恢复正常配置并重启后，浏览器点击该任务重试，FAILED→RUNNING→SUCCEEDED，attempt1→2，7点及8组指标可见。另在新实际任务RUNNING时正常停止服务，重启后标FAILED/SERVER_RESTARTED，再真实重试成功；没有用SQL伪造任务。正常重启后主模型版本、Hive发布和任务指纹不变，重复提交复用同任务，旧数据与旧模型保留。

## 需求追溯与命令

完整逐项状态见[复现矩阵](../design/Teacher-Reference-Reproduction-Matrix-20261115.md)的第二阶段更新：D01–D07来源/清洗/数仓同步；A01–A12专题；V01–V04地图大屏；M01–M05模型；U01–U05用户/数据管理；Q01–Q02真实验证与闭环。各项实现文件及历史基线继续保留，不以界面存在代替实际计算。

关键命令（每次输出使用新目录）：

```powershell
ml/.venv/Scripts/python.exe scripts/teacher_stage2.py init --output data/private/teacher-stage2/new-init
ml/.venv/Scripts/python.exe scripts/teacher_stage2.py start --candidate dist/teacher-reproduction-stage2-demo-20261116 --output data/private/teacher-stage2/new-start
ml/.venv/Scripts/python.exe scripts/teacher_stage2.py demo --candidate dist/teacher-reproduction-stage2-demo-20261116 --output data/private/teacher-stage2/new-demo
ml/.venv/Scripts/python.exe scripts/teacher_stage2_api_verify.py --local-dev --output data/private/teacher-stage2/new-api
ml/.venv/Scripts/python.exe frontend/scripts/verify-stage2-local.py --output frontend/outputs/new-stage2-browser
ml/.venv/Scripts/python.exe scripts/teacher_stage2.py recovery --candidate dist/teacher-reproduction-stage2-demo-20261116 --output data/private/teacher-stage2/new-recovery
ml/.venv/Scripts/python.exe scripts/teacher_stage2.py stop --output data/private/teacher-stage2/new-stop
```

独立HDFS/Hive/DataX的完整命令、CI身份和清理步骤见[本轮数据数仓报告](../stage-reports/Teacher-Reproduction-Stage-2-Data-Warehouse-20261115.md)；`init/demo`不代替这些批作业。模型复验见[模型报告](../stage-reports/Teacher-Reproduction-Stage-2-Models-20261115.md)、API独立复算见[API报告](../stage-reports/Teacher-Reproduction-Stage-2-Independent-API-20261115.md)，实际页面见[前端报告](../stage-reports/Teacher-Reproduction-Stage-2-Frontend-20261115.md)。

## 剩余条件与明确边界

- 百度真实请求和在线底图尚需合法AK/相应服务权限。采集器、离线响应、限流重试、归档、增量入库已有明确夹具验证，未改称真实实调；主要业务由公开历史与离线地图实际完成。
- 参考长度单位/CRS仍无充分原始依据，因此保留未知而非猜测；NYC原生旅行时间单位也未确认。已核实Chicago专题正常，未因此停止其他功能。
- 参考数据真实性未完全核验；样本路网、历史窗口、回测与现场当前路况不同，没有个人OD或全国准确率/商业效果承诺。来源、许可、方法和限制集中于本报告与元数据，软件页面保留简洁功能状态。
- 候选已验证本机Windows环境，跨机运行时/合法输入/用户DPAPI仍须准备并另验；未制作或冒充正式跨机安装器。未进行多节点集群容量或生产多后端并发调度验证。

两项指定P2已修复并实测，主体和本轮关键闭环通过执行复验。总指挥最终验收与发布决定仍待其独立作出。
