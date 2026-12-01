# 第二阶段模型与UCI独立复验

任务编号：20261115。执行日期：2026-11-16，Asia/Shanghai。本包由第二阶段模型核验代理执行，独立读工件、重算指标并重新拟合；不代替总指挥最终验收，也不把离线任务说成网页任务。

## 本轮实际执行

先阅读第二阶段提示词、总指挥复核及功能/模型/数仓三份独立报告，确认两项P2由数据与界面域修正。模型主体 `ml/teacher_forecast.py` 没有重写；旧数据包、模型、评估和源码ZIP均保留。

新增 `scripts/teacher_stage2_models_verify.py`，实际完成两个相互区分的步骤：

1. **旧45项工件的本轮只读独立核验**：从training-input日期轴重新定位验证/测试窗口，核对真实标签、拟合截止、监督样本数、切分边界、四指标、验证集选模规则、未来七日日期和工件SHA。不调用模型评分函数，不反序列化joblib。
2. **纠正后新来源的本轮45项实际训练**：从新active bundle生成15个参考城市、29个Chicago区域和1个UCI日流量任务，真实执行RF/XGBoost及基线，并独立核验新工件。不是读取第一阶段结果充当第二阶段拟合。

本轮输入为 `data/private/teacher-stage2/active/normalized.json`，SHA256：`ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303`。参考HISTORY及Chicago DAILY采用新`_V2`数据集身份，保留logicalDatasetId、来源类型、原始source SHA、bundle SHA、单位与业务时区。参考未知物理长度已经置null，预测目标仍是原指数；Chicago目标仍是官方历史估计速度，单位km/h。UCI独立为辆/日。

## 结果

| 检查 | 旧工件本轮只读核验 | 纠正源本轮重新训练核验 |
| --- | ---: | ---: |
| 任务 | 45 | 45 |
| 候选评估集合 | 360 | 360 |
| held-out标签逐值比对 | 5040 | 5040 |
| 连续未来点 | 315 | 315 |
| 选模/日期/工件SHA | 全部一致 | 全部一致 |

实际拟合追踪记录RF193次、XGBoost193次，共386次：每算法在45项任务的4个回测起点分别拟合，另对最终选中的13个RF和13个XGB任务拟合最终模型。不是只创建模型对象。45项最终选择为RF13、XGB13、naive10、seasonal7共9。

所有765次七日预测调用均检查实际推理过程：机器学习的2702行递归特征与“历史加已经生成的预测”独立构造的七日滞后、均值、标准差、日历逐值相符；2653个基线预测步也逐步核对。结果没有访问窗口内尚未发生的真值。追踪只观察本轮内存中的实际拟合模型，没有向模型注入测试目标，也没有将测试分数用于选模。

模型准入仍为至少49个连续真实日；14日验证、14日独立测试，各两个7日滚动起点。选择由验证MAE、RMSE及固定候选顺序决定，机器学习相对基线改善不足1%时回退。独立核验器没有调用生产`select()`，而是重新计算选择规则。常数真值R²为null，负R²原样保存。

## 本轮示例结果

下表均为新离线任务、14个测试标签。网页训练另有其输入排序、任务身份与工件，不能拿本表替代页面结果；不同指标单位也不能直接拼成统一准确率。

| 任务 | 模型 | 单位 | MSE | RMSE | MAE | R² |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 北京`REF_68c77e15513256_HISTORY_V2` | RF | 指数 | 0.00650955549 | 0.0806818163 | 0.0543952864 | 0.148293223 |
| Chicago区域1`CHICAGO_DAILY_V2` | XGB | km/h | 0.704258754 | 0.839201259 | 0.588152088 | -0.447988587 |
| UCI完整日流量 | RF | 辆/日 | 25464284.4763 | 5046.214866 | 3699.209262 | 0.750242658 |

北京数据截止2026-03-31、预测2026-04-01至04-07；Chicago截止2025-03-31、预测2025-04-01至04-07；UCI截止2017-07-01、预测2017-07-02至07-08。真实训练/生成时间另行保存，没有把历史预测日期改成今天。

## UCI原始输入的本轮独立清洗

直接读取原ZIP `data/private/source-review-20261115/uci-metro-traffic-volume.zip`，SHA256 `b99aeabcbd6cc86f642da3a79d90883425798f58abd3b3302da2fa19dda73768`，重新用标准库CSV/GZIP解析，不沿用第一阶段已清洗小时文件。

- 原始48204行；唯一当地小时40575；相同小时天气展开重复7629；标签冲突0。
- 零流量2小时保留；完整当地小时轴有11976个缺小时，没有补零或插值。
- 1214个完整日、646个不完整日；完整日要求0–23时共24个独立小时标签，不仅检查行数。
- 最长连续完整片段为2017-04-14至2017-07-01，共79日。日标签是去重后24小时车数之和；使用原当地民用小时，未虚构UTC偏移。
- 与纠正active bundle中全部40575个UCI时间戳和车数逐项相等；本轮独立生成的日序列SHA为 `c64a6dcc633f13bbf176920ab2816147e19b0111633a4f61449a57a02b30f463`。

UCI作者John Hogue，2019，DOI`10.24432/C5X60B`，CC BY 4.0。该输入是站点流量，不是多区域拥堵或个人通勤人数；本轮结果只描述选定历史片段的回测。

## 命令、退出码与证据

```text
ml/.venv/Scripts/python.exe scripts/teacher_stage2_models_verify.py --existing data/private/teacher-stage1-models-20261115-v2 --output data/private/teacher-stage2/models-baseline-final
# exit 0，45旧工件独立重核。
ml/.venv/Scripts/python.exe scripts/teacher_stage2_models_verify.py --bundle data/private/teacher-stage2/active/normalized.json --output data/private/teacher-stage2/models-run1
# exit 0，45新来源任务重新实际拟合并独立核验。
ml/.venv/Scripts/python.exe -m pytest ml/tests/test_teacher_forecast.py -q
# exit 0，6 passed in 1.93s。
```

所有输出使用新目录，拒绝覆盖旧工件。完整新输入、权重、run/evaluation等位于Git忽略的 `data/private/teacher-stage2/models-run1/`。精选证据位于 `docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115/models/`：`execution.json`保存命令/退出码/代码SHA，`actual-fit.log`为本次45任务日志，`corrected-source-verification.json`为本轮新结果，`old-artifacts-independent-recheck.json`为旧结果独立复核，另有fit追踪、UCI质量与三份代表评估。

核心模型代码SHA：`b94b2e4cf397134e5b28b8e906f14937a45056ba76523890e4f0d3d694c601b5`。本轮核验脚本SHA：`55d0907444392d14ae1cb93b0ddfa5587ceebdabecb4e3580d5df2855bd79fab`。

本包没有向MySQL发布这些45个离线工件，没有重启服务或修改账号。网页后台训练、持久化、重试/重启以及修正后的区域道路联动由主阶段在隔离演示环境另行复验；不能把本包结论扩写成它们已经通过。
