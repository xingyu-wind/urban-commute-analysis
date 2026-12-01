# 第二阶段数据修正与数仓复验

任务编号20261115，执行日期2026-11-16，Asia/Shanghai。依据总指挥2026-11-16独立复核，两项P2采用来源版本修正；第一阶段原始包、模型、日志及源码归档不改写。本报告的真实CI、DataX与后续发布证据属于第二阶段，不将旧日志改名作为本轮执行。

## 两项来源修正

`scripts/teacher_data_prepare.py`修正参考物理长度语义，并根据Chicago官方Traffic Tracker区域矩形建立路段关联。`scripts/teacher_stage2_data.py`生成追加版本，完整活跃包位于 `data/private/teacher-stage2/active/normalized.json`，SHA256为 `ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303`。共53个数据集、81213条观测、1592个实体，48个有语义改动的数据集使用旧ID加`_V2`，元数据保留logicalDatasetId、taskFamily、supersedes及纠正原因。其他5个现有数据集不变；NYC采用此前已确认的V2纠正版本，不重复创建版本。

原第一阶段包SHA仍为 `492a74a23d66763cc3717eb1f02711b391e042f0e061de7ba6e530274eef7832`。纠正后另在新目录重建一次，两个新包字节SHA完全一致，没有覆盖第一次输出。

### 参考长度

检查老师SQL三张白名单交通表：`congest_length`注释仅为“拥堵长度”，`length`注释仅为“长度”；RoadTrafficData/DistrictTrafficData的Java实体仅声明BigDecimal，没有单位注解。论文相关段落提及长度，但没有建立这些具体存储字段与米/千米的换算约定。因此不凭字段名或数值大小推断物理单位。

全部9353条参考规范观测的lengthKm、congestedLengthKm、travelTimeSeconds均为null；原始length/congest_length保持在raw中。速度、指数、日期、采样数、目标实体及raw逐条与第一阶段原包核对一致。此修正不会删除合法核心记录，也不会裁剪道路14.389的参考指数。具体来源核查和SHA见`reference-unit-inspection.json`；这是一项保守的单位语义纠正，不宣称证明原值必然属于某个别的单位。

### 区域道路关系

使用来源文件 `chicago-region-sample.json` 给出的官方Traffic Tracker矩形west/east/south/north。边界文件SHA为 `3767579e0a88a570c5eb56c664f59e94a5aa165822bc762b9600388ee0ea5d58`。在已明确WGS84的坐标下，要求路段所有提供端点均被同一矩形包含，含边界；矩形为凸集，给定两端点之间的线段也在其中。未用名称、最近区域或中点代替整段判断。多重包含保留完整regionIds，不猜唯一归属；跨界未完全包含时保留空集合。

实体与道路观测统一输出regionId/regionIds；唯一归属时parentId与regionId一致，附regionAssociation方法、边界源URL及SHA。实际完整七日道路：127→区域8 Lincoln Park-Lake View，129→区域4，133跨界未完全包含→空。独立检查对3662条道路观测从原始端点以Decimal再次计算所有包含关系，结果全部一致；Chicago已确认的miles→km、mph→km/h换算与正速度通行时间继续保留。

4项边界测试覆盖实际127/8、跨界不能按中点归属、多重包含稳定保留、边界包含和无几何不造关联。`CHICAGO_DAILY_V2`明确链接 `CHICAGO_HOURLY` 与 `CHICAGO_ROADS_7D_V2`，提供给同城分析工作区。

## 本轮真实数仓

独立离线作业使用纠正后的参考9353条与Chicago6678条，总16031条。冻结TSV SHA为 `1bdda93d38efae0617ea46d207ae8cc35440d833d86f720e79113fd500450c96`；48个数据集。source.tsv只在私有缓存与临时CI runner中存在。

