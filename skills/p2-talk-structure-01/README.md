# talk-structure

Purpose, audience and timing → page narrative and evidence → non-redundant notes → source-backed Q&A → editable scientific deck. Challenge `challenge-20870c35`。

## 调用

组织结果可独立于 PPTX 预览先执行：

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
# 依实际任务/论文完成后写 talk_plan.json
python -B scripts/domain_rules.py --input /input --plan /app/work/talk_plan.json --output /app/output
```

同一计划生成可编辑 deck：

```bash
python -B scripts/run.py --input /input --plan /app/work/talk_plan.json --output /app/output --work /app/work
```

未指定模板时自动发现输入 PPTX；修改已有 deck 使用原生母版、`--base-deck` 和递增版本号，保存逐页 diff。详见 [SKILL.md](SKILL.md)。

## 四类组织产物

- `talk_structure.json`：目标/听众、页序、主张与备注。
- `content_selection.json`：哪些源材料上页、保留/舍弃的理由。
- `timing_plan.json`：每页秒数、问答预算与实际总时长；自动检查不超预算。
- `qa_cards.json`：问题、短回答、精确来源、支持页与未知边界。

此外有 `deck_vNNN.pptx`、`slide_evidence_map.json`、`qa_report.json`、`revision_diff.json` 与合同完整 `result.json`。问答不是生成没有证据的“专业回答”，未知实施细节必须由真实材料或待补条件支撑。

## 自造示例

`examples/short_talk/` 提供 5 页方法讨论：30+40+45+60+50 秒讲述，75 秒问答，共 300 秒。三张问答卡在真实源材料中有显著性、外部效度与细节缺口。

```bash
python -B scripts/domain_rules.py --input examples/short_talk --plan examples/short_talk/talk_plan.json --output /tmp/talk-plan
python -B scripts/run.py --input examples/short_talk --plan examples/short_talk/talk_plan.json --output /tmp/talk --no-mirror
```

本机已运行：组织审核 3 项通过，完整 deck 的 9 检查通过，原生 Office 不可用导致导出项 warn；备用预览不冒充原生渲染。

## 实现与边界

复用本项目 paper-to-slides 的源解析、原生 master/layout、实际 PDF/字体/几何检查及版本记录内核，新增受众、时间和问答预演模块。脚本能验证结构/引文，但不能代替实际论文审读、真实时间排练与原生 Office 视觉检查。

本版本沿用已验证的 Python 渲染、模板和来源组件，无 .ps1；Linux 不需 pywin32。time_budget_includes_qa 控制预算是否含问答，transition_seconds 单独记录，计时是计划不是实测排练。公开核验见 GITHUB_VERIFICATION.md。安装依赖可按环境使用 `python -m pip install python-pptx Pillow pypdf PyMuPDF`；Windows PowerPoint 分支另需 pywin32。
