# 第一阶段数据、采集与真实数仓交付

任务日期：2026-11-15；最后整理：2026-11-16，Asia/Shanghai。本报告为执行自验，独立验收由总指挥另行完成。主提示词为 `docs/prompts/Teacher-Reproduction-Stage-1-Implementation-20261115.md`。

## 已完成的实际链路

现成原始输入及本轮补取的 Chicago 完整七日路段输入，已经过来源专用适配、字段质量检查、主阶段 MySQL 入库。官方 DataX 引擎分别实际完成规范 TSV 同步和 MySQL JDBC 导出，两次均为 81,213 行、0 失败、全行对账一致。随后本轮数据实际进入 GitHub Actions 中隔离的 HDFS/Hive，完成 ODS、DWD、DWS、ADS、HDFS 文件往返、独立逐值重算，以及追加发布到本机 `reproduction_warehouse_release`；没有用 Python 的期望值替代 Hive 运算。

实际数仓执行：

| 输入 | 实际 CI | 层数与结果 | MySQL 发布 |
|---|---|---|---|
| Chicago 6,678 行：日 2,552、小时 2,016、完整七日道路 2,110 | [run 43730773466](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43730773466)，成功；commit `d7eaf28dde21efb6505b5ba92617a95be384e42a` | ADS 日 123、日期类型 6、小时 48、路段时次 964；6,567 个指标值逐一核验 | `teacher-chicago-hive-20261115`，PUBLISHED |
| 老师白名单交通 9,353 行加同批 Chicago 6,678 行，总 16,031 | [run 43731590349](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43731590349)，成功；commit `4edc716052837f7fd8763ebefbb70b240b8496a3` | ODS 16,031、DWD 16,031、DWS 12,010、ADS 日 1,053；日期类型 66、小时 78、路段时次 964；11,547 个指标值逐一核验 | `teacher-reference-chicago-hive-20261115`，PUBLISHED；实际重放返回 `reused=true` |

官方镜像固定为 `apache/hive:4.1.0@sha256:b957bb0e698e560d24e162b7549d79f191d58703e92899a886618c317f6e8f30`，内含 Hadoop 3.4.1、Hive 4.1.0；单 NameNode/DataNode、临时 Derby Metastore、Tez local mode。未宣称多节点或 YARN 集群。`hdfs fsck` 的实际结论为 HEALTHY，日志包含 `TEACHER_REAL_HDFS_HIVE_PASS`。

## 输入与质量

原规范包保留于 `data/private/teacher-stage1/normalized.json`，SHA256 为 `492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832`。共 53 个独立数据集、1,592 个空间实体、81,213 条观测，原有包没有覆盖或改写。来源、城市、目标层级、日期、时区、单位、样本数、原始行和源文件 SHA 一并保留。

| 来源 | 输入及实际处理 |
|---|---|
| 老师历史、行政区、道路 | 9,000 / 203 / 150 条核心有效记录全部保留；日历史不伪造采样时间。历史可选 `congest_ratio` 4,154 个负值、`flow_ratio` 5,339 个缺失或负值仅隔离语义，不删除合法核心指标；原值留在 raw。道路指数最大 14.389 原样保留，没有裁剪到 10。坐标参考系未知的记录不冒充 WGS84。 |
| Chicago 区域日／小时 | 90 日窗口有 88 个有效日、2,552 行，`sampleCount` 总和 360,963；3 区 28 天有 2,016 个小时聚合，小时无缺桶。按 `speed_sum/sample_count` 保留可加总权重，不平均已经舍入的均值。 |
| Chicago 原路段前缀 | 5,000 行只是约 40 分钟窗口，不能称完整一天；-1 无估计剔除 3,448 行，保留有效 1,552。 |
| 本轮补取 Chicago 七日道路 | `2025-02-01 <= time < 2025-02-08`，指定路段 127、129、133。实际匿名下载 3,003 行、manifest.complete=true；-1 无估计剔除 893，保留 2,110。不是全市路网；数仓实际采用此完整指定实体窗口。 |
| NYC | 近期 2,000、单路段历史 16,879；保留源零速记录。官方字段元数据没有明示速度／旅行时间的物理单位，因此另行版本纠正，见下段。 |
| UCI I-94 | 48,204 行去掉同小时相同车数的天气重复 7,629，保留 40,575 个唯一小时；不同天气行没有重复相加。2 个零流量观测保留；冲突小时 0，缺小时 11,976，不插值为测试真值。模型侧另选完整连续日段。 |

