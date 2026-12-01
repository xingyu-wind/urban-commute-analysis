# 老师资料复现：运行与核验

任务编号为20261115，恢复开发与最终验证发生于2026-11-16（Asia/Shanghai）。使用当前源码，不覆盖旧安装器。完整结论见 [阶段交付](../stage-reports/Teacher-Reproduction-Stage-1-Delivery-20261115.md)。

## 本机演示

1. 保留已经初始化的 `dist/ui-workbench-install-03`、`data/private/dev-launcher` 及下载缓存。需要 Java21、Node24、锁定依赖的 `ml/.venv`。数据库凭据保留在当前Windows用户的DPAPI中。
2. 双击根目录 `start-dev.bat`，构建并启动当前 Java/Vue/MySQL。已有服务运行时直接打开 [工作台](http://127.0.0.1:5173)。停止用 `stop-dev.bat`。不把集成测试指向持久开发库。
3. 默认是北京参考日级任务。交通分析查看三指标、趋势、区域排行、周末/周月专题；从数据来源选择 Chicago 区域日趋势可查看同城小时规律、实际道路图层、长度比例和Hive结果。来源日期在条件栏显示。
4. 数据管理登录管理员，点击“清洗并同步数据”。任务实际重新适配缓存、生成质量报告、核对不可变原记录后幂等入库；可查历史、区域、道路、排名、趋势等记录，填写原因后撤回/恢复原始记录。派生排名与趋势由原始输入重算，不直接编辑结果表。
5. 点击“发起预测”进入当前数据任务。选择全体或具体区域后点击训练；等待/运行/成功/失败、候选模型四指标、7日图与表均来自后台任务。Chicago地区1和UCI日流量已有实际训练结果。日流量单位是辆/日，分析小时流量单位是辆/小时。
6. 左侧“运行大屏”沿用所选同城任务；全屏进退和返回分析保留条件。账户标签支持资料、介绍、受限图片头像、密码及管理员创建/搜索/角色/停用。密码变更、角色调整和停用作用于已有会话。

## 统一入口

在项目根目录运行；`--output` 使用一个不存在的新目录，保留旧证据。

```powershell
# 服务已启动时复用，未启动时启动项目持有的便携实例。
ml/.venv/Scripts/python.exe scripts/teacher_stage1.py demo --output data/private/teacher-demo-new
# 仅重新清洗与同步，不训练。
ml/.venv/Scripts/python.exe scripts/teacher_stage1.py sync --output data/private/teacher-sync-new
# 实际错误配置失败 -> 正确配置重启 -> 重试拟合 -> 再重启查询。
ml/.venv/Scripts/python.exe scripts/teacher_stage1.py recovery --output data/private/teacher-recovery-new
```

`recovery` 会短暂重启这个项目的受管本地服务，保留MySQL数据和旧模型；应在无人操作演示页面时执行。失败现场与每次模型尝试目录保留，不伪造成功任务。

## 独立核验入口

```powershell
ml/.venv/Scripts/python.exe scripts/teacher_api_verify.py --local-dev --extra-bundle data/private/teacher-stage1-nyc-v2/normalized.json --output data/private/teacher-api-new
ml/.venv/Scripts/python.exe scripts/teacher_account_verify.py --local-dev --output data/private/teacher-account-new
ml/.venv/Scripts/python.exe scripts/teacher_backend_checks.py --output data/private/teacher-java-new
ml/.venv/Scripts/python.exe frontend/scripts/verify-reproduction-local.py --output frontend/outputs/teacher-browser-new
ml/.venv/Scripts/python.exe scripts/teacher_final_checks.py --output data/private/teacher-final-api-new.json
ml/.venv/Scripts/python.exe scripts/teacher_delivery_checks.py --output data/private/teacher-handoff-new.json
ml/.venv/Scripts/python.exe -m pytest ml/tests scripts/tests -q
npm.cmd --prefix frontend test -- --run
npm.cmd --prefix frontend run build
```

账户核验创建随机独立账号，结束后停用；不修改现有管理员密码。Java入口创建新的随机schema和单库账号，测试迁移及竞态，保留旧库，不使用持久开发库跑测试。

`teacher_delivery_checks.py`是只读收口检查：核对当前服务的目录/Hive/模型、正式证据结论、最终前端源码SHA、原始输入SHA及临时CI secret清理证明。它不会重训模型或重启服务。源码归档用 `scripts/teacher_package.py --output dist/<新的源码ZIP文件名>.zip`，只打包Git可见源码并逐文件核验SHA，拒绝覆盖已有交付ZIP。

## 数据与数仓复跑

```powershell
# 只能输出到新目录，原始缓存不覆盖。
ml/.venv/Scripts/python.exe scripts/teacher_data_prepare.py --output data/private/teacher-clean-new
ml/.venv/Scripts/python.exe scripts/teacher_data_checks.py data/private/teacher-stage1/normalized.json
ml/.venv/Scripts/python.exe scripts/teacher_models.py --output data/private/teacher-models-new --train --all
ml/.venv/Scripts/python.exe scripts/teacher_models_verify.py --root data/private/teacher-models-new --output data/private/teacher-models-new/verification.json
```

首次缓存重建需要老师白名单交通JSON、Chicago/NYC下载文件及UCI原ZIP。参考SQL提取只读三张白名单表，禁止执行整个dump。NYC V2保留原旅行时间值但不给未核实的秒单位；原来源版本和旧模型仍留存。

真实数仓入口、DataX与来源再下载见 [数据数仓实施报告](../stage-reports/Teacher-Reproduction-Data-Warehouse-20261115.md)。本次采用真实Apache Hive锁定容器的HDFS/Tez本地执行，不需要本机安装WSL或修改系统安全策略。参考规范数值通过临时加密CI secret传输，未进公开Git历史或公开artifact；12个临时secret已删除。重新发布必须校验成功CI身份、输入/工件SHA、HDFS往返、逐字段独立对账和本机数据库源身份。

百度入口为 `scripts/baidu_traffic.py --help`，AK仅从服务端环境读取。没有AK时可离线导入原始响应并验证质量/幂等入库；夹具明确为测试，不代表已完成真实百度采集。真实百度请求仍需合法账号、AK和所需服务权限。
