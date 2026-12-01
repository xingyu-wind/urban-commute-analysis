# 老师参考 SQL 交通输入盘点与提取

日期：2026-11-15（Asia/Shanghai）。本工作包只建立老师资料原始交通记录的本地研究输入，不接入正式观测库、不训练、不发布预测，不把来源标记为实测或合成。

## 实施和实际命令

新增 `scripts/reference_traffic_inventory.py`，只读解析三张白名单表：`his_traffic_data`、`district_traffic_data`、`road_traffic_data`。不执行 SQL、不调用 eval、不连接数据库。忽略用户表、预存预测、算法评价和 part 聚合结果，不将这些内容写入任何输出。原始资料仍保留在项目外原目录。

```powershell
ml/.venv/Scripts/python.exe scripts/reference_traffic_inventory.py --input 'D:\WindXingyu\Code\urban-commute-reference\大数据222门立红\db.sql' --output data/private/teacher-reference-20261115
ml/.venv/Scripts/python.exe -m pytest scripts/tests/test_reference_traffic_inventory.py -q
git check-ignore data/private/teacher-reference-20261115/inventory.json
```

实际首次提取退出 0，三表记录数分别为 9000、203、150；最终专项 22 项全部通过。输出为 Git 已忽略的新目录 `data/private/teacher-reference-20261115/`，共七个文件：三表各自的 JSON/CSV，加 `inventory.json`。已有目录（包括空目录）一律拒绝覆盖。本次没有复制全库 SQL、用户记录、模型权重或预存预测到项目。

源 SQL 大小 16,197,973 字节，SHA256 `8f923b279c15151dd1c64a88e3c69560f465dd3c744c23019cc7c4186f42bfd2`。JSON 与报告的来源类型固定为 `teacher_reference_unverified`，不是 `synthetic_test` 或已验证实测。日期只解析成无时区的文本范围，单位、坐标系和指标含义均保留待核状态。

## 实际盘点

| 表 | 行数/城市数 | 原始日期覆盖 | 关键发现 |
| --- | --- | --- | --- |
| his_traffic_data | 9000 / 15 | collect_time 为 2026-01-31 至 2026-03-31，共 60 个日字符串 | 每城 600 条；记录包含 area_id 等区域/点位属性，不能默认当成 CITY 日均观测 |
| district_traffic_data | 203 / 15 | time_human 仅 2026-04-01 10:30 | 只有一个时点；203 个 center_point 全部超过经纬度数值范围，不能作为 WGS84 直接绘制 |
| road_traffic_data | 150 / 15 | record_time 仅 2026-04-01 10:25 | 每城 10 条；traffic_index 最大 14.3890，不能直接塞入现有 0–10 契约或裁剪成 10 |

三表均未发现完整行重复、相同 id 不同内容，或候选业务键的重复/冲突。候选业务键只用于盘点：历史为 city/area_id/collect_time，区县为 city/dist_code/road_type/time_human，道路为 city/road_seg_id/record_time；它们不代表已批准的正式 ETL 主键。

原始指标范围与缺失：

- 历史 congest_index 1.0460–2.9350、avg_speed 18.23–81.02；congest_ratio 为 -0.3867–1.7330，其中 4,154 个负值，不能仅凭列名理解为 0–1 拥堵里程占比。
- 历史 flow_ratio 有 1,016 个缺失，另有 4,323 个负值，数值范围 -1.0000–6.4303。未补零、删除或把 -1 解释为缺失；是否为变化率/占位符仍待来源口径核对。
- 区县 traffic_index 0.9500–2.0640、speed 20.17–87.54；dist_name_alias 203 个缺失。
- 道路 traffic_index 1.2660–14.3890、speed 2.92–43.54；links 150 个缺失，name_add 124 个缺失。
- 历史/道路坐标数值分别在常见经纬度界内，但界内不能证明它们是 WGS84；区县坐标为百万/千万量级，本次不转换、不赋 CRS。

数据仅证明资料内存在这些记录，不能凭 SQL 字段及论文描述证明采集真实性、授权链或实际预测效果。三表的时间粒度与覆盖不一致，也不能把单时点区县/道路数据复制成历史来凑训练集。

## 解析与保真边界

支持本资料中的 CREATE 列、PRIMARY/KEY 等约束、显式 INSERT 列表（可重排）或与 CREATE 一致的隐式列表、多个 VALUES、NULL、数字字面量、UTF-8 中文、SQL 单引号转义、反斜杠转义，以及字符串内的逗号/括号/分号。SQL 注释与字符串不会作为代码运行。对不支持的表达式、INSERT 后缀、部分列、未知转义、缺失语句终止符、不完整字符串、限定库名的交通写入、特殊引号模式等明确报错，失败解析不产生输出目录。可执行注释中的交通写入也拒绝处理，避免静默漏行。

为了不经过浮点数而丢失原值，所有非 NULL 标量在 JSON 中保留为文本（包括数字字面量）；NULL 保留为 JSON null。CSV 用于便利检查，NULL 与空字符串在 CSV 中均表现为空单元格，后续清洗应以 JSON 为保真来源。CSV 不应被直接解释为已完成类型转换的标准化数据。

输出路径必须解析到本仓库 `data/private` 的新子目录，且必须被 Git 忽略；解析后的越界路径、已有目录均拒绝。控制台成功时只输出来源类型及三表计数；错误消息为固定格式/位置，不回显 SQL 数据。工具是有限 SQL 导出格式解析器，不是通用 MySQL 兼容解释器，不支持任意 SQL、动态表达式或模式变更。

## 验证与后续交接

22 项专项覆盖多 VALUES/多行、中文与 SQL 转义、字符串注释符、CREATE 注释中的逗号和括号、列顺序、缺列/缺值/尾随表达式等拒绝、凭据及预存结果排除、注入文本不执行、指标范围原样保留、重复冲突、日期/坐标异常、输出目录越界/覆盖/未忽略拒绝及失败无输出。实际输出七文件、Git 忽略和 UTF-8 城市名称均核验。

后续工作应在保留这些原始值的前提下，明确老师参考来源的时区、坐标系、速度/长度单位、拥堵指数与比例字段定义，再设计独立参考数据清洗与准入。现有城市级 365 日、四时段、0–10 预测门槛不适用于直接导入这批记录，本包未更改任何门槛，也不宣布 READY 或已获得真实训练输入。

本包没有修改前端、后端、既有数据库迁移或现有模型代码，没有提交、发布或合并。总指挥仍需独立复核工具与报告。
