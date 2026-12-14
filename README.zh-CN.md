# 美国移民法形式化研究

[English](README.md) · [交互式研究发现](https://tingrubato.github.io/lean-us-immigration/) · [法律来源与解释](docs/legal-mapping.md) · [项目状态](docs/STATUS.md) · [路线图](docs/zh-CN/ROADMAP.md)

本项目从一般及医师 EB-2 国家利益豁免（NIW）入手，用 Lean 4 验证法律模型中的逻辑推论，并记录官方文本变化。仅供研究，不提供个案法律意见，也不预测审批结果。

## 本地复现

安装 [elan](https://github.com/leanprover/elan)、Poppler（pdftotext）和 Python 3.12 或更高版本，在仓库根目录运行

```sh
python3.12 scripts/verify_all.py
```

首次由 elan 获取 Lean 4.36.0，之后可离线核验。程序检查声明与法源映射、测试、快照哈希、Lean 编译及公理依赖。另行运行 `python3.12 scripts/monitor.py` 可联网采集。

## 如何理解证明

[EB2](USImmigration/EB2.lean) 中的 minimum_without_merits 展示了满足三类列举证据却未通过实质判断的模型。可比证据另有路径。年限未知不会被记为零年。

[NIW](USImmigration/NIW.lean) 将基础分类、拟议事业、申请人推进能力、豁免利益权衡与裁量分开。即使框架条件成立，模型仍允许裁量不利。反例依赖显式假设，不能据此推断现实案件结果。

## 如何复核变更

按[来源清单](corpus/manifest.json)的编号查找 data/snapshots 中的去除网页配置的 HTML、原始 PDF/XML 和元数据。HTML 同时记录原始响应与归档文件的 SHA-256。每日自动监测仅提出复核候选。复核者须对照原文、效力、适用时间与案件范围。医师专门路径已有独立模型，完整程序规则仍待建模。

**每日监测**使用 NixOS 定时采集 USCIS 六份原文和司法部三份先例。GitHub Actions 拒绝超过或达到 24 小时的记录，并直接查询 eCFR 第 8 编 §204.5 和 §204.12。可运行 `python3.12 scripts/ecfr.py` 获取当前版本。详见[运行说明](docs/STATUS.md)和[自动建 PR 演练](https://github.com/TingRubato/lean-us-immigration/pull/1)。

## AAO 非先例裁决试点

[首批 100 份公开裁决](docs/aao.md)包括 88 份上诉裁决和 12 份动议裁决。查看[逐份比对结果](reports/aao/comparisons.csv)。运行 `python3.12 scripts/aao.py --sqlite niw.sqlite` 生成本地数据库。标注待独立复核，样本不适合估计获批率。