本轮真实执行：[GitHub Actions run43892430829](https://github.com/xingyu-wind/urban-commute-analysis/actions/runs/43892430829)，commit `1a884d91e3ff5d12e2a8a3723f03e6e9f0a77625`，结论success。运行使用与第一阶段相同的锁定Apache Hive4.1.0镜像、Hadoop3.4.1、独立NameNode/DataNode、Derby Metastore、Tez local。日志实际给出ODS16031、DWD16031、DWS12010、ADS_DAILY1053，HDFS fsck为HEALTHY并有真实完成标记；HDFS下载后的SHA与冻结TSV一致。

| 专题 | 实际导出行数 | 本轮独立核对值数 | 差异 |
| --- | ---: | ---: | ---: |
| 日聚合 | 1053 | 5265 | 0 |
| 工作日/周末 | 66 | 264 | 0 |
| 当地小时 | 78 | 234 | 0 |
| 路段同次里程/耗时 | 964 | 5784 | 0 |

共11547个值从冻结原始TSV独立重算通过，未以Python期望数值作为Hive输入。再次实际损坏日导出：删除一行、改sample_count、重复聚合键，三类均被拒绝。新HQL/对账器识别新增版本ID，未把改名后真实道路遗漏出里程计算。

仓库为公开仓库，参考逐条数值使用12片临时Actions secret加密传输；未进入Git历史或artifact。下载工件仅保留聚合结果、日志、层计数及HDFS往返SHA/行数。本轮12个临时secret已全部删除，并通过API核实无残留；清理证明不含secret值。新`teacher_stage2_ci.py`可跟进提交到实际完成，finally执行清理，失败亦保留现场。

## DataX及发布

本轮官方DataX引擎已实际执行纠正完整包的TXT→TXT归档，81213读取/81213写出，exit0，全行排序比较相同。随后在第二阶段新隔离MySQL中实际执行JDBC reader→TXT，同样81213读取/81213写出、exit0，所有行与独立查询排序内容完全一致，排序内容SHA为`20dcb9f725da7d2190582842b2aca55682b9018969b11ca0c65fc05659c1c14b`。两份输入SHA均对应本轮ebb5…包，没有用第一阶段日志替代。JDBC入口新增明确expected-rows准入，并拒绝空源，避免“0行也全等”误判；临时含密码job在finally删除，精选job和日志已脱敏。

`teacher_publish.py`对本轮成功CI身份、commit、私有manifest、官方artifact摘要、HDFS往返和全部对应MySQL原始观测再次核验，随后真实追加PUBLISHED发布`teacher-stage2-reference-chicago-20261116`。首次发布reused=false，立即重放同一发布id/同一输入返回reused=true，所有旧发布与旧源保留。本轮官方artifact ZIP SHA为`53fcf062e01420a2e214aaca760cdeb39af124274a346424a3b2be6ed4dd924a`。

本轮发布结果包括48个来源版本。新服务实际GET `/api/v1/reproduction/warehouse?datasetId=REF_68c77e15513256_HISTORY_V2`可读该发布；网页和专题联动的独立有数据浏览器验收由主阶段完成，不把本报告中的源级/数仓核验冒充浏览器验收。

## 复现命令和证据

```text
ml/.venv/Scripts/python.exe scripts/teacher_stage2_data.py --output <新目录>
ml/.venv/Scripts/python.exe scripts/teacher_stage2_data_checks.py --input <纠正包> --output <核验.json>
ml/.venv/Scripts/python.exe -m pytest scripts/tests/test_teacher_stage2_data.py -q
ml/.venv/Scripts/python.exe bigdata/teacher_datax.py --input <纠正包> --datax-home data/private/teacher-tools/datax --output <新目录>
ml/.venv/Scripts/python.exe bigdata/teacher_warehouse.py bundle --include-reference --input <纠正包> --output <私有新bundle目录>
ml/.venv/Scripts/python.exe bigdata/teacher_private_ci.py --bundle <私有bundle> --output <私有submission.json>
ml/.venv/Scripts/python.exe bigdata/teacher_stage2_ci.py --submission <submission.json> --output <私有新运行目录>
ml/.venv/Scripts/python.exe bigdata/teacher_warehouse.py reconcile --bundle <私有bundle> --evidence <本轮真实Hive目录>
ml/.venv/Scripts/python.exe bigdata/teacher_checks.py --bundle <私有bundle> --evidence <本轮真实Hive目录> --output <核验.json>
ml/.venv/Scripts/python.exe bigdata/teacher_datax_mysql.py --local-dev --datax-home data/private/teacher-tools/datax --input-sha ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303 --expected-rows 81213 --output <新目录>
ml/.venv/Scripts/python.exe bigdata/teacher_publish.py --local-dev --bundle <私有bundle> --evidence <本轮真实Hive目录> --release teacher-stage2-reference-chicago-20261116
```

精选证据位于 `docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115/data-warehouse/`；原始输入、TSV、工具、私有submission及完整下载ZIP仍在Git忽略目录。公共证据不含凭据、原始用户、全库dump或参考逐条数值。

本轮依旧是离线批处理数仓：网页同步/模型训练不在每次请求中启动Hive。Hive覆盖本批16031条参考和Chicago输入；81213是完整活跃观测规模，二者不能混说。DataX是规范归档与JDBC同步工具，Hive ADS写入MySQL由独立核对后的项目事务发布器承担。
