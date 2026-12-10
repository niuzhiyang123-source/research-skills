# graphical-abstract

A source-bound four-panel Graphical Abstract with a real category bar panel, editable vector/text SVG, PDF, PNG, row/column provenance and versioning. Task `graphical-abstract-7030fff2`.

## 调用

```bash
python -B scripts/run.py --input /input --plan /app/work/schematic_plan.json --output /app/output --work /app/work
```

**运行前依据当前论文/实验材料编写源审核的四角色计划**，不要以候选提要代替正式内容。字段规范：[abstract.schema.json](templates/abstract.schema.json)；全流程：[SKILL.md](SKILL.md)。

## 交付

`figures/fig1.svg|pdf|png`、`schematic_plan.json`、`figure_map.json`、`qa_report.json`、`run_manifest.json`、`result.json`，并同写 `/app/outputs`。SVG 中面板/文字/数据值有稳定 ID，源计划修改后可确定性重绘。

## 真实数据编码

结果面板 `data.rows` 是含表头、从 1 开始的 CSV 逻辑记录行号（含表头），`category_field/value_field` 是显式源列。读取原表后以原始字符串标注数值，以实际值计算柱高。QA 再将每个渲染单元源行/列独立读回核对，不用元数据替代图形。

分类条形图负责数值比较，不自动计算统计量或显著性。无真实数据时使用有源的定性结果，拒绝手工造数；复杂数值图可由 `scientific-data-figure` 真实源表流程支持。

## 自造示例

`examples/study_summary/` 将研究问题、基线/含温度项的方法、RMSE 9.8 和 8.4 的比较、单切分限制组织为单页摘要。

```bash
python -B scripts/run.py --input examples/study_summary --plan examples/study_summary/schematic_plan.json --output /tmp/abstract-demo --no-mirror
```

本机已真实导出并检查 PNG：7 类别检查通过。所有数据与结论仅为调用测试，不是正式赛题结果或生物/统计发现。

## 维护扩展

采用共享 `scientific-schematic` 的输入、合同、字体、来自源地图与导出内核；另加 `abstract_render.py`（四段版式与实际数值绘图）、`abstract_rules.py`（角色与逐值核对）。换输入无需改代码；仅当新增视觉通道时修改 renderer 并同步 schema 与检查，不以设计说明代替真实画法。

## 环境、示例与限制

Python 3.10+、matplotlib 3.8+、numpy 1.24+、Pillow 10+、pypdf 4+；先调用 scripts/doctor.py。缺依赖时可在环境允许下运行 `python -m pip install matplotlib numpy Pillow pypdf`。字体按当前环境发现并验证，缺字或导出失败不生成空白占位图。

`examples/qualitative_mechanism/` 展示无数值时的有源定性结论和可编辑激活关系；`study_summary` 展示原 CSV 单元、方法路线和同源数值图。均为自造示例，不是正式答案或成绩证据。

内置版式适合宽幅单页摘要；复杂空间分区、专用图元及规定的其他构图可由 Agent 使用原生 SVG 实现，保留来源映射。公开核验见 [GITHUB_VERIFICATION.md](GITHUB_VERIFICATION.md)。