本轮新增的完整道路下载清单为 `data/private/source-completion-20261115/chicago-segments-7d/manifest.json`，记录有界查询、排它结束日期、实际下载时间、页数、每页 SHA 和完整性。规范数据的 15 项独立断言均通过，包括逐源 SHA、实体绑定、14.389 不裁剪、负可选原字段不补零、日日期不造时间、UCI 同小时不重复、Chicago mph 换算和服务端 sample_count 总和。

NYC 纠正采用追加版本，避免改写已入库输入：`data/private/teacher-stage1-nyc-v2/normalized.json` 的 SHA 为 `855975ab683098a71cfc32d8da163f60953ae4a579541fb6ca874563edb74bf2`，含 `NYC_RECENT_V2` / `NYC_HISTORY_V2` 两个新数据集和 18,879 条观测。`travelTimeSeconds` 全部为 null，原 `raw.travel_time` 保留；不能在此基础上显示分钟或秒。速度 mph 的研究解释来自同数据集原研究作者，metadata 明确 `unitVerification=research_source_not_official`，没有把研究解释写成官方确认。主阶段负责导入与隐藏被替代的 V1 目录，原行和原 SHA 继续保留。

## 数仓口径与发布准入

`bigdata/sql/teacher-reproduction.hql` 从原观测 TSV 建 ODS，DWD 按观测 id 去重并强类型转换，DWS 保留目标／日的和与有效样本数，ADS 生成日、日期类型、当地小时和道路同次长度专题。独立 Decimal 计算在 `bigdata/teacher_warehouse.py`；不是读 Hive 数值反推期望值。

速度统一为 km/h，Chicago 长度为 miles×1.609344 后的 km。观测道路拥堵长度占比为同一时次 `SUM(lengthKm WHERE speedKmh<32.18688)/SUM(valid observed lengthKm)`；严重道路阈值为低于 16.09344 km/h。阈值对应 20 mph、10 mph 的本项目固定研究定义，不称官方拥堵等级。分母仅为同次有估计的被观察道路，不称全城里程。正速度时派生道路通行秒数为 `lengthKm/speedKmh*3600`，零速道路单列 `stopped_roads`，不产生无穷耗时。参考原生指数保持原量表；不把其原可疑比例列当里程分母。

日级参考数据没有 24 小时样本；区县／道路单时点在数仓保留其实际小时桶，但这个桶不构成 24 小时规律或高峰证据。完整小时规律由 Chicago 小时数据和 UCI 小时任务承担。流量日 ADS 的字段是有效小时样本均值；模型的完整日流量标签另由 24 个唯一小时求和，两者任务单位分别保存。

`bigdata/teacher_publish.py` 发布前再次实时查询 GitHub 成功结论、commit、输入 manifest、artifact SHA，检查真实 HDFS/Hive 结束标记和 HDFS 往返 SHA，重算每个 ADS 值，再将本机数据库的全部对应观测字段与冻结 TSV 核对。只允许追加 PUBLISHED 发布，不覆盖旧发布 id；同 id 不同来源／结果拒绝。MySQL binary JSON 的末位浮点舍入允许 1e-12 相对容差，键、身份、SHA、字符串、日期严格相等。三类实际导出损坏自验均被拒绝：删日聚合行、改 sample_count、重复聚合键。

页面读取入口由主阶段实现：`GET /api/v1/reproduction/warehouse?datasetId=...`。结果仅筛选对应数据集，不把 Chicago 或其他城市的数值补到参考城市；完整结果保存在 V10 `reproduction_warehouse_release` 中。

## 实际环境、隐私和失败现场

