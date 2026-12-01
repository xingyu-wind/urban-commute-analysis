# 纽约真实路段数据补齐结果

核查日期：2026-11-15，Asia/Shanghai。目标是实际取得可补地图、小时规律、区域道路比较及旅行时间的真实输入，而非仅罗列候选来源。本轮无账号、无费用，未写数据库、未训练。

## 实际取得的数据

官方来源为 NYC DOT，数据集 `i4gi-tjb9`，匿名 SODA API。通过有界时间查询避开全库 min/max/count 超时，已经实际下载：

| 本地文件 | 行数 | 实际内容 |
|---|---:|---|
| `recent-2000.json` | 2000 | 2026-11-14 17:47:00—19:07:06，125个路段、五个borough，包含速度、旅行时间、时间、道路名及几何 |
| `historical-20260901-2000.json` | 2000 | 2026-09-01 00:00:02—01:18:11的多路段历史观测，证实历史可匿名访问 |
| `link-4362250-20260901-20261101.json` | 16879 | Queens 单路段4362250，2026-09-01 00:01:05—2026-10-31 23:58:06，跨61个日历日，其中60日有记录 |
| `metadata.json` | 元数据 | 官方数据集列名、类型、更新信息及附件信息 |
| `inspection.json` | 检查摘要 | 本轮计数、范围、数据质量及各输入SHA256 |

所有文件存放于 Git 忽略目录 `data/private/source-completion-20261115/nyc/`，已经用 `git check-ignore` 核实。

历史单路段查询的上限为20000，实际16879行，未触及上限；当前取到的结果不是只有前几小时的截断。时间戳唯一16879个；2026-10-12整日缺测，其余有记录日每日166—288条。speed与travel_time分别有744条非正值，二者为同一批记录；不能直接作为可靠通行时间或除数。完整五分钟轴仍需后续清洗检查。

## 可直接复用的查询

以下每条匿名请求均已执行成功，不需要注册账号。PowerShell中URL应使用单引号，避免 `$where` 被当作变量。

```text
GET https://data.cityofnewyork.us/api/views/i4gi-tjb9.json

GET https://data.cityofnewyork.us/resource/i4gi-tjb9.json
  $limit=2000
  $where=data_as_of > '2026-11-01T00:00:00'
  $order=data_as_of DESC

GET https://data.cityofnewyork.us/resource/i4gi-tjb9.json
  $limit=2000
  $where=data_as_of between '2026-09-01T00:00:00' and '2026-09-01T23:59:59'
  $order=data_as_of ASC

GET https://data.cityofnewyork.us/resource/i4gi-tjb9.json
  $select=data_as_of,link_id,speed,travel_time,borough,link_name
  $limit=20000
  $where=link_id='4362250' and data_as_of between '2026-09-01T00:00:00' and '2026-11-01T00:00:00'
  $order=data_as_of ASC
```

对查询参数做URL编码即可重复取得。若将来扩大数据量，应使用日期窗口及稳定排序/分页，记录每页范围和SHA，不以一条满limit响应宣称全部数据完整。

## 字段与可补功能

官方字段：id、speed、travel_time、status、data_as_of、link_id、link_points、encoded_poly_line、encoded_poly_line_lvls、owner、transcom_id、borough、link_name。

官方2010版交通传感器元数据定义：speed是路段端点间最近间隔平均速度；TravelTime是平均车辆通过路段所需时间；linkPoints是纬度/经度点序列；EncodedPolyLine为Google兼容编码折线；Borough是五行政区；Status是无用遗留字段，不能拿来当拥堵等级。

1. 近期多路段数据可以立即补真实道路地图、行政区/路段排名、旅行时间列表及刷新展示。
2. 单路段两个月历史可以支持真实小时/日趋势、工作日周末、时段高峰分析和短历史模型实验。应以缺测检查后选定的连续训练/验证/测试区间开展，不能补造10月12日评估真值。
3. 可以用同路段过去数据估计基准速度，计算明确命名的相对速度比/延误比，补拥堵派生指标、压力排名和阈值统计；基准必须只用训练期拟合，不能从测试期反算。单位尚未核实不影响无量纲同量比，但不能将其冒称百度原生指数。
4. 依据已核实的路段几何计算长度后，可以给出采样路网范围内的拥堵长度占比；不能代表纽约全部路网。当前部分link_points字符串末尾被截断，优先核验完整encoded_poly_line解码；缺损几何需排除或单独记录，不能将残缺折线作为完整长度。

## 尚需明确但不阻断其他功能的字段

官方旧元数据未明确speed单位、TravelTime单位和时间标准；Socrata字段类型为calendar_date，字符串无UTC偏移。因此本轮没有猜成km/h、秒或UTC。NYC常用mph并不是该具体数据字段的正式依据。可暂存原值和无量纲相对指标，待找到字段级依据再转换；主线Chicago已由另一代理查得明确mph及miles，可优先承担需要确定单位和路段长度的完整任务。

不要因为NYC没有原生0–10指数就拒绝整个来源；应采用可审计的衍生指标契约。不要把单路段实验当成已取得所有125路段的两个月历史；扩充只需按上述link_id和日期模式分批请求，不需购买全库。

## 文件身份

- 历史单路段JSON SHA256：`8713c50c258eeb45c66b9a65598f8759b25ddc4992f2b9d03d4e61a1d4904622`。
- 近期多路段JSON SHA256：`e10eb7c4bc7474507b4df76bd0a4b514be01298f2a81424dbb6e34912e3d400b`。
- 历史多路段2000行JSON SHA256：`8201916eb7786a924b84c7c1af36224c415db462f659bf113e120a8c929cd5f7`。
- 官方元数据本地JSON SHA256：`bf783ca6521ccbc9d098f53880e4b9160fe009c3265cc61c4b0c2535459db587`。

本地文件是PowerShell写出的UTF-8响应副本，哈希用于标识本地输入；不冒称服务器公布校验和。

## 官方依据及使用说明

- [NYC DOT官方数据入口](https://www.nyc.gov/html/dot/html/about/datafeeds.shtml)：明确速度传感器数据提供给公众研究与应用，链接实际数据源及元数据。
- [官方数据集](https://data.cityofnewyork.us/Transportation/DOT-Traffic-Speeds/i4gi-tjb9)。
- [官方字段元数据PDF](https://www.nyc.gov/html/dot/downloads/pdf/metadata-trafficspeeds.pdf)：公开免费获取、字段定义和Google兼容折线。
- [NYC Open Data使用条款](https://opendata.cityofnewyork.us/overview/#termsofuse)。正式使用时保留NYC DOT来源署名及其官方要求的应用免责声明；统一放在项目最终来源与使用说明中，不把大段文案散布交通展示页面。

本轮仅取得并核查公开输入，尚未进行清洗入库、几何解码、模型训练或业务页面联调；交给实施阶段时已经有实际文件和可重复查询，不再是“只有一个候选入口”。
