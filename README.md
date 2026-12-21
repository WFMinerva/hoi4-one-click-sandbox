# 开局一键爽玩 / One-Click Sandbox Start

[中文](#中文说明) · [English](#english)

## 中文说明

这是一个面向《钢铁雄心 IV》单人沙盒玩法的开局准备框架。它把大量重复的开局操作整合成仅限玩家使用的决议，方便快速配置科技、学说、装备、编制、库存和建设。

- 当前稳定基准：v3.0
- v3.0 面向 Hearts of Iron IV 1.20.*，本次对照 1.20.2.1。
- 推荐环境：全 DLC、单人游戏
- AI：不能执行本 MOD 的决议
- Steam 工坊：[3767025052](https://steamcommunity.com/sharedfiles/filedetails/?id=3767025052)

### 玩法

用单人非铁人新局，保持暂停，打开「决议 → 开局一键爽玩」。顶部有常用、科技、军事、建设、特研、内政和情报七栏。

- **马上开始**　点「快速整备 → 确认整备」。应用基础预设、创建适用设计和八套编制，发放首批库存。后勤统计在次日刷新。不会整编现役或改变国体。只要基础预设就点「一键开局」。
- **自己搭配**　从「科技」分年研究、给已激活路线加精通、补突破点。从「建设」安排交通、电网、工业和防御，从「内政」调整民意、治理占领区或选择一国互开军火市场。
- **特殊科研**　先完成项目，再挑选对应的原型奖励。原版会逐项弹出完成通知，可按回车逐张关闭。推荐项可以先逐项改选，有代价、对外影响或适用条件变化的选择请查看详情。
- **继续旧局**　先复制存档。在「单人游戏 → 载入游戏」中选副本。旧档未能证明来源的奖励保留原状，库存记录不明时需手动确认补库。已执行的操作需用操作前存档回退。

详见[操作指南](docs/baseline/README_v3.0_正式版.md)和[实机回归](docs/maintenance/测试状态与回归清单.md)。

### 安装

1. 运行 `python tools/build_release.py` 生成发布 ZIP。
2. 解压后，将 `OCS_one_click_sandbox_start_v2_0` 文件夹和同名 `.mod` 文件放入 Hearts of Iron IV 的 `mod` 目录。
3. 在 Paradox Launcher 的播放集中只启用一个副本，避免与工坊版或旧版同时加载。

### 开发与验证

```powershell
python tools/validate_mod.py
python tools/build_release.py
```

MOD 源码位于仓库根目录；启动器描述文件模板位于 `packaging/`；维护、基准和发布文档位于 `docs/`。修改前请先阅读：

- `AGENTS.md`（项目入口：任务路由、修改红线与验证/发布底线；当前状态见 `docs/maintenance/README_FIRST.md`）
- `docs/maintenance/README_FIRST.md`
- `docs/maintenance/功能与版本交接单.md`
- `docs/maintenance/技术实现与通用化边界.md`
- `docs/maintenance/测试状态与回归清单.md`

v3.0 是当前稳定基准。`PRC_OCS_` 前缀属于稳定键名，不应仅为重命名而修改。

### 许可证

除 `thumbnail.png` 外，源码、脚本、本地化文本和文档采用 [GNU GPL v3.0 only](LICENSE)。版权人为 HAPPYADONG。

`thumbnail.png` 不适用 GPL，版权归 HAPPYADONG 所有并保留全部权利。发布衍生版本前必须删除或替换该图片。完整范围见 [NOTICE.md](NOTICE.md)。

---

## English

[![Steam Workshop](https://img.shields.io/badge/Steam-Workshop-1b2838?logo=steam&logoColor=white)](https://steamcommunity.com/sharedfiles/filedetails/?id=3767025052)

A player-only sandbox for **Hearts of Iron IV**. Version 3.0 targets 1.20.x and was checked against 1.20.2.1. Use a new single-player, non-Ironman campaign. Enable only one copy in the launcher.

### Getting started

Open **Decisions → One-Click Sandbox Start** while paused. Home, Tech, Forces, Build, Projects, Govt and Intel share one panel.

- Choose **Quick start → Confirm setup** to apply the preset, create designs and seven division templates and one airborne HQ and issue the initial stock. **Standard start** applies the preset alone. Neither action converts your field army or changes your government.
- Pick individual years, add mastery to active doctrines or grant breakthrough points in **Tech**. Use **Build** to queue construction. **Govt** covers public support, occupation, laws and bilateral arms-market access.
- **Projects** separates research from prototype choices. Select a branch or all eligible projects, then review the recommendations or choose individually. The game shows a completion popup for each project. Press Enter to dismiss each one.
- Keep a separate save before irreversible changes. For an older version use **Single Player → Load Game** on a copy. Unverified project history stays protected. If stock history is unknown, resupply manually.

Build with `python tools/build_release.py`. Extract the mod directory and the matching `.mod` file to your user mod folder. See the [bilingual guide](docs/baseline/README_v3.0_正式版.md).

---

## Development

Created by **HAPPYADONG**

Steam Workshop:

https://steamcommunity.com/profiles/76561198024627348

---

## Related Projects

Other Hearts of Iron IV projects:

- Hearts of Iron IV Character Biographies
- One-Click Navy Builder

---

## Author's Note

This project started as a personal quality-of-life tool to reduce repetitive setup work during testing and sandbox campaigns.

It has gradually evolved into a more comprehensive framework for creating customized Hearts of Iron IV starting experiences.

---

## License

Except for `thumbnail.png`, the source code, scripts, localisation, and documentation are licensed under [GNU GPL v3.0 only](LICENSE), Copyright (C) 2026 HAPPYADONG.

`thumbnail.png` is excluded from the GPL license. Copyright (C) 2026 HAPPYADONG. All rights reserved. It must be removed or replaced before distributing a derivative release. See [NOTICE.md](NOTICE.md).
