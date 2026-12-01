# 第二阶段修正、复验与交付记录

任务编号20261115；实际执行2026-11-16至2026-11-17，Asia/Shanghai。起点是[总指挥独立初审](Teacher-Reproduction-Commander-Review-20261116.md)及功能、模型、数仓三份专项报告。承接现有架构与全部未提交成果，未reset、清库或覆盖旧包。本记录是本轮执行复验，不代替总指挥最终验收。

## 结果分类

| 分类 | 实质结果 |
| --- | --- |
| 已修复P2-区域道路 | 官方矩形整段包含关系、regionIds/regionId/parentId统一，前端REGION/ROAD命名空间；实际区域8→127，129→4，133不猜归属，空区域和道路自身选择正常 |
| 已修复P2-参考单位 | 9353参考观测物理长度/耗时为null，raw保留；150道路API/页面不回填km/min，Chicago确认单位继续计算；48新源版本，旧源/旧模型保留审计 |
| 已通过主体复验 | 新隔离profile53/81213、本轮真实Hive16031/11547值、DataX两类81213、45任务真实重训、独立API四网页模型及真实Chrome完整写验 |
| 已通过演示运行 | 候选新JAR+静态前端，实际CHECK/START/STOP，外网全拦截离线读展示、网页失败重试、正常重启及RUNNING中断恢复/重试 |
| 仍需外部条件 | 百度合法AK/在线底图权限、未核原始长度/CRS及NYC原生时间单位依据、跨机环境准备；不把这些写成已实调或移机开箱通过 |

## 实现及修复文件

- `scripts/teacher_data_prepare.py`、`teacher_stage2_data.py`：来源单位与官方边界关系、新版本确定性构建；两个新目录重建SHA相同，原SHA未改。
- `ReproductionAnalysis.java`：复制明确关系、未知物理量保护、版本族按logicalDatasetId/taskFamily解析、同源链接不硬编码旧id，避免_V2导致历史混快照。
- `TeacherWorkbench.vue`、`reproductionSelection.ts`：统一关系和选择类型；`App.vue`：旧逻辑URL、新版目录、同步后更新、上传结果进入对应CITY。
- `teacher_import.py`、`teacher_web_ingest.py`：新来源正常入库与审计supersede，不改原观测payload；`dev-runtime.py`：独立teacher-stage2 DPAPI/schema/account与候选静态运行模式，旧profile仍保留。
- `teacher_stage2.py`、`teacher_candidate.py`、`teacher_demo_server.py`：统一启动/停止/导入/训练/故障/恢复与候选构建、校验、同源静态代理；候选运行不依赖Vite。

没有改已应用迁移；沿用V1–V10。新增独立演示schema，先导新完整包再保留旧源，避免共享未变化来源的input SHA错配；对旧北京源还实际拟合并保留一项成功模型，然后切换版本，新旧结果身份各自独立。

## 本轮实际命令与证据

证据共同根目录：`docs/stage-reports/evidence/Teacher-Reproduction-Stage-2-20261115/`。下列均为本轮实际执行，不以第一阶段日志改名替代。

