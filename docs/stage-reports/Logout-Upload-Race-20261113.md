# 退出登录与并发上传 500 修复验收报告

## 范围和初始状态

本轮只诊断、修复退出与管理写请求并发时的身份竞态。没有改动视觉、前端、模型科学逻辑、入库含义、注册权限或发布逻辑，没有迁移数据库、清库、重置账号、推送、合并、部署或打包安装器。

初始分支 `codex/local-demo-registration`，HEAD `bc63a1abedc8bfbf5e4762dd97b349ea35ffd052`，工作区干净；核对项目及父目录，没有适用的 AGENTS.md。未使用设计 Skill。本报告与代码在同一本地提交，提交号以最终交付及 `git log -1` 为准。

## 根因与复现

原记录：`outputs/product-rollout/full-02/checks/java.log`，requestId `5feab807-0376-4ff6-99e0-b6cbc440ef2a`。该日志只有异常类型，不能单凭它确认具体约束。本轮在全新随机隔离 schema、真实 Tomcat HTTP 会话、MySQL 8.4 和真实 Python 解析上，用锁存器三次稳定复现同一 500。测试探针只控制时序和观察真实 SQL 异常，不替代解析、鉴权、事务或成功响应。

固定时序：ADMIN A 登录 → 上传进入 Operations 且已写入私有原始文件 → 在 inspect 调用前阻塞该上传线程 → 同一会话完成退出，`/auth/me` 已为401 → 释放上传，让真实 Python 解析和数据库写入继续。

每次都观察到：上传开始时 `req.getRemoteUser()` 为 A；退出后，同一个上传请求的动态读取变成 null。Spring Security 的会话 SecurityContext 被并发退出清空，原代码在耗时处理之后重新从该可变上下文读取操作者。

| 位置（修复前行号） | 真实异常 | 事务状态 |
|---|---|---|
| Operations.java:69–70，INSERT managed_import | MySQL 1048 / SQLState 23000，`Column 'created_by' cannot be null` | 事务内，随后回滚 |
| Operations.java:76 → Audit.java:13，失败审计 | MySQL 1048 / SQLState 23000，`Column 'actor' cannot be null` | 原事务外 |

第二次异常掩盖了第一次，落入原全局异常处理成为500。V6 的 `managed_import.created_by NOT NULL` 和 `security_audit.actor NOT NULL` 正确阻止了空操作者，约束不应放宽。不是上传文件名或 CSV 内容造成的错误；上传解析在该 HTTP 线程等待 Python 子进程，未将 servlet 请求交给后台异步任务。原先事务原子性和失败文件清理仍有效，基线三次都没有提交导入记录、成功审计或孤立文件，但失败审计也缺失。

## 修复及并发行为

新增 `ManagementActorFilter`，明确放在 Spring Security `AuthorizationFilter` 之后，且不注册为额外的全局 Servlet Filter。原有限路由、ADMIN角色、CSRF、默认拒绝规则全部保留。对管理 POST 请求一次性取得 Authentication 引用、验证身份及ADMIN角色，将用户名复制为服务端请求属性中的不可变记录。业务服务只使用此记录，不从请求头、表单或后续会话读取操作者，也不以匿名身份执行管理操作。

| 请求状态 | 行为 |
|---|---|
| 退出前完成上传 | 原结果和审计不受退出影响 |
| 已通过路由鉴权并保存有效管理员身份、进入执行的请求 | 可以正常完成，以最初管理员写业务及审计；退出不表示取消 |
| 路由鉴权后、保存身份前身份已经消失 | 401，未进入业务；专门单元测试覆盖此边界 |
| 退出后的新管理请求 | 必须重新登录，未登录401；无效CSRF也继续按原规则拒绝 |
| READER | 403，无业务写入和私有文件 |
| 退出后以 B 重新登录，A 的旧请求尚未完成 | 旧请求仍归属 A，新请求归属 B |
| 已受理请求遇到解析拒绝 | 真实422和原操作者失败审计，清除本次文件，不伪装成功 |
| 成功审计因约束失败 | 元数据与成功审计共同回滚，503 UPLOAD_FAILED，原操作者失败审计和文件清理 |

同样修正字段确认、入库/重试、预测预检查后提交/重试中对身份的重复读取，避免同源竞态。预测后台任务继续从已提交数据库记录取得 `operated_by`，没有改变其调度或模型逻辑。超限上传的拒绝审计优先使用该请求身份快照；未受理请求的安全拒绝仍可记录 anonymous，管理成功不允许匿名。

