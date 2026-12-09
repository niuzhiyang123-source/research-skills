# scientific-schematic

Source-bound scientific diagrams: turn real materials into a structured entity–relation plan, render a genuinely editable SVG, export PDF/PNG, and audit the evidence mapping before delivery. Challenge `challenge-98e5a474`.

## 快速使用

```bash
python -B scripts/doctor.py --input /input --output /app/output
python -B scripts/build_plan.py --input /input --output /app/work/schematic_plan.json --require-sources
# 按实际来源审核并修订 plan 中的实体、关系、分组、引文，确认 status=agent_reviewed
python -B scripts/run.py --stage auto --plan /app/work/schematic_plan.json \
  --input /input --work /app/work --output /app/output
```

接口与图式意义详见 [SKILL.md](SKILL.md)，完整字段详见 [JSON Schema](templates/plan.schema.json)。[空白计划](templates/empty_plan.json)只是待填模板，不能直接渲染。

## 解决的问题

| 失败形态 | 此 Skill 的约束 |
| --- | --- |
| 抑制画成箭头，上游下游颠倒 | `activation` 用箭头、`inhibition` 用 T 端；每条关系有证据 |
| 包含关系画成并列流程 | `groups.members` 绘制真实分区边界 |
| 图出现材料没有的基因/数值/时间 | 实体标签和关系引文直接回到真实文件，不能精确回看则警告 |
| 输出只有位图，文字不可编辑 | SVG 保留 `<text>`；实体、文字、箭头具有稳定语义 `gid` |
| 图美但证据不可复核 | 源计划、逐元素坐标、原始引文、源文件 SHA-256 一起交付 |
| 只有 SVG 声称可编辑，预览没更新 | 源 JSON 重绘保证 SVG/PDF/PNG 来自同一版内容 |

## 示例与复现

下列三个案例均为**自造示例**，不代表任何正式赛题、真实通路或实验结论。仓库只保留输入与源计划；输出由实际命令运行生成。

| 示例 | 演示的能力 |
| --- | --- |
| `source_bound_workflow` | 阶段流程、条件、实测单位保留、逐元素来源定位 |
| `branching_mechanism` | 激活与抑制方向、细胞内分组、结构关系 |
| `editable_minimal` | 最小可编辑源图；修改源标签后统一重导出 |

```bash
python -B scripts/run.py \
  --input examples/source_bound_workflow \
  --plan examples/source_bound_workflow/schematic_plan.json \
  --work /tmp/schematic_work --output /tmp/schematic_output --no-mirror

python -B scripts/run.py \
  --input examples/branching_mechanism \
  --plan examples/branching_mechanism/schematic_plan.json \
  --output /tmp/schematic_mechanism --no-mirror
```

产物：`figures/fig1.svg|pdf|png`、`schematic_plan.json`、`figure_map.json`、`qa_report.json`、`run_manifest.json`、`result.json`。运行后打开 PNG 做视觉检查；`figure_map.json` 还包含文字是否适合节点的 `text_fits`。

## 设计取舍

**内容与渲染分离。** Agent 负责从实际材料提取科学结构，源 JSON 负责保存它，确定性图形引擎负责拓扑布局、连线、文字合框和导出。后续题目不必另写一套 SVG 生成器。

**无自动补全科学事实。** `build_plan.py` 在缺少人工计划时，只生成保守的候选标题和顺序图，并标记为 `draft_from_material`，最终状态保持 `partial`。科学依据不充分时，精确说缺什么，不编造正确性。

**源导向的关系语法。** `sequence` 是顺序，`activation` 是激活，`inhibition` 是 T 端，`contains` 是虚线分区，`feedback` 是回环；不能靠相同箭头表示所有关系。复杂网络优先拆图而不是缩小到无法阅读。

**来源哈希与原文引文并存。** 哈希固定材料版本，引文定位实体或关系；解析/代码中的契约字段不得给出虚构值。找不到对应键时，明确列入 `unresolved_fields`。

## 已验证

在本机 Python 3.12/matplotlib 3.11 下，三个源计划均完成真实 SVG/PDF/PNG 导出，其中 SVG 有可编辑文字与语义 ID，PDF 字体可抽出，PNG 为 300 dpi；布局没有元素越界或盒子重叠。自动候选链路与纯文本无数据失败路径另行检查。此为本地接口验证，不代表平台评审得分或正式案例科学结论。

## 依赖

必需 Python、matplotlib、numpy；PDF 文本检查建议 `pypdf`；PNG 检查 `Pillow`；XLSX 读取 `openpyxl`。使用 `scripts/doctor.py` 探测实际环境，缺依赖按 SKILL.md 的降级说明执行；不私自联网安装。

图形设计沿用项目已有 `academic-figure-skill` 的语义配色、字体选择、PDF Type 42、可编辑 SVG 与导出检查规则。所有必需脚本随目录交付，无作者本机私有路径依赖。