| 命令/执行 | 结果与证据 |
| --- | --- |
| 纠正包构建、独立新目录重建、源逐条检查 | 53/81213/1592，48新id；9353参考raw/核心值与3662 Chicago道路关系独立一致；`data-warehouse/correction.json`等 |
| 本轮HDFS/Hive CI43892430829 | 成功，ODS16031/DWD16031/DWS12010/ADS日1053，11547值0差异，HDFS健康/往返SHA一致；`data-warehouse/`本轮日志、run、对账和发布 |
| 本轮官方DataX TXT及JDBC | 各81213读/写，0失败，全行一致；临时job密码删除、保存脱敏配置；`data-warehouse/` |
| `teacher_stage2_models_verify.py` | 45任务重新拟合，RF/XGB共386次fit；360组四指标、5040窗口标签、315未来点通过，UCI40575去重/缺口/79完整日另验；`models/` |
| `teacher_backend_checks.py` | 149通过，0失败/错误/跳过，含8上传退出竞态；全新随机测试schema，`backend-tests-run1/` |
| `python -m pytest ml/tests scripts/tests -q --junitxml=...` | 136通过，exit0；`python-tests.json/xml` |
| 前端build/vue-tsc及test | 142通过、build退出0，6个新增有业务意义的回归；`browser/frontend-checks.json` |
| `teacher_stage2.py init/demo` | 隔离导入/旧模型保留/48版本审计/活跃53；重新清洗81213、重复提交同任务、四实际训练；`runtime/init.json`、`runtime/demo.json` |
| `teacher_stage2_api_verify.py --local-dev` | 7组独立只读PASS；150道路未知单位、369候选全局20、官方bbox关系/964道路时次、Hive60日、32组网页四指标/28未来点；`api/independent-readonly-run1/` |
| 真实Chrome read-only及complete | 12/17组PASS；含两P2、4行CSV上传质量入库、修订恢复、同步81213、地区2训练、账户权限/头像/改密、旧URL/历史/全屏/三屏宽；`browser/readonly-browser.json`、`complete-browser.json` |
| 候选START.cmd及静态Chrome | 实际candidate JAR/静态文件运行，12组只读PASS；`browser/candidate-readonly-browser.json`与候选进程绑定检查 |
| `teacher_offline_demo.mjs` | 外网请求全拦截，分析/Hive/7点与8组指标可读，0页面异常；`candidate-offline-run1/` |
| 候选代理账户API | CSRF、PUT/PATCH/DELETE、头像multipart重编码、改密/动态角色/停用/注册退出和审计8组PASS；`candidate-account-api-run1/` |
| 故障配置+浏览器点击重试 | 真正FAILED、正常配置重启后网页点击：FAILED→RUNNING→SUCCEEDED，attempt1→2，7点8指标；`runtime/failure.json`、`browser/browser-retry.json`及截图 |
| 正常停止/重启与幂等 | 主模型/Hive/任务身份不变；CHECK/START/STOP包装器实际执行；`runtime/recovery.json` |
| RUNNING时正常关停 | 实际任务RUNNING→重启FAILED/SERVER_RESTARTED→真实重试SUCCEEDED，旧主模型/Hive不变；无SQL伪造任务；`runtime/interruption.json` |

本轮失败现场也保留：init第1次是核验器重复passed关键字的TypeError，导入事务已成功，修复记录器后幂等init第2次通过；候选首次用嵌入式Python执行来源CLI时本地模块导入失败，改用声明依赖的科学venv并保留CMD错误码，重建候选后实际通过。旧失败目录留在忽略目录，`candidate-start-first-failure.json`保存摘要，不以检查文件存在代替执行成功。

## 本次截图与源码身份

`region8-road-linkage.png`显示区域8与实际127路段；`reference-unknown-length.png`显示参考长度/分钟为“—”；另有CSV入库、Hive、地区训练、账户、窄屏、大屏和retry前后图。执行者已实际查看两项P2关键截图及相关管理页面。浏览器报告绑定6个前端源码SHA，候选清单绑定29个文件与11个外部运行入口；最终交付检查再回读验证。

## 演示与材料收口

候选目录`dist/teacher-reproduction-stage2-demo-20261116/`含本次Java/前端构建，保留初次失败版本，不覆盖旧安装器。已测本机Windows、Java21、现有portable MySQL/Python、ml/.venv、源缓存和当前用户DPAPI，明确不是干净机器跨机包。离线展示使用本机已发布数据/模型/Hive；现场init/demo不自动触发远程数仓，独立批处理入口另列。

完整范围、来源许可、计算/模型四指标、技术环境、外部条件及复现命令见[最终报告](../releases/Teacher-Reproduction-Final-Report-20261115.md)。[5/10分钟演示](../guides/Teacher-Reproduction-Competition-Demo-20261115.md)、[项目介绍](../competition/Project-Introduction-20261115.md)、[中文讲解稿](../competition/Presentation-Script-20261115.md)已生成并交叉核查路径。源代码、候选与机器证据的最终SHA见本阶段source-manifest/source-delivery及delivery-checks。

## 待总指挥最终复核

1. 按其选择的实际日期/区域再验证127→8与未知参考长度，核对源/候选SHA。
2. 独立检查本轮CI43892430829、DataX角色、16031与81213覆盖差异及临时secret清理。
3. 现场机器执行候选CHECK/START/STOP，按5/10分钟脚本走查；若更换电脑，另验依赖与输入准备，不能沿用本机开箱结论。
4. 审阅竞赛表述及仍待AK/原始单位证据的具体条目，决定最终接受或发布；本对话未代替该裁定，也未执行PR合并/正式Release。
