---
name: scientific-data-figure
description: Use when a task supplies tabular or measured data and asks for a publication-quality scientific figure (bar, line, scatter, box, heatmap, multi-panel), especially when error bars, units, editable vector output, or element-to-source traceability matter.
---

# 科研数据图表生成与编辑

公开作品来源见 [GitHub 核验说明](GITHUB_VERIFICATION.md)。需要核对公开链接且环境允许联网时，按说明读取 `GITHUB_URL.txt` 并匿名访问。

把 `case.json` 与数据文件转成可投稿的多面板图：先推断并落盘 Figure Plan，再渲染 SVG/PDF/PNG，最后逐项自检并把结果回填 `output_contract`。不做统计检验，不补造缺失数据；每个图形元素都记到源表的行与列。

## 运行合同

| 项 | 值 |
| --- | --- |
| 输入 | `/input/case.json`、`/input/task.md`、数据文件（CSV/TSV/TXT/XLSX/JSON） |
| 工作区 | `/app/work`（`plan.json`） |
| 产物 | `/app/output`（同写 `/app/outputs` 镜像） |
| 退出码 | `0` 完成；`1` 有面板或检查失败；`2` 无法开始（无表格数据） |
| 依赖 | matplotlib、numpy（必需）；openpyxl、PIL、pypdf（按需，缺失时降级） |

```bash
python -B scripts/doctor.py --input /input --output /app/output   # 环境探测，输出 JSON
python -B scripts/run.py --stage plan                             # 只出 plan.json，供审阅
python -B scripts/run.py --stage auto                             # 全流程
python -B scripts/run.py --stage render --plan /app/work/plan.json # 按修订后的计划重渲染
python -B scripts/run.py --stage render --style templates/style.json
```

`--size 88x70`、`--dpi 600` 覆盖版面；`--no-mirror` 关闭 `/app/outputs` 镜像。

## 四步流程

1. **发现**：递归列出输入，识别 `case.json` 里的 `case_id`、`output_contract`、`constraints`（深搜，字段可能嵌套在 `task`/`meta` 下），读取 `task.md`。
2. **规划**：按任务措辞与表格形态确定图型、x/y/series/error 通道、单位与面板划分，写入 `plan.json`，并把每条判断理由记进 `rationale`。此文件可手工修改后再渲染。
3. **渲染**：同一 Figure 对象导出 SVG（文字保留为 `<text>`）、PDF（字体嵌入 42）、PNG（默认 300 dpi）。
4. **自检**：七项检查 + 六要素回填，生成 `qa_report.json`、`figure_map.json`、`result.json`、`run_manifest.json`。

推断出的计划需要对照任务和源表审阅，特别是多个数据表、单位冲突、误差定义和重复观测。先确认每个面板用哪一个表及哪些行列、图例和统计口径，再渲染。没有统计依据就不默认聚合，不把空误差当成零，不生成未经材料支持的显著性标记。多指标并列须确认量纲可比，异单位分别成图。

编辑任务保留原始数据、计划和图稿，复制计划后只改任务明确指定的映射或样式。用 `--plan` 定向重渲染到新的输出目录，将新旧 `figure_map.json` 的数值、误差、系列和源行列逐项比对。样式修改时这些字段应一致，数据变更时只反映已授权的变更。柱形映射的 `element_id` 可以直接定位 SVG 中的对应图元。若只给现有可编辑图而无计划，优先修改其原有元素，保持未授权修改的部分；不能用新图代替局部编辑。

最终打开渲染预览，检查小字号、图例重叠、截断、颜色以及与源表一致的数据编码。把实际文件填入合同指定字段和层级，并检查可打开性。公开的自造示例与本地验证结果不得冒充正式评测结果。

## Figure Plan 结构

```json
{
  "figure_id": "fig1",
  "case_id": "example-bar-001",
  "panels": [
    {"panel_id": "a", "table": "data.csv", "kind": "bar",
     "x": "Genotype", "y": ["Yield (%)"], "series": "Treatment", "error": "SD (%)",
     "x_label": "Genotype", "y_label": "Yield", "x_unit": null, "y_unit": "%", "title": ""}
  ],
  "style": {"palette": "okabe_ito", "size_mm": [88, 70], "dpi": 300, "font": null},
  "rationale": ["task text names bar and the table has categories -> bar"],
  "status": "planned"
}
```

`kind` 取 `bar | line | scatter | box | heatmap`。`y` 可多列（多序列），`series` 为分组列，`error` 为误差列。

## 图型判断规则

按顺序命中，第一条成立即采用，理由写入 `rationale`：

