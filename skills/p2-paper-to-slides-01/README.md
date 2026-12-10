# paper-to-slides

Paper structure → page-level scientific narrative → original figure/table evidence → editable PPTX, notes and checked previews. Challenge `ppt-c7b80f0d`（其 Harbor ID 同 stage 标识）。

## 使用

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
python -B scripts/make_plan.py --input /input --output /app/work/deck_plan.json --max-slides 8
# 逐页审读真实源材料后修改计划并保留证据定位
python -B scripts/run.py --input /input --plan /app/work/deck_plan.json --output /app/output
```

具体流程、页数、母版、备注和异常策略见 [SKILL.md](SKILL.md)。默认识别真实输入 PPTX 模板；确保不以通用默认样式冒充机构版式。

## 研究主线和证据

- 一页回答一个问题或传达一个由原文支持的判断，保留原研究贡献的前提。
- 结果页有源图/表/数据定位、页码与关键引文，不用示意图冒充实验数据。
- 封面、问题、方法、结果、局限/结论在 `role` 里显式表示；文献综述按 `paper_type=review` 审查，不机械补实验。
- 讲解备注含讲述主线、过渡和可备查补充，不复述要点。
- 数字、误差范围、指标定义、图号及图注保持与源材料一致。

## 输出

可编辑 `deck_vNNN.pptx`，`deck_plan.json`，`slide_evidence_map.json`，真实 PPTX 导出的 PDF 或明确注明的 `slides_preview.pdf`，逐页 PNG，`qa_report.json`，`run_manifest.json` 和 `result.json`。

不是原生渲染的预览不伪称 PPTX 原生导出；证据回看可检查但没有方法的实质质量验证。

## 自造示例

```bash
python -B scripts/run.py --input examples/short_talk \
  --plan examples/short_talk/deck_plan.json --output /tmp/paper-talk --no-mirror
```

五页样本数据均在 `material.md` / `results.csv`，仅用于测试论文内容转换接口。

## 底层与验证

复用 `slide-generation` 的可编辑/模板/导出内核；额外运行论文主线覆盖、讲稿重复与论文页映射规则。所有代码、模板 schema 和材料索引均随包，不依赖私有路径。

实际本地执行五页示例，应检查无 fail；本机无 Office 服务时保留渲染 warn 与 partial 状态。未宣称正式案例评分。

## 本版本接口与依赖

Python 3.10+，python-pptx 1.0+、Pillow 10+、pypdf 4+，PyMuPDF 用于 PDF 预览检查。按环境允许方式安装：`python -m pip install python-pptx Pillow pypdf PyMuPDF`。本机 Office/LibreOffice 按实际状态发现，不自动安装。Windows PowerPoint 导出使用 `scripts/render_powerpoint.py`，另需 `python -m pip install pywin32`；Linux 使用已有 LibreOffice 或环境 office-renderer，不需要 pywin32。

新建汇报的模板示范页不作为论文内容；--base-deck 才表示编辑已有演示，action=keep 保持原页。可选原生表格按 CSV 源单元读取，实际数据不格式化改写。根目录 GITHUB_VERIFICATION.md 给出公开作品核验步骤。

本版本本地验证：40 项检查通过；默认宽屏及 4:3 原生模板均实际导出五页 PDF/PNG，12 类运行检查通过。示例全部为自造材料，没有正式案例成绩或基础 Agent 对照。
