# 原创城市合成演示文件

全部文件是 `synthetic_test`，不是实测，不含预测结果。生成：在项目根运行 `ml/.venv/Scripts/python.exe scripts/generate_city_demo.py`。固定种子 A=20261020、B=20261106；重复运行产生相同文件。A 工作日较拥堵，B 周末较拥堵且有缓慢趋势。

| 文件 | 用途 | 预期 |
|---|---|---|
| alpha-synthetic.csv | 城市 A 全闭环 | 4,368 条、1,092 连续 UTC 日，每天四个时段；质量 READY |
| beta-synthetic.csv | 城市 B 隔离与比较 | 同样完整；规律和数值与 A 不同 |
| problem-synthetic.csv | 展示质量拒绝 | 13 条：9 有效、1 相同重复、3 错误（缺速度、错误时间、拥堵越界）；整份不入库 |
| template.csv | 四条标准字段模板 | 适合试填和统计；单独使用不满足365日预测门槛 |
| expected.json | 独立核算参照 | 全文件均值、最后一日均值和预期计数；不是模型输出 |

`city_id/city_name` 是城市编号/名称；`dataset_id/dataset_version` 是不可覆写的登记身份；`source_type=synthetic_test`。`target_type=CITY` 明确城市观测。`observed_at` 是 ISO8601 观测时间，`collected_at` 是实际/合成设定的采集时间；样例晚一分钟、同一 UTC 日。`avg_speed_kmh` 是平均速度、`speed_unit=km/h`；`congestion_index` 是独立拥堵指标，`congestion_unit=0-10`。`timezone=UTC`、`sampling=four-6h-slots`：每个 UTC 0–6/6–12/12–18/18–24 时段一条。

表单支持在文件外指定城市/数据集和元数据；文件若已声明城市编号/名称、数据集、版本、来源、单位、时区或采样粒度，与确认值不一致会拒绝。非空区域/道路/区县标识或不一致的目标编号也会拒绝，不能将其改名为城市观测。可明确选择即时采集策略；不会默认把上传时间当作历史采集时间。无偏移时间只在明确选择 UTC 后接受，其他本地时间须在每条时间中带偏移。速度可选 km/h、m/s、mph，拥堵只支持同语义 0–10/0–100，不把速度转换成拥堵。

每份上传上限 2 MiB、20,000 行、400 列。CSV 为 UTF-8（可带 BOM）；保留平面 JSON 数组上传。城市表单本轮只接入用户明确确认的原创合成数据；高级研究 JSON 路径保留原行为。
