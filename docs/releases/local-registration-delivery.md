# 本机注册与自设密码登录交付报告

日期：2026-11-11（Asia/Shanghai）。实施完成，提交规划对话独立验收；未推送、合并或发布。项目：`D:\WindXingyu\Code\urban-commute-analysis`。

## 1. 完成范围

已完成网页登录/注册切换、三字段注册、注册后带入用户名、自设密码登录、退出与重新登录、刷新保持有效会话、后端重启后账号保留。新账号可上传、确认、入库和发起真实预测。已经挂载的预测组件会响应身份变化，并丢弃退出后迟到的旧身份响应。

保留下载样例、城市上传向导、高级研究 JSON 路径和任务列表。已完成代码、测试、说明和本地版本保存。需求范围内无未完成事项；独立验收尚待规划对话裁定。本轮没有重做安装包或交付公网账号管理系统。

开始时工作区干净；检查项目及祖先目录，未发现适用 AGENTS.md。未清空或覆盖任何已有数据库、账号或预测。

## 2. 权限策略与开关

`COMMUTE_DEMO_REGISTRATION_ENABLED` → `commute.demo-registration.enabled`，后端默认 `false`，不根据来源地址自动开启。

根 `start-dev.bat` → `scripts/start-dev.ps1` 在读取 `.env` 后，如果没有显式值就设为 `true`；便携 MySQL 路线 `scripts/dev-runtime.py` 也显式传递该开关，保留环境中的 `false`。最终实际通过根启动器启动，接口确认 `enabled=true`；端口8080和5173都只监听127.0.0.1。

服务器固定插入现有 ADMIN 权限，页面明确说明可上传和预测，不提供角色选择。关闭时隐藏注册按钮、说明不可用，后端返回403 / REGISTRATION_DISABLED。私有 `.env` 或进程设置 `COMMUTE_DEMO_REGISTRATION_ENABLED=false` 后正常停止并重启即可关闭；已有账号继续可用。

## 3. 修改文件、接口与数据

| 文件 | 改动 |
|---|---|
| `backend/src/main/java/com/urbancommute/security/DemoRegistration.java` | 规则、简单限流、BCrypt12、账号与审计事务、数据库唯一约束重名处理 |
| 同目录 `AuthController.java` | GET `/api/v1/auth/registration`；POST `/api/v1/auth/register` |
| 同目录 `SecurityConfig.java` | 只增加上述两个精确方法/路径，继续使用会话、CSRF和默认拒绝策略 |
| 同目录 `UserProvisioning.java` | 保留只插入机制，并显式验证BCrypt字节上限，不重写旧哈希 |
| `backend/src/main/resources/application.yaml` | 默认关闭的显式开关 |
| `frontend/src/components/OperationsPanel.vue` | 注册表单、中文反馈、密码清理、提交禁用及身份变化通知 |
| `frontend/src/components/ForecastTask.vue` | 登录/退出身份同步与旧响应丢弃 |
| `scripts/start-dev.ps1`、`scripts/dev-runtime.py` | 本机路线开启开关，保留回环监听和受控停止 |
| `contracts/openapi.yaml`、`contracts/validate_contract.py` | 注册契约及精确接口盘点 |
| `scripts/verify_registration.py`、`scripts/run_registration_acceptance.py`、`frontend/scripts/verify-registration.mjs` | 新建隔离MySQL库、真实HTTP、真实浏览器与模型验收 |
| `frontend/tests/OperationsPanel.test.ts`、`frontend/tests/ForecastTask.test.ts` | 表单及身份同步测试 |
| README、`.env.example`、本机账号/城市闭环/路由权限说明 | 首次注册、以后登录、开关及权限说明 |

数据库无迁移、无新增表，复用 `app_user` 和 `security_audit`。用户名继续采用现有 ASCII 主键大小写敏感策略，3–64位字母、数字、下划线、短横线。密码沿用至少16位（UTF-16单元）的规则，并限制最多72位及UTF-8最多72字节；前后端一致，中文和表情字节边界已测。旧账号登录不新增长度限制。只保存哈希，不持久化密码、Cookie或CSRF token到报告或localStorage。

注册JSON只接受 username/password/confirmPassword，最多2048字节，拒绝额外字段、重复键、尾随JSON及类型错误。请求沿用CSRF；全局每分钟最多60次尝试，同一会话至少间隔1秒，重启重置。

## 4. 新账号真实上传与预测

最终验收使用全新隔离MySQL库，测试账号有明确测试标识，随机密码仅保存在进程内存和子进程环境，不输出凭据。没有使用请求Mock，也没有把预置管理员的成功替代新账号验证。

真实浏览器完成11步：注册 → 自动带入用户名 → 自设密码登录 → 已挂载预测组件即时识别ADMIN → 刷新仍登录 → 上传原创合成样例变体 → 表单确认和入库 → 查看分析并进入预测 → 实际训练和查看七点结果 → 退出拒绝保护操作 → 重新登录及服务重启后再次登录。

入库实际新增4,368条，既有0条、拒绝0条。真实训练与发布成功，模型为 random_forest，产生7个预测点、8条模型/目标评估记录。发布任务 `e7ff035a93a2f1eeeb4697525b4c4818`；图表、结果表和服务端发布均可查看。仅说明工程合成数据闭环，不推断真实交通准确率。

## 5. 重启与鉴权回归

