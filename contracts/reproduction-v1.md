# 参考与公开交通任务契约

第二阶段修正（2026-11-17）：48个语义修正来源采用追加_V2版本，metadata保留logicalDatasetId/taskFamily/supersedes；历史与快照比较按任务族分组，不能因共同_V2后缀合并。参考lengthUnitVerification=unverified时，lengthKm/congestedLengthKm/travelTimeSeconds及其物理派生均为null，raw保留。道路空间关系为regionIds数组，唯一时regionId与parentId一致，附regionAssociation方法/边界SHA；前端区域与道路选择使用不同类型，不能将相同字符串id直接关联。Chicago日工作区按linkedHourlyDatasetId/linkedRoadDatasetId读取同源当前版本。旧来源不再作为当前分析，原始观测与旧模型留存审计。详见[最终报告](../docs/releases/Teacher-Reproduction-Final-Report-20261115.md)。

本契约独立于旧 CITY/UTC/0–10 观测接口。新增迁移 V8–V10，不修改 V1–V7 或旧发布模型。

## 身份与字段

数据集绑定 `id/cityId/sourceType/timezone/metric/unit`。参考来源为 `teacher_reference_unverified`；公开历史为 `official_public_historical`。日历字段 `localDate` 是来源业务日；只有输入具有真实时间时才填写 `observedAt`。Chicago/NYC 时间为当地民用时，UCI 未凭空补 UTC offset。

`speedKmh/congestionIndex/volume/lengthKm/travelTimeSeconds` 可为 null，禁止补零、裁剪所有指数到 10 或跨来源填字段。`sampleCount` 是原始有效估计数量，聚合速度用 `SUM(speed*sampleCount)/SUM(sampleCount)`。UCI 同小时多天气行去重，不相加；小时流量均值与完整 24 小时日总量是不同任务。

原始规范 payload、源 SHA、原行号、原字段保留；修订用追加审计的撤回与恢复。重算分析排除撤回行，预测只展示与当前训练输入指纹相符的成功结果。

## HTTP

下列新接口返回裸 JSON；错误沿用系统错误封套。读接口公开，写接口复用 ADMIN、会话、CSRF 和审计。

| 路径 | 内容 |
| --- | --- |
| GET `/api/v1/reproduction/catalog` | `datasets`，包含来源、单位、当地日期范围和有效行数 |
| GET `/api/v1/reproduction/analysis?datasetId=&from=&to=` | 含首尾日期的当地窗口；summary、daily、regions、roads、hourly、hourlyWeekdays、peaks、weekdays、weekly、monthly、severeWeekly、severeMonthly、map、mileage、latestRoads、durationCorrelation、comparison、coverage |
| GET `/api/v1/reproduction/records?datasetId=&kind=ALL&page=1&q=` | items、total、page、pageSize=50；保留 withdrawn 状态供恢复 |
| POST `/api/v1/operations/reproduction/records/{id}/revision` | `{reason,withdrawn}`；不覆盖原始观测 |
| POST `/api/v1/operations/reproduction/import` | 固定服务端适配器和缓存；HTTP 不接收任意路径或命令 |
| GET `/api/v1/operations/reproduction/imports` | 清洗入库任务与质量结果 |
| POST `/api/v1/operations/reproduction/forecast` | `{datasetId,targetId?}`，无 targetId 为该数据集日聚合任务 |
| GET `/api/v1/operations/reproduction/tasks/{id}` | WAITING/RUNNING/SUCCEEDED/FAILED、attempts、错误码和持久结果 |
| POST `/api/v1/operations/reproduction/tasks/{id}/retry` | 仅失败任务，最多三次；保留每次工件 |
| GET `/api/v1/reproduction/forecast?datasetId=&targetId=` | 当前目标 tasks 与匹配当前输入的 release |
| GET `/api/v1/reproduction/warehouse?datasetId=` | 真实 Hive 已发布 release 与 daily/weekday/hour/roadLength；无发布为 null |

## 专题口径

参考严重阈值为原量表 >1.8；Chicago 严重速度 <10 mph（16.09344 km/h）、缓行长度分子为 <20 mph（32.18688 km/h）。长度比例按同一观察时次有效道路去重计算，分母是实际观测路段总长度，不代表整城路网。日/周/月严重数量按同类实体去重。

通行分钟由正速度与明确长度推导，零速不给有限通行时间。参考耗时比使用固定 40 km/h 标准化基准，只是观测路段速度推导的通行效率比，不是百度原生指数或个人通勤耗时。NYC 原生旅行时间单位尚未正式核实，V2 保留 raw 值而令物理时间字段为空。

地图仅绘制具有明确 WGS84 的真实坐标和道路几何。参考坐标系未知的原坐标保留于来源，不作为 WGS84 点图。Chicago DAILY 工作区可联查同源同城小时与道路任务，窗口受当前日期约束，`coverage` 保留各专题真实观测范围。

## 短历史模型

至少 49 连续真实日标签，初始训练至少 21 日，14 日验证与 14 日独立测试，7 日输入窗口。缺日不插成测试真值；选最长连续片段，同长取最近。区域目标分别绑定 targetId。小时流量仅完整 24 个独立小时标签的日总量可进入日预测。

随机森林、XGBoost、naive、seasonal7 均参加比较；验证 MAE/RMSE 选模，相对基线改善不足 1% 回退。每个七日起点只用此前历史拟合，区间内递归使用自身预测。输出 MSE、RMSE、MAE、R²、sampleCount；常数真实值 R²=null，负 R²原样保留。

任务科学指纹采用排序后的规范 JSON，与 JVM Map 迭代顺序无关；队列持久化、活跃目标唯一、重复提交合并、重启中断标失败、旧成功结果保留。模型目录不能由 HTTP 指定，后端只启动固定配置脚本，不加载任意 pickle。
