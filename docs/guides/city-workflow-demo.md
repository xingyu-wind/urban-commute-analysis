# 本机手工演示：最短操作

当前保存的是源码开发版，不是新安装器。需要本机现有 Java 21 JDK、Node.js 24、`ml/.venv` Python 3.11 模型环境，以及已初始化的 `dist/ui-workbench-install-03` 便携 MySQL。请保留该运行包和 `data/private/dev-launcher`；Git 中不含运行时、数据库、凭据或模型权重。本机依赖已通过启动核验，首次换机不能只复制源码就当安装版使用。

1. 双击 [start-dev.bat](D:/WindXingyu/Code/urban-commute-analysis/start-dev.bat)，等到 **READY**，访问 [当前源码入口](http://127.0.0.1:5173)。启动器显示当前项目源码路径及 `city-workflow-v1`，使用项目根后端 JAR 和 Vite；不要打开旧 T2 安装目录。重复点击已运行入口只会打开当前实例；改过后端源码时先停止再启动。
2. 进入“数据管理”，登录本机 ADMIN。在页面下载 A 完整样例，或选择 `D:/WindXingyu/Code/urban-commute-analysis/frontend/public/demo/alpha-synthetic.csv`。本地目录还有 B、问题样例及模板，见下表。
3. 点“上传并分析”。核对预览和字段建议、城市/数据集、版本、两个指标的单位、UTC、采样及采集时间；显式确认 **CITY** 并勾选确认。点“确认映射并检查质量”，A 应为 **4,368 有效、0错误**；再点“确认导入数据库”。普通路径不填写审查 JSON。
4. 点“查看分析”，核对本次城市、数据集和实际日期窗口；再进“智能预测”，点“生成七日预测”。这是实际后台训练与重算发布。已有成功发布会在任务运行时继续显示，必须等**本次任务成功**再介绍新结果。既有实测训练和重算约18–31秒，前置检查、排队和机器负载另计。
5. 展开“本次任务与上传追溯”和“模型详情”：查看本次上传/批次、截止时间、模型、真实验证/测试误差及审计记录。B 重复同一路径，切换两城观察规律差异；问题样例只展示检查与拒绝，不导入。
6. 双击 [stop-dev.bat](D:/WindXingyu/Code/urban-commute-analysis/stop-dev.bat)，等“Development services stopped”。重新启动后，已入库数据和成功预测仍可查询。不要删除数据目录来制造“首次演示”。

| 文件（全部原创 synthetic_test） | 用途 / 预期 |
|---|---|
| `alpha-synthetic.csv` | A 城：4,368条/1,092日，工作日较拥堵 |
| `beta-synthetic.csv` | B 城：4,368条/1,092日，周末较拥堵，验证隔离 |
| `problem-synthetic.csv` | 13条：9有效、1重复、3错误（含1缺失），整份拒绝入库 |
| `template.csv` | 4条字段模板；单独使用不满足365日预测门槛 |

样例绝对目录：`D:/WindXingyu/Code/urban-commute-analysis/frontend/public/demo`。文件已满足2MiB/20,000行限制，文件名为英文。

本机专用库已有验收时的 A/B 数据与预测。重复上传显示“新增0、既有4368”是正常去重，并不等于没有导入；仍有本次上传记录和批次。成功导入后发起新的预测任务，会实际计算，不能把先前成功发布说成本次现场生成。样例截止为2026-10-19 UTC，七日预测是相对该文件截止，不是当前实时交通预测。

## 登录凭据：仅由用户在本机查看

本机沿用已配置运行包的 ADMIN / READER 随机凭据，没有在文档中记录密码。**以下是查看命令，本次保存没有执行它或输出密码**。在本机 PowerShell 中自行运行：

```powershell
Set-Location -LiteralPath 'D:/WindXingyu/Code/urban-commute-analysis'
& '.\dist\ui-workbench-install-03\runtime\python\python.exe' '.\dist\ui-workbench-install-03\launcher\portable.py' credentials
```

命令使用当前 Windows 用户的 DPAPI 解密本机记录，只在该终端显示；不要复制其输出到聊天、截图或 Git。ADMIN 用于上传/训练，READER 只能查看。分析和已发布预测查询无需登录。

## 核对当前保存身份

本次闭环源码提交：`8e25ddd0df254ed920db5356e813d26f393a2e56`；最终文档提交用 `git rev-parse HEAD` 查询，三个提交范围见[保存与归属说明](../releases/city-workflow-save.md)。启动后的 `data/private/dev-launcher/running.json` 含源码绝对路径和后端 JAR SHA；它是私有运行状态，不纳入提交。

本轮仅启动、只读查询并正常停止，未增加上传、模型训练、算法、界面设计或安装器。详细数据边界和复现命令见[原演示说明](city-workflow.md)。
