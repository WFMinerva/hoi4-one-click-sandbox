# 一键开局维护入口

> **本文是当前状态（版本、发布状态、Manifest、分支概况）的唯一人类可读权威入口**，表述带核实日期；分支、提交、标签等机器可查询事实以 Git 本身为权威。根 `AGENTS.md` 为薄入口（任务路由、修改红线与验证/发布底线）。
> 2026-12-21 核对。当前长期分支为 main。

## 当前版本状态

- 正式版本：**v3.0**，适用 1.20.*，实测 1.20.2.1。见[操作指南](../baseline/README_v3.0_正式版.md)和[验证范围](测试状态与回归清单.md)。
- 2026-12-21 发布完成。[标签及正式包](https://github.com/WFMinerva/hoi4-one-click-sandbox/releases/tag/v3.0)对应提交 `0309184`。正式 ZIP 的 SHA-256 为 `0f5ae8a6ae064d4d55d6a676a39cbac94336258509ae5fc0ace183fa1f5920f2`。两次 [Linux 构建](https://github.com/WFMinerva/hoi4-one-click-sandbox/actions/runs/50763270341)、Windows 本机重建和 GitHub 回下载一致。
- [Steam 工坊原物品 3767025052](https://steamcommunity.com/sharedfiles/filedetails/?id=3767025052) 于北京时间 16:49:27 返回上传成功，Manifest `811106857529395231`。标题沿用固定名称，简介与[更新说明](https://steamcommunity.com/sharedfiles/filedetails/changelog/3767025052)已核。SteamCMD 16:50 两次下载校验均为 OK，40 个内容文件与正式 ZIP 同目录逐字节一致。首轮下载成功后另报详情刷新失败，复查时未再报错。此记录不代表玩家本机已更新。
- 上一正式版为 v2.9。
- 历史稳定基准：**v2.8**（Steam 工坊物品 `3767025052`，Manifest `6381266305931940230`；情报机构、特殊科研、MIO 与装备奖励补全）；更早基准与版本演进见 `docs/maintenance/功能与版本交接单.md`。
- 历史记录：v2.9 正式包 SHA-256 `c0c1f4319944c98ffc2f658dc9c0024499ed4b83f1dff63401279a58951477e7`（34 文件）；标签 `v2.9` 指向 `1304b3f` 并已推送；Steam 工坊物品 `3767025052` 已上传并更新简介（Manifest `3014636165754564201`，2026-08-23 22:44 日志 `Upload finished ... : OK`）。工作线 HEAD 随维护前移，以 `origin/main` 实测为准，本文不登记必然过期的当前 HEAD 值。
- v2.9 历史实机状态：v2.9-test1 有完整归档；最终核能路径已实机点验——暂停状态执行大型设施即可建民用核反应堆，随后完成核能特殊科研，首都为民用堆 1、普通核堆 0；`error.log`、`text.log` 均为 0 字节。test6 其余统一清单未逐项补录。该次核能小修按当时维护者指示免除 K3。
- 分支整合历史（2026-09-05 记录）：长期分支策略已由机主拍板——`main` 为唯一长期工作分支，正式版本由 Git 标签固定；标签 `v2.9` 指向提交 `1304b3f`，该提交现可从 main 到达。大型或高风险任务使用短期任务分支，验收后合回 main；不维持第二条永久开发线。本次迁移以 `bd6b7cf` 为快进基准：main 自 `7cafc81` 经 `--ff-only` 快进，带入的 69 个提交包含已正式发布的 v2.8、v2.9 MOD 全部内容，无合并提交，不引入未发布游戏内容。此后 main HEAD 以 `origin/main` 实测为准，本文不登记必然过期的 HEAD 值。旧开发分支 `agent/cross-machine-governance` 已停止作为日常工作线，暂时保留、本轮不删除，三台机器全部迁移并完成至少一次正常维护后再议去留。正式标签按发版门禁创建，自 v2.4 起 GitHub Release 挂正式包 ZIP 附件（ASCII 文件名 + 中文显示名）便于维护取用；唯一下载入口仍以 Steam 工坊为准。

v2.7 在 v2.6 稳定基准之上，新增一键骷髅师决议（复用成熟被动经验方案，无需训练/演习状态、持续7天可刷新、暂停不生效）、开发占领区决议与补给站建设加速决议，并为特殊科研「选择原型奖励」各选项补齐具体数值与取舍说明（`custom_effect_tooltip` 双语键）。

标签注意事项：旧 `v2.0` 标签误落在源码导入之前，不能作为MOD源码使用；真正的v2.0源码基准为提交 `9593154`，补充标签为 `v2.0-source-baseline`。`v2.1`标签内游戏内容正确，但旧构建器会误装v2.0基准文档。v2.6 官方附件来自单位机混合换行工作区，统一换行后内容与标签一致，但不能字节级复现；当前规范化审计重建 SHA-256 为 `9b4cc601ca9c82e59541665a076f16c972dab9c18d6871677f4887e2df1e7467`。今后标签必须在构建器、基准文档和源码全部定稿后创建。

## 建议阅读顺序

1. `docs/maintenance/维护与重构标准流程.md`：动手前的强制流程（三级流程+三扇门+K3 复检）。
2. 根目录 `AGENTS.md`：薄入口——自然语言任务路由、修改红线与验证/发布底线。
3. `docs/maintenance/功能与版本交接单.md`：功能边界与版本演进。
4. `docs/maintenance/技术实现与通用化边界.md`：脚本架构、作用域与踩坑记录。
5. `docs/maintenance/测试状态与回归清单.md`：实机结论与待扩展样本。
6. `docs/DEVELOPMENT.md`：构建、验证、发布与工坊上传。

## 维护纪律

- v3.0为当前稳定基准，后续不得退回旧版本继续开发。
- `PRC_OCS_`前缀是稳定键名，不做批量重命名。
- 通用玩家决议必须保留AI守卫；PRC增强层同时覆盖 `tag = PRC` 与 `original_tag = PRC`。
- 工业建设限当前国家拥有且控制的州。占领区基建单独处理受控非自有州。同一作用域只允许一个 `limit`。
- 不修改原版国策、国家历史与事件链。
- `dist/`只由 `tools/build_release.py`生成。

## 快速验证

```powershell
python tools/generate_universal_mio_effect.py --check --no-vanilla
python tools/generate_panel.py --check
python tools/generate_projects.py --check
python tools/generate_selftest_effects.py --check
python tools/validate_mod.py
python -m unittest discover -s tools -p "test_*.py"
python tools/build_release.py
```

以上是离线快速检查。维护机还要按 [开发与发布流程](../DEVELOPMENT.md) 对照游戏原版、运行 CWTools 和实机回归。

核对当前正式包哈希可运行以下命令。

```powershell
Get-FileHash -Algorithm SHA256 dist\开局一键爽玩_v3.0_正式版.zip
```
