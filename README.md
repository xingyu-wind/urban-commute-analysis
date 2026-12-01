# 城市通勤数据分析及智能预测系统

查看城市交通的日趋势、区域通行效率和道路状态，比较工作日与周末、早晚高峰与平峰，并通过随机森林和 XGBoost 生成七日预测。数据管理提供清洗、质量检查、记录检索、修订和任务追踪。

## Windows 安装

1. 在 [v1.1.0 下载页](https://github.com/xingyu-wind/urban-commute-analysis/releases/tag/v1.1.0) 获取 `UrbanCommute-Setup-1.1.0.exe`。
2. 在 Windows 10 2004 及以上或 Windows 11 的 x64 电脑运行安装程序，建议预留 8 GB 空间。
3. 打开桌面的「城市通勤分析 1.1」。首次启动会展开内置运行时、初始化本机数据库并导入演示数据。
4. 如需同步数据、训练模型或管理账号，从桌面应用菜单「帮助 → 本机演示账号」查看当前 Windows 用户的随机账号。

1.1 版将数据保存在 `%LOCALAPPDATA%\UrbanCommute\DesktopData-v1.1`。重新安装时沿用该目录中的数据库和账户。卸载前可通过「帮助 → 打开用户数据目录」定位数据。

## 运行演示

- **交通分析**：查看日趋势、区域排行和道路空间图，选择日期和数据源切换专题。
- **智能预测**：选择有连续日历史的数据集，登录管理员后发起训练。页面展示候选模型的 MSE、RMSE、MAE、R² 和七日结果。
- **运行大屏**：从左侧导航进入，可全屏展示当前数据和预测。
- **数据管理**：查看导入质量、分页检索记录，并维护本机账号。

安装包内置独立生成的演示数据。竞赛验证使用的参考数据、公开数据、HDFS/Hive 批处理和 DataX 运行记录见[项目验收报告](docs/stage-reports/Teacher-Reproduction-Commander-Final-Acceptance-20261118.md)及[最终交付报告](docs/releases/Teacher-Reproduction-Final-Report-20261115.md)。

## 源码运行

项目使用 Spring Boot、Vue、ECharts、MySQL 与 Python。源码开发入口为 `start-dev.bat`，停止入口为 `stop-dev.bat`。详细依赖和启动步骤见[前端开发说明](frontend/README.md)和[竞赛演示指南](docs/guides/Teacher-Reproduction-Competition-Demo-20261115.md)。

- [项目介绍](docs/competition/Project-Introduction-20261115.md)
- [演示讲解稿](docs/competition/Presentation-Script-20261115.md)
- [数仓执行说明](bigdata/README.md)