63项注册专项检查全部通过：成功与哈希、实际登录、错误密码、重名、大小写、并发唯一约束、用户名3/64边界、非法/空输入、密码字符及字节边界、权限额外字段、畸形/重复/尾随JSON、缺少/错误CSRF、关闭开关、请求上限、重复提交、审计与账号数量一致，以及真实数据库约束故障下账号事务回滚。

原管理员/只读/匿名权限、退出失效、会话轮换、旧CSRF失效、空闲会话到期、默认拒绝未知路由、高级研究上传/确认/执行/重试等回归通过。原S8安全回归共495条HTTP验收记录，另有真实浏览器桌面和390像素窄屏验收。

隔离后端重启后，新账号可用同一自设密码登录，刚生成的预测发布未变，旧bootstrap管理员仍可登录。随后使用项目受控停止器停止演示服务，再经根启动器启动，原两城统计和预测完整响应与停止前完全相等，旧管理员与只读账号实际登录及退出均通过。

旧测试调整原因：`/auth/register`已成为显式路由，原“未知注册路径404”负例改用`/auth/future-register`继续验证404，并新增注册默认关闭和错误方法负例；未删除负例。旧浏览器选择器调整为“登录账号”。契约仍严格检查完整路径集合，并增加注册方法检查。

## 6. 命令、结果与证据

以下命令在项目根运行。隔离套件需要受控开发实例的已授权MySQL运行中；会新建随机专用库和单库账号，不复用演示库。

```powershell
.\backend\mvnw.cmd -f backend/pom.xml -B -ntp -o package -DskipTests
.\ml\.venv\Scripts\python.exe scripts/run_registration_acceptance.py data/private/registration-validation/run5
.\ml\.venv\Scripts\python.exe scripts/run_registration_acceptance.py data/private/registration-validation/security3 security
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run build
.\ml\.venv\Scripts\python.exe contracts/validate_contract.py
```

验收目录已存在，复跑时必须换新的输出目录，以保留旧证据。注册套件内部执行隔离环境下的 Maven `test`：118项通过。前端103项通过，build包含vue-tsc类型检查；构建通过，仅保留原有体积提示。OpenAPI及既有24个正例、16个负例、63个文档例子通过。

证据根目录：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation`。以下均为本地文件，不提交数据库、原始测试工件和日志：

- 汇总：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\acceptance-summary.json`
- 后端测试：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\backend-verify.log`（文件沿用早期驱动命名，最终实际命令是test）
- 注册检查：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\http-results.json`
- 浏览器步骤及日志：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\browser-results.json`、同目录 `browser.log`
- 浏览器截图：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\registration-narrow.png`、同目录 `registered.png`、`new-account-prediction.png`
- 实际预测响应：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\actual-prediction.json`
- 隔离后端启动/重启/关闭模式日志：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\run5\checks\java-0.log`、同目录 `java-2.log`、`java-3.log`
- 原有安全回归：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\security3\checks\summary.json`、同目录 `http.json`、`java.log`、`browser.log`、`browser\summary.json`
- 前端测试/构建：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\frontend-test-final.log`、同目录 `frontend-build-final.log`
- 契约：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\contract-final.log`
- 原演示重启比对与旧账号检查：`D:\WindXingyu\Code\urban-commute-analysis\data\private\registration-validation\demo-restart-results.json`、同目录 `demo-before-restart.json`、`demo-after-restart.json`
- 当前演示运行日志：`D:\WindXingyu\Code\urban-commute-analysis\dist\ui-workbench-install-03\state\dev-backend.log`、同目录 `dev-frontend.log`

早期失败证据保留于run1–run3、security1–security2：分别为测试驱动的bootstrap注入时机、PyMySQL格式参数、浏览器未选择新城市、契约路径盘点和旧未知路由断言。均已修正并完整重跑；最终依据run5与security3，不将早期中止当作通过。

## 7. 版本保存与最终服务状态

分支 `codex/local-demo-registration`，从原 `codex/windows-v1-desktop` 继续。交付提交号由最终回复提供，本报告与实现一起提交。开始时无用户修改；提交后预期工作区干净，本地忽略的运行库、日志和证据保留。未推送、未合并、未发布。

所有隔离验收Java、Vite和浏览器进程已停止；主开发演示服务最终保持运行，入口 `http://127.0.0.1:5173`，后端 `127.0.0.1:8080`。主服务两次停止均通过 `scripts/start-dev.ps1 -Stop`（根stop-dev.bat所用的受控停止器），没有按端口强杀数据库。后续停止请双击根 `stop-dev.bat`。

## 8. 最短用户操作

打开网页 → 数据管理 → 注册 → 自设账号、密码及确认密码 → 注册成功后输入该密码登录 → 上传CSV并确认入库 → 查看分析 → 智能预测 → 生成七日预测。以后直接用该账号密码登录，无需终端查看随机管理员凭据。

完整使用与关闭说明：`docs/guides/local-registration.md`。

## 9. 限制与独立验收判断

本次是本机竞赛源码路线的显式管理员注册模式，其他部署默认关闭；没有重新构建旧安装包。仍为20分钟空闲会话，服务重启后需重新登录，没有持久自动登录、邮箱、验证码、找回密码和完整账户管理。限流是单进程内存实现，不适用于多实例公网部署。

隔离测试数据库和测试工件刻意保留，没有清空当前演示或旧数据库；测试随机密码不持久化，因此不提供测试账号凭据。规划对话可以按页面重新注册自己的验收账号。没有需要用户先处理的功能阻塞；是否独立验收通过由规划对话判断。
