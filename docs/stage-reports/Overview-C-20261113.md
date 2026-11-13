# C 首页样板交付报告

日期：2026-11-13（Asia/Shanghai）。项目：`D:/WindXingyu/Code/urban-commute-analysis`。

本轮在 `ffc5d325eeb9111075e72fbbbc2f0878a9ae6f90` 基础上新增 C，不把 A/B 当作已通过视觉选型。A/B 实现、提交、截图均保留；不推广全站、不替换原业务首页、不修改后端。

## 直接预览与服务

[C 方案：ALPHA，同一七日窗口](http://127.0.0.1:5173/?city=demo-alpha&dataset=demo-alpha-v1&from=2026-10-12&to=2026-10-19#preview-c)

原版、A、B 的 hash 入口不变。C 左侧“设计预览”提供次要切换工具，不占主分析区；原首页仍保留原有 A/B 入口，本轮没有替换其入口。

开始时5173/8080未运行。执行 `scripts/start-dev.ps1 -Check` 后，用受控入口启动：构建当前Java源码（跳过后端测试），复用项目原有MySQL持久数据与runtime，启动当前Vite源码。没有灌库或业务写请求；正常启动的Flyway检查显示已有7个迁移均通过校验，数据库已是版本7，无迁移执行。

最终服务保持运行：启动器PID 17748，Java 8080/PID 20612，Vite 5173/PID 43956。项目根目录重启/停止：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1 -Stop
```

## 设计推演与相对 A/B 的变化

先重新阅读已安装的 `.agents/skills/frontend-design/SKILL.md`，再写 `docs/design/overview-c-plan.md`，没有重新安装或添加其他Skill。原始Anthropic来源提交仍为 `2c5958ecac7cee2b583967a2c4981d0f4a75c579`。实际采用主题驱动、语义结构、克制文案、截图后自审与迭代。

| 规划反馈 | C 实际实现 |
|---|---|
| A/B 更像模板布局重排 | 使用一块城市通勤剖面作为主分析面：真实日均速度、拥堵、星期与周末沿同一日期对齐，不增加地图占位或均质卡片 |
| 1920 小字偏多 | 城市名38px；速度60px、拥堵52px、观测42px。主要控件15px、观察摘要16px、轴14px、日值15px；元数据13px，仅在底部及展开区 |
| 七点占大图却缺少层次 | 改为上下对齐的速度折线+拥堵柱，七日都直接标值；UTC周六/周日着色；独立零起点轴，不依赖双轴图例解码 |
| 技术账本占整列 | 删除右侧元数据列。完整数据集ID、全量时间范围、区域/道路覆盖、免责声明、逐日表进入底部详情 |
| 城市与阅读顺序不清楚 | 城市API名称直接作为页面主标题，随后是日期/刷新、三项指标、七日剖面、观测描述、后续操作 |
| 筛选和切换抢视觉 | 日期与刷新直接可见，城市/数据集通过可展开选择器操作，长ID默认不占主区；A/B/C切换仅位于侧栏辅助区 |

保留浅色侧栏与主区，以蓝绿表达速度、棕色表达拥堵；没有沿用A的深蓝侧栏或B的编辑式三列。指标组按权重排布且限制总宽1060px，无三块铺满屏幕的等大卡片。来源合成标记清楚，长免责声明只在详情中出现。

## 截图与视觉自审

实际浏览器：本机 Chrome `157.0.8103.52`，Playwright隔离会话。所有主截图为原创合成ALPHA城 / `demo-alpha-v1` / `synthetic_test`，UTC `[2026-10-12, 2026-10-19)`。同源API通过Vite代理读取当前Java后端，没有Mock成功响应或修饰截图。

| 视口 | 截图绝对路径 |
|---|---|
| 1920×1080 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-C-20261113/c-1920x1080.png` |
| 1366×768 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-C-20261113/c-1366x768.png` |
| 390×844，完整长页 | `D:/WindXingyu/Code/urban-commute-analysis/docs/stage-reports/evidence/Overview-C-20261113/c-390x844.png` |

同目录有两个桌面完整长页 `c-1920x1080-full.png`、`c-1366x768-full.png`，窄屏实际滚动到右端的 `c-390x844-scrolled.png`，以及 `c-request-error.png`。窄屏图表局部宽650px、滚动容器330px；已实际滚动320px并截图，整页宽度仍390px，有明确滑动提示。

首轮截图后没有直接交付，实际迭代了：

1. 周末底色首轮只在下图出现，定位为折线同类目markArea边界坍缩；增加无观测数据的日历注释载体，正确绘制两张图的周末整列背景。没有添加第三个业务指标或虚构数据。最终SVG中四个周末区块（两日×两图）经过浏览器断言。
2. 恢复日期旁可见的“结束日不含”，避免紧凑表单隐藏关键语义。
3. 窄屏补充横向滑动提示，并实际滚动至10/17、10/18；较长窗口标题使用“通勤观测剖面”，不把任意窗口称为七日。

最终检查五个视觉问题：

- 主次：城市名最大标题，速度与拥堵是主要数值，技术元数据离开主区。
- 投影阅读：主说明14–16px，值和轴直接标注。1366下观察摘要16px、控件15px，未为了首屏缩成11px。未声称实际使用投影仪验收。
- 模板感：用“同日期的速度线/拥堵柱/日历周末”表达交通分析，未使用通用图标卡片、装饰口号和元数据侧栏。最终视觉是否采用仍交用户评审。
- 来源优先级：仅顶端清晰标记，底部一行摘要，长说明展开；不占分析列。
- 去掉品牌：仍能从速度km/h、拥堵0–10、逐日/周末和可核实的最高日观察识别交通数据分析内容。

1920主图底部约839px，1366约683px；主要指标与完整图形在首屏。1366的底部观测说明到约758px，后续操作需自然向下滚动，侧栏已有相同业务入口。留白用于拆分两种量纲；没有通过截断纵轴放大变化。速度轴0–60（遇更高真实速度按10向上扩展），拥堵完整0–10。

## 数据、观察摘要与对账

复用原 `useOverview.ts`、getCities/getAvailability/getTraffic、recentWindow、契约校验、失败清旧结果和竞争保护，没有复制另一套查询算法。C仅增加series的展示与确定性描述。

```text
GET /api/v1/cities
GET /api/v1/traffic/availability?cityId=demo-alpha
GET /api/v1/traffic/summary?cityId=demo-alpha&datasetId=demo-alpha-v1&from=2026-10-12T00:00:00Z&to=2026-10-19T00:00:00Z
GET /api/v1/traffic/series?cityId=demo-alpha&datasetId=demo-alpha-v1&from=2026-10-12T00:00:00Z&to=2026-10-19T00:00:00Z&granularity=day
```

真实本次summary/series保存为同目录 `api-summary.json`、`api-series.json`。

| 项目 | API | C |
|---|---|---|
| 平均速度 | 46.922857 km/h | 46.92 km/h |
| 拥堵指数 | 4.519286 | 4.52 / 10 |
| 有效观测 | 28条 | 28条，7/7日有观测 |
| 最高日均速度 | 2026-10-18，52.41 km/h | 10/18，52.41 km/h |
| 最高速度日对应拥堵 | 3.1475 | 3.15 / 10 |
| 窗口数据截止 | 2026-10-18T18:04:00Z | 底部显示UTC时间 |

观察文案由series计算，不硬编码10/18或52.41，不称AI分析、不推断原因。并列最高列出日期；无观测不生成结论；null不当作0。周末按getUTCDay，10/17周六、10/18周日；不推断节假日。预测入口说明仍为数据截止2026-10-19 UTC（不含），不暗示系统今天之后的实时预测。

## 验证结果

- 最终 `npm.cmd run build`（含vue-tsc类型检查）通过。Vite主chunk约767.61kB/gzip261.46kB，仍有>500kB警告，本轮未修改打包或部署。
- 最终 `npm.cmd test`：13文件、115项通过，既有110项保持，新加5项覆盖UTC周末、极值与同日拥堵对应、并列、空值、零起点与独立完整量表。
- `node scripts/verify-overview-c.mjs` 真实浏览器退出0。验证三视口、API指标与计算观察、日值/星期、两图周末底色、城市/数据集真实切换、日期/刷新、真实空窗口、series传输失败清除旧结果与重试、详情和逐日表、日期键盘焦点。
- 页面scrollWidth分别1920/1366/390，无整页横向溢出，ECharts SVG与容器宽度一致，resize正常。
- A/B仍能加载实际指标与图；原overview/traffic/screen实际图表可见、prediction预测表可见、management登录/注册入口可见。无C样式覆盖原页面，A/B文件未修改。
- `browser-verification.json` 为 `passed=true`、`newErrors=[]`、`writes=[]`；保存布局/字体/源码SHA-256与窄屏滚动量。既有favicon404、匿名auth/me401和故意传输失败单独记录，不冒称控制台所有输出为零。
- 未执行注册、登录、上传、入库、训练或数据库测试。原业务写入闭环本轮未重跑；沿用原页面选择上下文，预览到旧业务页后筛选仍按旧页面行为，尚未全站统一。

## 修改清单、版本与范围

- 新增 `frontend/src/preview/OverviewC.vue`：C独立页面及隔离样式。
- 新增 `frontend/src/preview/commuteProfile.ts`：UTC日历、真实观察描述、上下图配置。
- 修改 `frontend/src/PreviewRoot.vue`：仅追加 `#preview-c` 路由，A/B和原App分支不变。
- 新增 `frontend/tests/commuteProfile.test.ts`、`frontend/scripts/verify-overview-c.mjs`。
- 新增 `docs/design/overview-c-plan.md`、本报告与 `docs/stage-reports/evidence/Overview-C-20261113/`。

当前分支 `codex/local-demo-registration`，本轮开始工作区干净，未发现适用AGENTS.md。保留原提交 `ffc5d32`，C另外提交；本轮提交号见最终交付回复及 `git log -1`。未推送、不发布、未决定推广C。所有后端、原App业务、A/B实现、共享数据读取、全局CSS、依赖和启动脚本均未修改。