本机无 Docker、Hadoop、Hive，WSL 无已安装发行版；未安装系统特性、未调整安全策略，也未伪造 `GITHUB_ACTIONS`。本轮改用项目已授权的真实 GitHub Actions。数仓运行器显式接收 `TEACHER_RUN_MODE=ci-container` 或 `local-container`，只允许容器内 `/tmp/teacher-reproduction.*` 下新建空 NameNode 目录，不接触既有 HDFS。

实际 GitHub API 核实项目仓库是公开的。因此 Chicago 官方公开数据可以进入专用证据分支；老师规范交通逐条数据没有提交 Git。参考包只包含白名单交通数值、日期与散列实体 id，以 gzip/base64 分为 12 片，经 LibSodium sealed box 加密写入唯一临时 Actions secret。工作流只在临时 runner 内解包。artifact 排除了 `source.tsv` 和 `download.tsv`，保留聚合结果、层数、HDFS 往返 SHA／计数和执行日志；没有区县姓名、账号、密码或原 SQL。12 个临时 secret 已在成功后全部删除，并通过 API 检查没有残留；精选证据保存清理结论，不保存 secret 值。PyNaCl 仅安装到 Git 忽略的工具依赖目录，没有修改 ML 科学环境。

首次公共 Hive CI 在输入 SHA 校验阶段失败，原因是 Windows 生成的 TSV CRLF 在 Git 文本规范化后变 LF。已将 TSV writer 固定 LF，重跑后 SHA 验证及真实数仓全部通过；保留失败日志 `hive-first-failure.log`。首次 DataX 文本同步因 Windows 反斜杠路径被插件正则解析失败，已使用正斜杠绝对路径修复；旧现场仍留在 `data/private/teacher-stage1/datax-run1/`，未覆盖。发布重复自验发现 MySQL JSON 的末位 IEEE-754 舍入差异，已改为上述极小数值容差，重放通过。

## 百度采集器及技术项

`scripts/baidu_traffic.py` 支持服务端 AK 环境变量、道路／矩形／周边／多边形请求配置、有限并发、共享限流、超时、有限重试、定时轮次、原响应 SHA 存档、接受行与质量计数、事件日志、增量去重以及离线官方响应导入。AK 不写参数输出、原响应或错误日志；没有使用参考源码密钥。非法／负速度拒绝，零速保留；拥堵距离按官方米字段转换 km。离线输入来源类型为 `baidu_official_response_offline`，不会标成 live。

实际 5 项采集专项测试通过，覆盖离线去重与单位、错误状态拒绝、有限重试不泄露 AK、非法数值与零速处理、带偏移采集时间跨日归 UTC。另实际执行离线测试夹具，接受 1 行、0 拒绝。该文件是明确的测试夹具，不能作为成功采集真实百度数据的证据。尚无授权 AK，真实百度请求仍为具体外部依赖。高级 link 级字段还取决于百度高级权限。

采集器另已完成实际可选增量入库：`--import-db` 使用上述来源专用 V8 导入器，按原响应 SHA 注册不可变版本；默认不连数据库。同响应重放不新增观测，不改写已有包。`--fixture` 强制使用独立 `synthetic_test` 任务，名称含测试夹具并设置 `active=false`，不影响普通页面的真实／参考目录。实际对同一 fixture 连续导入 3 次，数据库仍为 1 个观测，三次导入审计保留；输入 `2026-11-15T08:00:00+08:00` 已真实存为 UTC `2026-11-15T00:00:00+00:00`。未配置 fixture 的授权 live／离线响应保留相应来源类型；此路径的实调仍待 AK。证明为 `baidu-fixture-mysql.json`。

DataX 已采用并真实执行 Alibaba 官方 202309 分发，两个 job 分别验证规范 TSV→TSV、MySQL JDBC reader→TSV 异构归档。后者的临时明文 job 只存在 Git 忽略目录中的执行期，finally 删除；保存的 job 和日志已脱敏。MySQL 发布由项目事务发布器承担，不冒称 DataX 写入应用当前指针。论文提到的 Spark、DataEase 没有引入：本轮专题计算实际由 Hive 和既有后端负责，可视化由 Vue/ECharts 负责；没有声称运行 Spark 或 DataEase。