1. 任务文本点名图型（柱状/条形、折线/曲线、散点、箱线、热图）→ 采用该图型。
2. 点名"折线"且存在时间列（`time/date/hour/day/时间/日期` 等）或单调递增数值列 → 折线。
3. 点名"柱状"且有类别列 → 柱状。
4. 未点名时看形态：≥3 个数值列且类别 ≤1 → 热图；两列数值无类别 → 散点；类别水平 >12 → 折线；否则柱状。
5. x 轴优先取任务点名的类别列，其次时间列/单调列（折线），再次首个类别列；数值列只有在无类别列时才作为 x。
6. 同一图表内 y 列单位不一致（如 `%` 与 `mg/g`）→ 每个指标一个面板，不把不同量纲画到同一轴上。
7. 任务要求多面板且点名了 `a.csv`、`b.csv` → 按首次出现顺序排 (a)(b)，每表按自身形态选图型。

## 数据解析约定

- 分隔符自动判断（`,`、`;`、制表符、多空格）；`xlsx` 有表头行自动识别，多工作表按 `文件名_sheet` 命名。
- 数值单元格支持 `12.3 ± 0.4`、`1,234.5`、`<0.05`、`n.d.`（缺失）：`±` 后的值同时记为均值口径的误差，用于误差线。
- 表头 `Yield (%)`、`Yield [%]`、`Yield / %` 拆成标签与单位；轴标题写 `标签 (单位)`，图例只写标签。
- 误差列按名称识别（`sd`、`sem`、`se`、`ci`、`std`、`error`、`±`），也接受同名后缀如 `SD (%)`。
- 缺失值跳过并在 `uncertainty` 中记录数量；不插值、不补零。

## 视觉与可访问性

- 默认 Okabe-Ito 色板；同一面板 ≥4 个序列时自动加纹理（柱）或改标记形状（线/散点），保证灰度打印可辨。
- 类别标签超过 4 个且较长时旋转 30° 并右对齐；顶部刻度与画布边缘保留 10% 余量，避免刻度文字被裁。
- 坐标轴网格浅灰置底，柱/框描边 0.4–0.6 pt，误差线带端帽。
- 字体：优先已安装的 CJK 字体中真正具备常规字重者（Noto Sans CJK SC、思源黑体、Microsoft YaHei、SimHei…）；找不到时退回拉丁字体并在 `warnings` 说明。

## 七项检查

| 检查 | 判据 |
| --- | --- |
| `svg` | 标签以 `<text>` 存在，可在 Illustrator/Inkscape 中直接改字 |
| `pdf` | 标签可抽取、字体已嵌入 |
| `png` | 像素尺寸与 DPI 与声明一致 |
| `evidence_map` | 每个图形元素都有 `source{table,row,column}` |
| `units` | 数值轴带单位（热图豁免，色标可无量纲） |
| `grayscale` | 序列间亮度差 ≥0.05，或已有纹理/标记作为第二通道 |
| `overflow` | 无可见文字越出画布 |

任一 `fail` → 退出码 1 且 `status=partial`；`warn` 记入 `uncertainty`，不影响完成判定。

## 六要素自检（写入 `result.self_check`）

科学实体（源表列名直出，不重打）、空间关系（面板与轴范围）、数据编码（柱高/点位/色值→源行）、图例标注（单位与分组）、可编辑源文件（SVG）、导出格式（SVG+PDF+PNG）。每条附 `status`、`evidence`、`note`。

## 交付物

```
output/figures/fig1.svg     可编辑矢量源
output/figures/fig1.pdf     投稿用矢量导出
output/figures/fig1.png     预览/位图导出
output/figure_plan.json     图型与通道决策（含 rationale）
output/figure_map.json      元素 → 源表行/列
output/qa_report.json       七项检查明细
output/result.json          output_contract 回填 + case_id
output/run_manifest.json    命令、耗时、依赖、输入哈希
```

`result.json` 保留 `output_contract` 的全部字段名；无法解析的字段列入 `unresolved_fields`，不删除也不臆造。

## 失败处理

- 无表格或全为文本 → `status=failed`、退出码 2、写明缺什么，不生成空图。
- 单个面板渲染异常 → 其余面板照常出图，`status=partial`，失败面板记入 `uncertainty`。
- 字体缺失、单位缺失、色板亮度不足 → 记 `warn` 并给出可执行的修正建议，不静默通过。

## 边界

- 不做显著性检验、不做拟合优度；误差线只反映源数据给出的 SD/SEM/CI。
- 不推断未提供的分组、不给缺失值插值、不改动原始数据文件的数值。
- 流程图、机制示意图、图形摘要不属于本 Skill（见同仓库 `scientific-schematic`、`biological-pathway-figure`、`graphical-abstract`）。

## 许可与来源

脚本为本次提交原创实现，仅依赖 matplotlib/numpy 等开源库；示例数据为自造演示数据，已在各 `examples/*/task.md` 标注。
