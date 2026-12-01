# 老师资料复现总指挥最终验收

日期：2026-11-18，Asia/Shanghai。

## 验收结论

**ACCEPTED_FOR_LOCAL_DEMO：通过本机演示版最终验收。**

老师资料对应的数据清洗入库、HDFS/Hive离线分析、DataX同步归档、多维专题、地图大屏、随机森林/XGBoost训练评估、七日预测、用户与数据管理及持久恢复，已经形成有源码、真实计算与实际运行证据支持的闭环。前次独立审查的两项P2均关闭，本轮未发现新的阻断问题。不再要求重新启动一轮主体开发。

本结论是软件功能复现和当前Windows环境下可演示交付的接受，不是正式Release、生产部署认证或跨机开箱运行证明。

## 本轮总指挥实际执行

1. 阅读最终报告、第二阶段验收、演示指南和竞赛介绍，对照前次两个P2及原复现范围。
2. 初次访问5173连接被拒绝，端口核查证实服务已停止；旧running.json不能单独证明进程仍在。随后执行正式候选启动入口，数据库及模型未重置，`stage2-service-ready`成功。
3. `python scripts/teacher_stage2_delivery.py --candidate dist/teacher-reproduction-stage2-demo-20261116 --output data/private/commander-final-20261118-delivery-recheck.json`退出0、passed=true：候选29文件/11外部入口、实际JAR/profile、53数据集81213观测、新Hive60日及7点模型、前端源码身份、原库原模型保留和CI临时secret清理记录核对通过。
4. `python -m pytest ml/tests scripts/tests -q`：136通过；`npm.cmd --prefix frontend test -- --run`：142通过。Java149项及构建由本轮交付证据和工件身份核验，本次没有重新跑Java隔离测试或重新构建。
5. `teacher_stage2_models_verify.py --existing data/private/teacher-stage2/models-run1 --output data/private/commander-final-20261118-models`：45任务、360组候选指标、5040次真实标签比对、315未来点、日期与工件SHA全部通过。本次重算已有模型工件，不把它描述为本次重新训练。
6. 真实Edge 157只读浏览器运行12组检查，passed=true、errors=[]：两P2、地区/道路地图选择、小时/周末、Hive、七日模型、候选评估、数据目录、旧URL、前进后退、全屏及390px布局通过。报告/截图在`frontend/outputs/commander-final-20261118-edge/`，总指挥实际查看区域8的道路截图。

原Chrome启动在本轮环境中退出，随后采用仅替换浏览器channel的临时脚本运行Edge；临时脚本放Git忽略的frontend/outputs，不改业务源码或候选。既有Chrome交付证据仍保留，不把本轮Edge检查冒称Chrome执行。首次连接失败摘要留在`data/private/commander-final-20261118-delivery.json`，成功重核另存，未覆盖失败现场。

本次启动命令：`python scripts/teacher_stage2.py start --candidate dist/teacher-reproduction-stage2-demo-20261116 --output data/private/commander-final-20261118-start`。候选现保持运行，本轮没有入库、训练、修改账户、停止既有运行实例或更改业务代码。

## 两项P2关闭

- 区域关联：已根据官方矩形边界保留regionIds，统一API和REGION/ROAD选择语义。实际API和本轮浏览器确认127→区域8、129→4、133不猜归属；区域8显示道路127，无道路区域为空，道路自身选择正常。
- 参考长度：9353条参考规范观测未知物理长度和耗时为空，raw保留；15城150道路API不会重新推导km/min。Chicago已核实长度和速度的物理计算仍有值。新来源版本及旧源隔离已核验，不是仅隐藏前端文字。

## 专项独立复核

- [最终功能报告](Teacher-Reproduction-Final-Features-Review-20261118.md)：候选同源服务6组、41次GET核验通过；含964个Chicago里程时次及四现模型32组指标/28未来点。
- [最终数仓与交付报告](Teacher-Reproduction-Final-Warehouse-Review-20261118.md)：新run43892430829与纠正输入吻合，16031源行及11547个Hive导出值重算0差异；两类DataX输出各81213行一致；源码ZIP1562文件和候选ZIP29文件核对一致，candidate check通过并确认实际运行候选JAR。

## 交付和后续使用

采用已有[五分钟/十分钟演示指南](../guides/Teacher-Reproduction-Competition-Demo-20261115.md)、[项目介绍](../competition/Project-Introduction-20261115.md)和[讲解稿](../competition/Presentation-Script-20261115.md)进行现场排练。软件可以按“输入与质量→专题与地图→Hive结果→双模型评估与七日预测→管理与恢复”演示。

保留的明确范围：Hadoop/Hive是实际执行过的独立离线批作业，覆盖16031输入；DataX承担同步/归档而非ADS发布；主目录81213不是全部经过Hive。公开历史数据与离线地图已完成主要业务，指定百度服务实调需合法AK。候选依赖现有本机环境，换机时另验依赖和输入配置。这些不会重新打开已关闭P2或否定本机功能闭环，准确说明继续集中在最终报告，不重新加入页面常驻限制文案。

本次未创建正式Release、安装器、合并PR或覆盖现有交付包。原始数据、模型和源码改动保留。