没有全局吞异常、将500任意映射成200/401、禁用审计、降低数据库约束或改变退出的会话失效含义。`Audit.record` 与全局异常映射保持原状。

身份快照仅用于当前已授权操作的归属，不复制/恢复 SecurityContext，不重新创建登录会话，也不延长退出后的授权。伪造 X-Actor 请求头不能影响快照；集成测试实际发送该头，仍核对为真实登录用户。

## 实际验证

基线 `outputs/logout-race/baseline/`：相同正确行为断言连续三次失败，均实际返回500；保留每次时序、requestId、SQLState、MySQL错误码、应用栈、数据库与文件数量。修复后使用相同锁存时序，未改成退出完成后才发送上传。

最终 `outputs/logout-race/final/`：全部149项后端单元/集成测试通过，0失败、0错误、0跳过，包含原读取/API/权限默认拒绝/数据库故障测试，新增8次并发集成测试执行及3项身份入口单元测试。并发集成测试输出10份HTTP结果证据：

| 场景 | 实际结果与额外核对 |
|---|---|
| 处理中退出，重复3次 | 200；动态身份仍实际变为null，但数据库created_by和成功审计actor均为 A；文件内容与输入逐字节一致 |
| 上传完成后退出 | 200，原数据和审计保留 |
| 旧请求跨退出/重新登录B | 旧200/A、新200/B |
| 退出后、READER上传 | 分别401/403，未进入上传服务，元数据/文件数量不增加 |
| 处理中退出且真实解析失败 | 422 ADAPTER_REJECTED，A的失败审计，本次元数据/目录均不保留 |
| 处理中退出且成功审计被真实数据库约束拒绝 | MySQL3819，事务内失败，503 UPLOAD_FAILED，元数据回滚，A的失败审计，本次目录清除 |

最终独立核对：6份保留上传文件与6条已提交导入记录一一对应，每条只有对应原操作者的UPLOAD SUCCESS审计；固定存储名均为input.csv，没有worker临时文件，multipart临时目录为空，临时故障约束已移除。

首轮修复验证 `fixed-01` 中并发正常路径已通过，但审计故障测试给全表添加禁止UPLOAD SUCCESS的约束，碰到此前测试成功记录，约束创建即失败。这是测试故障注入范围错误。随后将故障约束限定到当前新上传UUID，没有删除记录或削弱预期；`fixed-02`全部149项通过。新增最终跨文件/审计一致性核对后，又在新库完整执行 `final`，全部通过。各尝试及schema均保留，不以首轮失败结果宣称验收通过。

新源码Java编译与可执行JAR构建通过。OpenAPI3.1及Schema检查通过，24个合法fixture、16个拒绝fixture、63个外部示例通过；只补充并发行为说明，没有改变接口结构。

另行验证未配置RACE_PRIVATE_ROOT时专项测试按环境条件跳过，不尝试连接默认数据库；该运行仅用于验证测试隔离入口，不计入149项实际执行结果。完整149项运行设置了专用环境，0跳过。

安全回归 `outputs/logout-race/security/`：495条真实HTTP检查及Chromium验收通过，覆盖匿名、READER、CSRF、默认拒绝、危险文件名、超限、MIME/内容拒绝、不可变确认、失败重试、数据库/文件系统及既有研究导入。未授权探针前后managed_import、managed_job、traffic_observation、warehouse_current、prediction_current计数均为0，私有目录及multipart文件均为0；安全拒绝审计照常保留。Chromium页面错误为0，ADMIN在1440px和390px完成研究导入，READER无上传控件且真实上传403。

完整浏览器回归 `outputs/logout-race/product/`：最终passed=true，pageErrors=[]，使用当前源码前端和新构建JAR，没有模拟成功API。实际完成 `alpha-synthetic (1).csv` 上传→字段确认→质量报告→4368行入库→查看分析；中文文件名重复导入明确显示新增0、已有4368；ALPHA与BETA各4368条观测。ALPHA七日窗口2026-10-12至2026-10-19（右开）CSV与API均为28条，速度46.922857 km/h、拥堵指数4.519286，与页面一致。跨页上下文、过期响应、历史失败与当前上传分离、质量拒绝、危险文件名/过大/错误类型/错误内容、就近网络错误、高级研究JSON路径、注册登录退出、匿名/READER权限、交通分析/预测/大屏入口及1920/1366/390布局全部通过既有浏览器脚本。

