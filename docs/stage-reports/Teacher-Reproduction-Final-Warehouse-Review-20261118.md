# 第二阶段数仓与候选交付最终独立复核

复核日期：2026-11-18，Asia/Shanghai。总指挥委派，只读检查最终源码、私有源包、真实作业导出、归档和当前运行进程；没有触发CI、重跑DataX、发布数据库、启动或停止服务。此次调用候选检查函数仅核对文件和依赖，不执行START/STOP。

## 验收结论

本次纠正输入的离线HDFS/Hive→独立核对→MySQL发布，以及DataX同步归档，具备相互一致的实际工件与执行证据。重新核对全部11547个Hive数值、两类81213行DataX输出、源码ZIP和本机候选文件身份后，未发现阻止该范围最终接受的问题。

可以接受为老师所要求的核心离线大数据分析链路和本机候选交付。是否所有业务专题和模型表现均达到目标，须与其他独立复核合并；本报告不以数仓通过替代全部软件验收。

## 本次重新执行的只读核对

### 新输入与真实Hive作业

- 读取 `data/private/teacher-stage2/hive-bundle/source.tsv` 及manifest，确认实际16031行，冻结TSV SHA为 `1bdda93d38efae0617ea46d207ae8cc35440d833d86f720e79113fd500450c96`，与HDFS往返证据一致。
- 其父规范包身份为 `ebb5f1361d0d525445908fd4e36dc21aa936cc9c41fd8ed9117f80ee9be79303`，是第二阶段纠正包，不是第一阶段原包。
- 新CI身份为43892430829，commit `1a884d91e3ff5d12e2a8a3723f03e6e9f0a77625`。读取其本地收集的成功run/job、HDFS/执行记录与发布工件；artifact ZIP实际SHA与publication中的 `53fcf062e01420a2e214aaca760cdeb39af124274a346424a3b2be6ed4dd924a` 一致。
- 直接在内存中从源TSV用Decimal重算，并逐键、逐列比较 `data/private/teacher-stage2/ci-run1/hive/` 的本次实际导出，未调用会写证据的reconcile/publish：

| 专题 | 实际导出行 | 本次核对数值 | 不一致 |
|---|---:|---:|---:|
| daily | 1053 | 5265 | 0 |
| weekday | 66 | 264 | 0 |
| hour | 78 | 234 | 0 |
| road_length | 964 | 5784 | 0 |
| 合计 | 2161 | 11547 | 0 |

核对中检查键集合、重复键、列宽、空值和数值容差，不仅比较汇总行数。对应新发布为 `teacher-stage2-reference-chicago-20261116`；本轮初次发布和重放证据绑定相同新输入与CI，不是改名引用原阶段发布。

### DataX实际输出

读取本轮 `datax-mysql-run1` 和 `datax-txt-run1` 的真实synced文件，分别重新计数81213行。MySQL导出排序内容的SHA与独立期望SHA、报告actual SHA三者一致；TXT导出逐行排序内容与source.tsv全部相同。两类记录中的引擎退出码均为0，实际输出非零，未将空跑当成功。

DataX是规范文本同步及MySQL JDBC归档，Hive ADS到MySQL的发布由经过独立核对的事务发布器承担；没有把DataX描述成不存在的Hive→MySQL任务。

### 源码ZIP和本机候选

1. 重新计算 `dist/teacher-reproduction-stage2-source-20261117.zip` SHA，为 `a510ef2767a1667fe944036fb79ac0373a96ed8d9121eac2e618b411d28f378d`，与最终交付清单一致。
2. 逐一读取源码manifest中的1562个ZIP文件并与其SHA核对，再与当前工作区同名源码核对：全部一致，没有遗漏或文件漂移。
3. 重新计算候选ZIP SHA，为 `14f10b4e32d827f578457ef3d1e0a2fc799e9db8d508a2d5e467718b62a80c85`，与交付记录一致；29个候选文件的ZIP内容与candidate.json SHA全部一致。
4. 审读 `scripts/teacher_candidate.py` 后直接调用其 `check()`，返回passed=true：29个候选文件、11个外部源码入口、输入身份及模型依赖通过；Java为21.0.12.1。未执行会启动/停止服务的命令。
5. 当前running.json指定teacher-stage2 profile、候选自己的backend/backend.jar和静态frontend，JAR SHA为 `9e78432aba4fb2cae9be872aa9f3785146e9896ec36b0c82e668720fd9cebc3b`。通过Windows进程只读查询，确认存在一个实际以该候选backend.jar运行的Java进程，PID48124；不是仅凭目录有JAR就认定候选已运行。

## 最终接受范围与环境边界

本机候选可接受，源码和候选归档与已验证文件一致，现有实际进程绑定候选构建。核心闭环采用明确的离线批作业架构：网页重新同步与训练、独立HDFS/Hive/DataX执行、核对发布和页面查询可以串联，但网页每次上传不会自动重跑Hadoop。本轮Hive覆盖参考和Chicago的16031行，不是活跃81213行全部入Hive。这些事实与最终报告一致，不构成离线分析闭环失败。

候选依赖当前Windows源码路径、Java21、便携MySQL/Python、锁定ml/.venv、原始缓存和当前用户DPAPI，CHECK结果也明确 `cleanMachinePortabilityVerified=false`。其START/CHECK含本机绝对路径，不能直接宣传为任意新机器解压即用的完整离线安装包；跨机准备与独立实测仍是另一交付目标。真实Hadoop/Hive执行位于受授权隔离CI，并非本机Docker/WSL集群或多节点性能验证。

本次没有发现数仓或归档领域需要新增的阻断问题。建议总指挥在业务、模型、界面复核合并通过后，以“老师资料核心离线业务与技术闭环、本机竞赛演示候选”作为最终验收范围，保留百度AK、在线底图和跨机开箱交付的具体边界。
