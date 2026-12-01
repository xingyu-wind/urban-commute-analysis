# 第一阶段短历史模型与真实流量自验

本包新增 `ml/teacher_forecast.py`、`scripts/teacher_models.py`、`scripts/teacher_models_verify.py` 与6项边界测试，保留原有365日CITY模型、旧工件和发布逻辑。网页与持久任务集成由主执行代理负责；本报告仅陈述实际离线训练与核验。

实际执行的命令及退出码：

```text
ml/.venv/Scripts/python.exe scripts/teacher_models.py --output data/private/teacher-stage1-models-20261115-v2 --train --all
# exit 0：45个任务，全部拟合RF与XGBoost，并计算naive、seasonal7基线。
ml/.venv/Scripts/python.exe scripts/teacher_models_verify.py --root data/private/teacher-stage1-models-20261115-v2 --output data/private/teacher-stage1-models-20261115-v2/independent-verification.json
# exit 0：45个任务、360组候选四指标、315个未来点、工件SHA全部通过。
ml/.venv/Scripts/python.exe -m pytest ml/tests -q
# exit 0：79 passed in 12.82s，包含原有模型/适配/发布完整性测试和新增6项。
git diff --check -- ml scripts/teacher_models.py scripts/teacher_models_verify.py
# exit 0。
```

训练输入为老师15城各60个业务日的区域观测指数算术均值、Chicago29区域2025-01-21至03-31各70个连续日的官方估计速度，以及UCI一处I-94西向站点的连续79个完整日流量。各任务身份保留城市/区域、来源、原始SHA、单位、业务时区、聚合策略与模型版本。老师数据不因未知比例或流量字段而失去合法指数，也不补造日内四时点；Chicago的1月19、20日缺失，选择其后最长连续片段，不插值真值。Chicago任务单位mph；老师指数没有套0–10上限。参考坐标与地图不属于本模型包。

UCI原始48204行，唯一源本地小时时间戳40575个，同小时重复天气行7629条，流量标签冲突0个，原始零流量2个保留。完整24唯一小时的日期1214个，不完整日646个；最长连续段为2017-04-14至2017-07-01的79日。日流量为去重后24小时流量求和，单位vehicles/day。源本地民用时间保留，不伪造UTC偏移；夏令时缺失/多余小时不会补造真值。质量文件另提供真实全缓存24小时与工作日/周末流量均值及样本数，不能用作拥堵指数。UCI作者John Hogue，DOI `10.24432/C5X60B`，CC BY 4.0，数据的修改为小时去重、完整日聚合及连续片段筛选；来源和许可链接写入身份。

7日滞后、前7日均值/标准差及已知日历特征均只访问目标日之前。最少49连续日：最初21日训练（14个可用监督样本）、后14日验证、最后14日测试。验证和测试各含两个不重叠7日窗口，每个起点重新拟合，窗口内使用自身预测递归；后一个测试起点可以使用已经发生的前7日观测，这是明确的滚动起点评估。验证MAE、RMSE和固定候选顺序选模，ML相对最佳基线改善不足1%时回退；冻结选择后才评估测试。最终模型在全部已发生历史上重拟合，预测连续未来7日。没有论文中目标乘0.65的泄漏特征，没有测试选模，没有固定论文分数。

实际45任务选中：naive10、seasonal7共9、随机森林13、XGBoost13。每个任务保留所有候选的MSE、RMSE、MAE、R²和14个测试标签，负R²原样报告；常数真值R²为null。北京参考指数测试RF MAE0.0543953、RMSE0.0806818、R²0.148293；Chicago区域1选XGBoost，MAE0.365460mph、RMSE0.521455mph、R²-0.447987；UCI日流量选RF，MAE3699.209、RMSE5046.215、R²0.750243。部分任务测试表现弱于基线，不能因此改成用测试集选模，也不能宣称稳定泛化。

完整工件保留在Git忽略的 `data/private/teacher-stage1-models-20261115-v2/`，首轮目录亦保留。精选机器证据位于 `docs/stage-reports/evidence/Teacher-Reproduction-Stage-1-20261115/models/`，包括45项摘要、360组独立核验、UCI质量与三份完整评估。独立核验器使用Python标量算术重算误差，不调用模型内部评分函数，不反序列化外来pickle。重复运行两轮45任务的科学评估数值一致；时间字段反映各自实际运行时间。

该自验不替代总指挥独立验收，也不冒充网页训练、MySQL持久化或Hive实算证据。
