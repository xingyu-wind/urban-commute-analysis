# 供规划与验收对话使用的前端样板报告

日期：2026-11-12（Asia/Shanghai）。项目：`D:/WindXingyu/Code/urban-commute-analysis`。

本轮交付两个可在当前源码中直接运行的总览首页，保留原首页与全部原业务入口。尚未选定最终方向，未推广其他页面。截图、接口响应和浏览器断言均位于本报告的同名证据目录。提交号由本轮最终答复及 `git log -1` 提供，本报告随该提交保存。

## 1. Skill 与来源

- Anthropic 原始 [frontend-design](https://github.com/anthropics/skills/tree/2c5958ecac7cee2b583967a2c4981d0f4a75c579/skills/frontend-design)，固定提交 `2c5958ecac7cee2b583967a2c4981d0f4a75c579`。实际路径：`D:/WindXingyu/Code/urban-commute-analysis/.agents/skills/frontend-design/SKILL.md`；保留原 LICENSE.txt，SOURCE.json 记录来源。
- 已搜索项目、用户 Codex/Agents/Claude 常见技能目录，没有发现可复用版本。先读取远端 SKILL 和本机安装器脚本，再用本机 skill-installer 的 `--repo anthropics/skills --path skills/frontend-design --ref 2c5958ecac7cee2b583967a2c4981d0f4a75c579 --dest .agents/skills` 安装；未运行上游安装脚本。
- 使用的 skill-installer 为本机内置版本，路径 `C:/Users/WindXingyu/.codex/skills/.system/skill-installer/SKILL.md`，未声明单独版本号，未修改。实际安装脚本在其 `scripts/install-skill-from-github.py`，已阅读及核对 github_utils.py。
- 实际参考 frontend-design 的主题驱动布局、先写规范再实现、结构服务于信息语义、原生语言文案及截图自审。没有套用营销式字体、巨型标题或动效。UI UX Pro Max 未安装、未使用；未使用 Sites、外部托管或联网视觉资源。

## 2. A/B 区别与选择建议

| 比较 | A 专业交通分析台 | B 城市研究与洞察工作台 |
|---|---|---|
| 导航与操作 | 188px 深蓝左导航；独立白色条件栏 | 白色顶导航；条件融入主版面 |
| 数据布局 | 横向指标整条；下方主趋势与来源账本 | 左侧纵向指标、中间宽幅趋势、右侧来源侧注 |
| 视觉语言 | 深蓝、石墨、细边框，紧凑且操作导向 | 低饱和蓝绿、中性浅底、较宽留白，阅读导向 |
| 适合场景 | 多次切换城市与日期、日常操作演示 | 评委按城市—窗口—趋势—来源的顺序听取讲解 |

竞赛讲解场景可优先考虑 B，因为统计、历史变化与来源自然分成三段阅读区。若最终演示重点是连续操作和数据管理闭环，可优先 A。两者指标、来源、功能能力一致，保留给用户选择；本轮未指定默认推广方向。

## 3. 可直接打开的地址与重启

- [方向 A，同一固定比较窗口](http://127.0.0.1:5173/?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19#preview-a)
- [方向 B，同一固定比较窗口](http://127.0.0.1:5173/?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19#preview-b)
- [原版首页](http://127.0.0.1:5173/#overview)。原页面顶栏增加“首页设计 A/B”；样板内也提供方向切换和返回原版。

路由兼容现有 hash：仅 `#preview-a`、`#preview-b` 由新增根组件接管，其他 hash 完整交给原 App。A/B 切换保留同一个组件与查询状态；查询条件写入 URL，便于分享相同条件。

服务停止后，在项目根目录执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
```

待就绪后再打开上面的地址。受控入口会构建当前 backend 源码并启动当前 Vite。现有演示实例仅使用 `dist/ui-workbench-install-03` 的已配置 MySQL/runtime/持久数据，没有把该包内旧前端或旧 JAR 当成果。不要重新灌库；若配置不可用，依照启动入口报错处理。

本轮复用了原先已运行的服务，没有新启服务、没有终止任何原进程。最终仍保持运行：Vite 5173/PID 34072，Java 8080/PID 28180，受控启动器 PID 18236（PID 仅为本次记录）。正常停止：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1 -Stop
```

停止入口会停止该受控实例的前端、后端与 MySQL，保留数据；也可在原启动终端 Ctrl+C。不要按端口批量杀进程。

## 4. 实际浏览器截图

所有比较截图：原创合成ALPHA城 / `demo-alpha`，数据集 `demo-alpha-v1`，`synthetic_test`，UTC `[2026-10-12, 2026-10-19)`；来源为当前 Java API 通过 Vite 同源代理返回的 MySQL 城市统计。浏览器为本机 Chrome `157.0.8103.52`，Playwright 独立无头会话。桌面图片为实际指定视口截图，附加 `-full.png` 为同视口的完整页面，窄屏图片为390×844视口下的完整长页；没有裁局部、拼图或修饰截图。

| 方向 | 视口 | 截图绝对路径 |
|---|---|---|
| A | 1920×1080 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/a-1920x1080.png` |
| A | 1366×768 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/a-1366x768.png` |
| A | 390×844 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/a-390x844.png` |
| B | 1920×1080 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/b-1920x1080.png` |
| B | 1366×768 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/b-1366x768.png` |
| B | 390×844 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-AB-20261112/b-390x844.png` |

同目录包含桌面完整页面截图（四张），`a-empty.png`、`b-empty.png`、`a-series-error.png`、`b-series-error.png`、`a-network-error.png`、`a-loading.png`。空状态使用真实 API 的2030-01-01至2030-01-02窗口；错误截图为真实浏览器网络故障/传输中断；加载截图为暂缓真实请求后继续发往原服务，没有替换成功响应内容。

已用图片查看工具实际检查两方向1920/1366及窄屏，并修正外置 scoped 样式的开发路径问题、桌面纵向密度、首屏方向切换位置和原生日期分段输入的焦点框。1366视口允许自然纵向滚动以查看完整账本说明与底部入口，主趋势完整可见，左/顶导航始终有业务入口；窄屏按顺序排列，逐日表局部横向滚动。

## 5. 规范与代码清单

- `docs/design/overview-ab-spec.md`：设计推演、自审、两个方向的色彩/字体/数字/字号/栅格/间距/容器/表单/图表/状态/焦点规范及推广顺序。
- `frontend/src/preview/OverviewPreview.vue`：两个方向共用的真实内容、ECharts option 和组件内 scoped CSS；A/B 通过布局规则产生实质差别。没有向全局 CSS 新增规则。
- `frontend/src/preview/useOverview.ts`：共用只读查询、目录/数据集关联、recentWindow默认日期、URL同步、并发版本保护、错误与空状态。直接复用现有 getCities/getAvailability/getTraffic、运行时契约校验和 recentWindow，不复制统计算法。
- `frontend/src/PreviewRoot.vue`、`frontend/src/main.ts`：兼容原 hash 路由的独立预览入口。
- `frontend/src/App.vue`：仅新增预览链接，原逻辑未改。
- `frontend/tests/OverviewPreview.test.ts`：新增7项查询状态回归。
- `frontend/scripts/verify-overview-preview.mjs`：真实浏览器只读验收与截图，可在服务就绪后从frontend运行 `node scripts/verify-overview-preview.mjs`；可用第二参数指定其他证据目录。
- `.agents/skills/frontend-design/{SKILL.md,LICENSE.txt,SOURCE.json}`、本报告及同名证据目录。

## 6. API、数据范围与对账

只读 API：

```text
GET /api/v1/cities
GET /api/v1/traffic/availability?cityId=demo-alpha
GET /api/v1/traffic/summary?cityId=demo-alpha&datasetId=demo-alpha-v1&from=2026-10-12T00:00:00Z&to=2026-10-19T00:00:00Z
GET /api/v1/traffic/series?cityId=demo-alpha&datasetId=demo-alpha-v1&from=2026-10-12T00:00:00Z&to=2026-10-19T00:00:00Z&granularity=day
```

同目录 `api-cities.json`、`api-availability.json`、`api-summary.json`、`api-series.json` 保存本次实读响应。预览仅查询summary/series；区域/道路情况读取availability，不把城市指标冒充区域指标。预测入口仅显示已发布可用性和截止，不自动读取训练状态或发起训练。

| 指标 | 实际 summary | A | B |
|---|---:|---:|---:|
| 平均速度 km/h | 46.922857 | 46.92 | 46.92 |
| 拥堵指数 /10 | 4.519286 | 4.52 | 4.52 |
| 观测数 /条 | 28 | 28 | 28 |
| 数据截止 UTC | 2026-10-18T18:04:00Z | 2026-10-18 18:04 | 2026-10-18 18:04 |

七个实际日期桶，七个有观测日，逐日速度范围44.50–52.41 km/h，由series日均值计算。整个城市数据集共4368条，覆盖2023-10-23 00:30至2026-10-18 18:04 UTC；这不是当前窗口条数。区域/道路观测均为0，无占位地图；预测元数据截止2026-10-19T00:00:00Z（不含），没有暗示为系统今天之后的预测。

空窗口响应保留真实0条、速度/拥堵null，页面显示“—”和紧凑说明，不绘制旧图。查询失败（目录/series）清空旧统计与趋势，重试恢复。单独一个series失败也不保留summary成功数值。日期无效或超过后端现有366天限制在筛选附近解释。生产成功读取没有Mock或硬编码示例指标；单元测试中的契约fixture仅用于隔离状态测试。

## 7. 验证结果与边界

- `npm.cmd run type-check`：通过；最终 `npm.cmd run build` 再次包含type-check。
- `npm.cmd run build`：通过。Vite仍提示主chunk大于500kB（约746kB，gzip约255kB）；没有在本轮做分包或框架迁移。
- `npm.cmd test`：12个测试文件、110项通过（既有103项 + 新增7项）。新测试覆盖方向切换保持查询、迟到响应不能覆盖新窗口、series单点失败撤下旧数据、元数据失败、空目录、366天范围提示。
- 真实浏览器脚本退出0：A/B直达与切换、城市及关联数据集、日期/刷新、API对账、SVG图表、ResizeObserver、六种视口组合、两方向真实空窗口、两方向series传输中断与重试、浏览器断网/恢复、加载时清旧结果、Tab到达五个主要筛选控件且焦点可见、原五个业务路由可达。
- 六种组合的 document.scrollWidth 等于视口宽度；图表SVG宽度与容器差小于2px。无整页横向溢出。文本采用深色对浅色，图例/单位可见，速度与拥堵另有实虚线/点形区分；未声称完成正式WCAG审计。
- `browser-verification.json` 保存viewport、断言、全部API响应状态、请求方法审计、浏览器版本、源码SHA-256。`passed=true`、`newErrors=[]`、`writes=[]`。预期故障时的ERR_INTERNET_DISCONNECTED/传输中断单独记录；原页面已有favicon.ico 404与匿名auth/me 401另记为existingResourceErrors，不冒称所有控制台输出为零。
- 原overview/traffic/prediction/management/screen均打开并核对标题；登录与注册入口可见。未注册新账号、未尝试真实登录、未上传、未入库、未训练、未迁移/破坏性数据库测试。现有功能的写入闭环本轮没有重跑，保持源码和测试边界。

## 8. 版本与工作区

开始分支 `codex/local-demo-registration`，基线 `d355d72`，初始 `git status --short` 为空。未发现项目、祖先或相关源码目录下适用的AGENTS.md。沿用当前checkout，无worktree切换，无遗失其他任务修改。完成后仅本地提交本报告所列文件；最终提交号见交付回复及 `git log -1`。不推送、不合并、不创建Release或安装器。

## 9. 原功能及已知问题

- 训练、入库、鉴权、数据库迁移、发布和受控启动逻辑均未修改；原Vue/TypeScript/ECharts栈不变。所有新增样式局限于预览组件，不修改原数据管理、注册、预测样式。
- 预览进入原业务页后，原App继续使用自己的城市默认选择和最近窗口。本轮未改变原页面的上下文行为；若在预览选了BETA再进旧页面，应检查旧页条件。下一轮统一城市/数据集/日期跨页上下文应排在推广初期。
- 实际城市各只有一个数据集，真实浏览器核对了可选择状态和切换城市后的数据集关联，不能宣称已在真实多数据集环境做完整切换验收；既有App多数据集测试仍通过。
- 原数据管理长表单、步骤/历史任务堆叠、错误提示远离操作位置：已阅读现有实现，本轮记录而未改。
- `alpha-synthetic (1).csv`重复下载命名被拒绝：按用户提供的已知问题登记，本轮未上传复现、未放宽前后端规则。后续需要联合校验文件名规则并增加针对性回归。
- 预测已有折叠详情，但长模型编号、摘要、表格、审计与主图的层级仍可改；需保留截止日语义。原全屏大屏需独立规范，不直接套首页。
- 本轮提供的是首页设计比较，未验收全站视觉，也未替用户选最终方向。

## 10. 选择方向后的实施顺序

1. 确认方向与截图反馈；固化tokens、导航、共享上下文和加载/错误/空状态，再处理全局CSS边界。
2. 推广总览与交通分析，保持CITY/REGION/ROAD分离、原查询与UTC规则；真实空间数据存在时再安排空间视图。
3. 数据管理分步呈现：选文件→映射复核→质量报告→确认入库；错误就近、历史任务分区；独立评审重复下载文件名规则。
4. 预测主图、模型比较和真实训练状态；长版本/哈希/审计默认折叠；不伪造进度、不将数据截止解释成今天。
5. 登录/注册一致性和技术详情复用，保持权限说明；独立全屏大屏规范与适配。
6. 全闭环与三类视口回归完成后再进入打包/发布议题。完整样式及交互细则见 `docs/design/overview-ab-spec.md`。