## 复现入口与证据

新输出目录必须不存在；原不可变包不覆盖。已有本轮输入时直接复用其 SHA。下面命令均有本轮实际执行结果，`run-local` 是为有 Docker 的授权本机提供的等价可执行入口，本机本轮实际采用 CI：

```text
ml/.venv/Scripts/python.exe scripts/teacher_data_checks.py data/private/teacher-stage1/normalized.json
ml/.venv/Scripts/python.exe bigdata/teacher_datax_mysql.py --local-dev --datax-home data/private/teacher-tools/datax --output <全新输出目录>
ml/.venv/Scripts/python.exe bigdata/teacher_warehouse.py bundle --include-reference --input data/private/teacher-stage1/normalized.json --output <全新私有bundle目录>
ml/.venv/Scripts/python.exe bigdata/teacher_private_ci.py --bundle <私有bundle目录> --output <私有submission.json>
ml/.venv/Scripts/python.exe bigdata/teacher_ci.py --collect-run <成功runId> --output <全新私有evidence目录>
ml/.venv/Scripts/python.exe bigdata/teacher_private_ci.py --cleanup <私有submission.json> --output <清理结论.json>
ml/.venv/Scripts/python.exe bigdata/teacher_warehouse.py reconcile --bundle <bundle目录> --evidence <真实CI evidence目录>
ml/.venv/Scripts/python.exe bigdata/teacher_publish.py --local-dev --bundle <bundle目录> --evidence <真实CI evidence目录> --release <新发布id>
ml/.venv/Scripts/python.exe bigdata/teacher_warehouse.py run-local --bundle <bundle目录> --output <全新输出目录>
ml/.venv/Scripts/python.exe scripts/baidu_traffic.py --offline data-pipeline/examples/baidu-response-fixture.json --captured-at 2026-11-15T08:00:00+08:00 --output data/private/teacher-stage1/baidu-fixture-db --import-db --local-dev --fixture --city-id BAIDU_FIXTURE --city-name 测试路况
```

CI 提交依赖当前授权的 GitHub credential helper 和 Actions 权限；认证只在内存中使用。必须跟进到完成并调用 cleanup，即使运行失败也清理临时 secret。`--collect-run` 下载和核验真实运行资料，不是启动任务。私有规范源只允许 `teacher_private_ci.py` 通道；不要把其 source.tsv 手动提交公共 Git。

精选机器证据在 `docs/stage-reports/evidence/Teacher-Reproduction-Stage-1-20261115/data-warehouse/`，含来源 SHA／行数、15 项质量断言、NYC 纠正、完整道路下载 manifest、两类 DataX job／日志／对账、两轮真实 Hive run／job／runtime／对账／发布、损坏导出拒绝和临时 secret 清理。工件 hash 与代码 hash 见其中 `manifest.json`。原始输入、原 TSV、下载 ZIP、完整模型、工具二进制及本地凭据继续留在 Git 忽略目录。

来源与定义：[Chicago 路段官方字典](https://data.cityofchicago.org/api/views/4g9f-3jbs.json)、[Chicago 区域官方字典](https://data.cityofchicago.org/api/views/kf7e-cur8.json)、[NYC DOT 官方字段元数据](https://www.nyc.gov/html/dot/downloads/pdf/metadata-trafficspeeds.pdf)、[NYC 同源研究作者速度单位解释](https://medium.com/stanford-cs224w/using-a-spatial-temporal-graph-attention-network-and-dot-traffic-sensor-data-to-predict-nyc-traffic-d4301693a953)、[UCI 数据和 CC BY 4.0 署名](https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume)、[百度 Traffic API 概览](https://lbs.baidu.com/docs/webapi?title=traffic/traffic)、[百度官方字段与单位](https://lbs.baidu.com/docs/webapi?title=traffic/traffic-polygonseek)。UCI 作者 John Hogue，2019，DOI `10.24432/C5X60B`；其源日期按官方 local CST 业务日使用，不伪造 UTC 时间点。
