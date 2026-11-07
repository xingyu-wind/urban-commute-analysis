# 城市 CSV → 统计 → 实际七日预测演示

这是本机源码开发交付，不是重新制作的 Windows 安装版。请使用项目根 `start-dev.bat`，不要打开旧 T2 安装目录。

## 启动与依赖

双击 `D:\WindXingyu\Code\urban-commute-analysis\start-dev.bat`，构建当前 Java 源码、启动专用 MySQL 库与 Vite，打开 `http://127.0.0.1:5173`。依赖 Java 21 JDK、Node.js 24、Python 3.11 模型环境，以及已存在且已初始化的 `dist/ui-workbench-install-03` 便携 MySQL。首次缺少前端依赖会安装；Maven 缺缓存需要联网。本轮不提供跨机器安装包。

模型环境使用 `ml/.venv/Scripts/python.exe`；启动前执行正式 `runtime_config()` 检查锁定依赖。需要准备时：

```powershell
py -3.11 -m venv ml/.venv
ml/.venv/Scripts/python.exe -m pip install -r ml/requirements.lock.txt -r data-pipeline/requirements.lock.txt -r contracts/requirements.lock.txt
```

启动器在既有项目 MySQL 实例上新建随机 `s3test_…` 专用持久库与单库账号；身份保存在当前 Windows 用户 DPAPI 加密的 `data/private/dev-launcher/city-db.dpapi`。重启复用该库，不导入旧预测、不迁移或清空旧 model/warehouse 库。S5 原有库名、账号、服务器 UUID 检查全部保留。开发测试则再用 S3 准备器新建另一份隔离库，不能把自动化数据库测试指向演示持久库。

本机沿用已配置演示包的 ADMIN/READER 身份。若忘记登录密码，在本机终端运行以下命令查看（请勿将输出粘贴到报告、聊天或提交到仓库）：

```powershell
dist/ui-workbench-install-03/runtime/python/python.exe dist/ui-workbench-install-03/launcher/portable.py credentials
```

通用 `.env` 手动启动模式仍保留，但城市入库/模型工作进程要求专用隔离库的 TEST_DB_* 完整身份，普通 DB_URL 不足以绕过此检查。本轮固定可重复交付入口是上述便携 MySQL + 专用库路线。单后端实例运行，不是多实例生产调度。

## 七步演示

1. 启动后进入“数据管理”，下载 A 完整样例。登录管理员。
2. 选择 CSV，点击“上传并分析”。查看前五行与字段建议，核对两项指标、城市、数据集、版本、单位、UTC、采样与采集时间策略；显式选择 CITY 并勾选确认。
3. 点击“确认映射并检查质量”，查看条数、覆盖、重复、缺失与错误。A/B 应显示 4,368 有效、零错误；问题样例应显示三条错误并禁用入库。
4. 点击“确认导入数据库”，核对新增/既有计数。点击“查看分析”，自动选择本次城市、数据集及最近七个实际有效日。统计是上传数据的样本算术均值。
5. 进入“智能预测”，点击“生成七日预测”。服务先复用正式 S7 准入，随后后台等待、训练、验证集选模、测试集评估、重新训练及独立重算发布。网页轮询状态；可以切换页面后回来。不得用旧结果冒充本次任务。
6. 成功后核对七点表、历史/预测图、数据截止日、实际耗时。展开“本次任务与上传追溯”和“模型详情”：上传 ID → 管理任务/原始 SHA → S5 批次/来源 SHA → 模型版本/发布任务。数据管理任务卡还可查看质量 JSON。
7. 上传 B 重复演示并切换两城；最后双击 `stop-dev.bat`，等待停止提示。再次启动后数据和成功预测仍在。正在训练时停止，后续启动会将未完成任务明确标为 SERVER_RESTARTED，可点击重试。

重复上传会建立新的可追溯批次，既有同值观测计为 EXISTING，不增加观测数；异值冲突整批观测回滚。相同导入集合的重复预测请求返回同一任务；同城同数据集只允许一个活动任务。失败可显式重试，新尝试使用新的工件目录。成功发布指针由原 S7 事务切换，任务失败不制造假预测。

文件若明确声明了城市名称/编号、数据集、版本、来源、单位、时区或采样粒度，必须与确认配置一致；不能用表单静默覆盖。带非空区域/道路/区县标识，或目标编号不是该城市的记录，不能作为 CITY 导入。没有这些元数据字段的最小文件仍可通过表单明确指定。

“即时采集”只用于文件未提供采集时间且用户明确确认的情况。文件已有采集时间字段时必须使用原字段，避免覆盖晚到时间而绕过正式模型同日采集门槛。

“本次任务与上传追溯”展示最近100条持久执行记录：发起、失败、重试、重启恢复和完成。重试成功后先前的失败原因仍保留于原有 security_audit 表；旧版本已经完成的历史任务不会补造审计记录。本轮不新增审计表或修改历史迁移。

## 计算与限制

模型保留原正式门槛：≥365连续UTC日，每天≥4条、覆盖四个6小时时段、同日采集；缺日不补零。候选 naive/seasonal7/随机森林/XGBoost，验证28日、测试28日，递归七日回测。仅按验证 MAE/RMSE 选模，ML 相对最佳基线改善不足1%回退基线。测试指标和每个候选的实际误差可展开查看。没有额外编造置信区间或真实准确率。

数仓仍为独立演示模块，本次上传不运行 Hadoop/Hive。区域/道路原查询和高级研究 JSON 功能保留。短历史独立预测任务、真实来源城市表单、Excel、公网部署和新安装器不在本轮交付中。

完整机器核算、实测耗时及验收路径见交付报告。固定后台训练动作有30分钟上限，不在HTTP请求中执行训练；预检、确认及小文件导入保持45秒上限。可在训练等待时讲解质量报告与两城差异。

## 自动复现

先启动固定入口，再运行：

```powershell
dist/ui-workbench-install-03/runtime/python/python.exe scripts/run_city_browser.py outputs/city-browser-new
ml/.venv/Scripts/python.exe scripts/run_city_regression.py --output outputs/city-regression-new
```

输出目录必须是新目录。浏览器脚本真实操作网页、独立核算 CSV、验证 API/表格/图数据与权限；不拦截响应。密码仅经子进程环境传递，不写证据。第二条通过 S3 准备器再建新库执行回归，旧库不删除。重启后可用第一条加参数 `restart` 验证持久结果。