由本轮导入数据明确发起真实预测，训练/评估/发布SUCCEEDED，页面及API显示7日结果，modelName=random_forest，jobId=60e9de262aa32744f764957e900dd724，dataCutoff=2026-10-19T00:00:00Z；没有自动训练或改算法。隔离闭环最终保留7份合法暂存文件、临时multipart文件0，全部专属Java/Vite已停止。对账、预测响应及浏览器步骤均归档，截图原始输出位于 `outputs/logout-race/product/acceptance/checks/browser/`，本轮未做视觉改造。

## 修改清单

- `backend/src/main/java/com/urbancommute/security/ManagementActorFilter.java`：授权后的不可变身份入口、失效身份拒绝。
- `SecurityConfig.java`：只接入上述Filter，原鉴权/退出规则保留。
- `Operations.java`：上传、确认、执行及审计统一使用请求操作者。
- `CityForecasts.java`：预检查后的提交及重试统一使用请求操作者。
- `backend/src/main/java/com/urbancommute/web/ApiExceptionHandler.java`：仅超限上传拒绝审计的身份获取。
- `backend/src/test/java/com/urbancommute/LogoutUploadRaceIntegrationTest.java`、`security/ManagementActorFilterTest.java`：时序、身份、事务、文件与权限回归。
- `scripts/run_logout_upload_regression.py`：受控实例身份校验、独占启动协调、新隔离库/专属账号、新私有目录，复用原验收流程。
- `contracts/openapi.yaml`、`docs/guides/c-workbench.md`及本报告：并发契约、操作与复现说明。

无数据库迁移；真实业务表的非空及其他约束不变。故障CHECK仅存在于隔离测试库，finally移除。原始文件始终用服务端UUID目录及固定名，不引入用户文件名路径。

## 证据、复现和数据影响

仓库绝对根目录：`D:/WindXingyu/Code/urban-commute-analysis`。

持久证据目录：`docs/stage-reports/evidence/Logout-Upload-Race-20261113/`；原完整输出：`outputs/logout-race/`。证据包含原问题日志摘录、基线三次失败、最终逐请求结果/SQL异常、最终数据库审计/文件核对、各schema身份、测试/构建/契约日志及后续安全和完整浏览器回归结果。manifest记录文件字节和SHA-256。没有密码、Cookie、CSRF token、私有原始样本、HAR或浏览器trace。

归档文本统一LF并去除行末空白，原始未整理输出保留在outputs目录；manifest基于归档字节，源码哈希也按LF规范化计算，JAR哈希按原二进制计算。

```powershell
ml\.venv\Scripts\python.exe scripts/run_logout_upload_regression.py --output outputs/logout-race-repeat --test '*'
backend\mvnw.cmd -f backend/pom.xml -B -ntp -o -DskipTests package
ml\.venv\Scripts\python.exe scripts/run_logout_upload_regression.py --output outputs/logout-security-repeat --suite security
ml\.venv\Scripts\python.exe scripts/run_logout_upload_regression.py --output outputs/logout-product-repeat --suite product
```

输出目录须不存在，需已有受控运行时配置及项目Python环境。脚本只借用现有受控启动器管理MySQL及读取本机秘密，不运行旧安装包内的Java/前端；测试服务和浏览器均使用本轮源码新构建JAR/当前前端源码。新schema/账号及私有合成文件保留供追溯，不自动删除；没有向正式演示实例注入故障，也没有清空已有数据库、账号或预测。

最终状态：各轮测试初始MySQL均未运行，由脚本持有并启动本机已配置的受控MySQL，测试结束正常shutdown并关闭自有Job。没有终止未知进程。最终核对8080、5173、54521、65181、50322、50323均无监听；本轮测试Java/Vite/Python处理已结束，演示服务没有被启动或停止，和开始时状态一致。数据保留在原数据库及新隔离schema/私有目录，不删除测试数据。若重跑，上述命令会自行启动并停止其持有的测试服务；若复用已运行的已配置MySQL，则不会停止它。

本问题已在受控时序下复现并修复，所列自动测试及实际浏览器闭环均完成。没有用“页面打开”代替闭环。并发锁存测试专门覆盖上传；确认/入库/预测使用同一身份入口并完成正常真实闭环，未分别为每个端点注入退出竞态。不声称覆盖断电/进程崩溃导致的跨数据库/文件资源恢复；没有重跑无关重型集群、安装器或科学算法全量测试。本轮没有剩余未完成的上传竞态修复项；建议独立验收直接在新的输出目录重跑专项脚本并检查逐请求证据。
