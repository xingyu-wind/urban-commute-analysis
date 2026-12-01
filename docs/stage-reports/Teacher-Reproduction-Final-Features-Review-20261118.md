# 老师资料复现最终功能独立复核

复核日期：2026-11-18，Asia/Shanghai。总指挥委派原功能审查代理执行。只读检查当前源码、第二阶段来源包与证据，并对总指挥启动的候选同源服务执行GET核验；没有修改业务代码、写数据库、训练或重启服务。

## 结论

两项已知P2在代码、来源新版本和既有真实浏览器证据中均已落实修复。区域道路关联不再是空字段或ID碰巧相等；未核实参考长度不再转换成km或分钟。没有发现需要重新打开这两项问题的新重要功能缺陷。

核心功能仍由实际规范观测、计算API、持久训练发布、地图/大屏和数据/账户管理构成。本报告确认功能修复，不代替总指挥对Hadoop/DataX工件、模型科学结果、来源许可和交付物身份的其余专项核验。

## P2一 区域道路联动关闭依据

- `scripts/teacher_data_prepare.py`的`chicago_region_membership`以官方区域west/east/south/north判断提供的整段端点是否全部包含；区域矩形是凸集，输入为实际起终点直线段。跨界道路不按中点、最近区域或名称猜归属；多个符合区域保留regionIds。
- 新来源实体同时保存regionIds、唯一时的regionId/parentId及方法和边界SHA；观测也带关联。`ReproductionAnalysis.java`把这些字段送入空间结果。
- `frontend/src/reproductionSelection.ts`区分REGION/ROAD命名空间，按regionIds/regionId/parentId筛选，避免道路ID与区域ID同字符串误关联。`TeacherWorkbench.vue`的区域排行、效率、柱图和地图调用同一选择方法，清除选择恢复全部道路。
- 本次直接读取活跃纠正包，三条七日道路关系为127→8、129→4、133→空；不是为了显示效果把三条都分到区域8。
- 2026-11-17的`browser/readonly-browser.json`和`browser/candidate-readonly-browser.json`均passed=true、errors=[]，明确检查区域8到127、空区域、道路命名空间和效率/地图点选。

## P2二 未确认参考物理长度关闭依据

- 当前`teacher_data_prepare.py`保留参考原始raw，规范lengthKm、congestedLengthKm、travelTimeSeconds均为空；未知CRS仍不当WGS84。
- `teacher_stage2_data.py`对参考与有关Chicago来源建立新语义版本，保留supersedes、logicalDatasetId、taskFamily，不覆写原第一阶段输入身份。NYC沿用已有纠正版本。
- 后端`physicalView`对未完成长度单位核实的参考数据额外去掉物理字段，防止旧输入重新显示；道路分钟、长度比例、耗时比因此不会从未知单位推导。Chicago有官方miles/mph依据的长度和分钟仍可计算。
- 本次独立读取`data/private/teacher-stage2/active/normalized.json`：9353条参考观测三个物理字段全部为null，raw全部保留。不是只把前端值隐藏。
- 既有第二阶段真实浏览器同时验证参考未知长度显示“—”与Chicago有效长度/时间继续有值；独立API报告逐条核验150条参考道路raw。

## 本轮只读执行与证据

开始时8080/5173未运行，本代理首次默认8080请求连接被拒绝，保留失败输出 `data/private/teacher-final-features-review-20261118/summary.json`；这属于服务未启动，不当作功能回归。随后由总指挥启动受管候选，本代理不并行启动服务。

对启动后的候选同源入口执行：

```text
ml/.venv/Scripts/python.exe scripts/teacher_stage2_api_verify.py --base http://127.0.0.1:5173 --output data/private/teacher-final-features-review-20261118-live
```

本轮实际退出0，summary.json的passed=true，6组GET核验全部通过：53活跃数据集/81213观测；150参考道路未知物理量、派生值为空和raw逐条相等；369候选历史Top20；Chicago官方边界关系与964个道路时次里程、24/48小时桶；新Hive发布与60日在线数值；四项现模型的32组指标、选模和28个未来点。旧参考源分析409也已验证。未使用`--local-dev`读取数据库凭据，全部业务验证通过候选同源GET进行。

## 审阅的交付材料与范围边界

已阅读第二阶段Acceptance、Independent-API与最终报告，核对前端选择器/事件数据、来源构建、后端物理字段和同源任务链接。报告仍明确区分离线坐标图与百度在线底图、真实公开历史与百度专有服务实调、当前Windows机器候选与干净异机运行包。上述边界没有被本轮两P2修复改写。

本代理未再执行账户写操作、上传、故障重试或完整浏览器写验；相关第二阶段证据和总指挥其他复验应分别评价，不把GET通过表述为重新执行全部业务写链路。
