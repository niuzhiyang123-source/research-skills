# scientific-data-figure

Turns measured data into a publication-ready figure, with the decision trail kept in files: a Figure Plan before rendering, an element-to-source map after, and a QA report that states what passed and what did not.

## 快速开始

```bash
python -B scripts/doctor.py --input /input --output /app/output
python -B scripts/run.py --stage plan
python -B scripts/run.py --stage auto
```

完整约定见 [SKILL.md](SKILL.md)。

## 能力边界

| 支持 | 不支持 |
| --- | --- |
| CSV/TSV/TXT/XLSX/JSON 表格，多工作表 | 从 PDF、图片中读数（见 `ocr-tool`） |
| 柱状、折线、散点、箱线、热图、多面板 | 流程图、机制示意图、图形摘要 |
| `均值 ± 标准差`、单位括号、缺失标记 | 显著性检验、拟合优度 |
| SVG/PDF/PNG 同源导出 | 交互式 dashboard |

## 示例

`examples/` 下三个可运行案例，均为自造演示数据：

| 目录 | 场景 | 触发的能力 |
| --- | --- | --- |
| `case01_bar` | 基因型 × 处理的产量柱状图 | 分组序列、独立 SD 列、单栏 88 mm |
| `case02_line` | 两组浓度时间曲线（中文图题） | 时间轴识别、CJK 字体、图题抽取 |
| `case03_panel` | 柱状 + 生长曲线组合图 | 多表多面板、(a)(b) 编号、按提及顺序排布 |

```bash
python -B scripts/run.py --input examples/case01_bar --output /tmp/out --work /tmp/work
```

产物：`figures/fig1.svg|pdf|png`、`figure_plan.json`、`figure_map.json`、`qa_report.json`、`result.json`、`run_manifest.json`。

## 设计要点

**先规划再渲染。** `plan.json` 明确每个面板的图型、x/y/series/error 通道、单位与面板划分，并写明判断理由。渲染前可人工改这份文件再执行 `--stage render`，改图不需要改代码。

**不把不同量纲画到同一根轴上。** 检测到 y 列单位不一致（如 `%` 与 `mg/g`）时自动拆成两个面板，各自保留单位，而不是强行共轴。

**每个图元可回溯。** `figure_map.json` 记录每个柱、点、色块对应的源表、数据行号与列名，便于审稿时核对数值。

**灰度可读。** 默认 Okabe-Ito 色板；同一面板序列数达到 4 时自动叠加纹理（柱）或更换标记形状（线/散点），避免仅靠颜色区分。

**降级而非崩溃。** 缺少 `openpyxl` 时跳过 xlsx 并说明；缺少 CJK 字体时退回拉丁字体并把风险写进 `uncertainty`；单个面板失败不影响其余面板出图，总体状态标为 `partial`。

## 已验证

本地 Python 3.12 + matplotlib 3.11 上跑通 10 个案例（柱状、折线、散点、箱线、热图、多面板、xlsx、json、`±` 误差、纯文本失败路径），9 个成功案例的七项检查为 6–7 项通过、0 项失败；纯文本输入按设计返回退出码 2 并写明缺失内容。

## 许可

脚本为本仓库原创实现，依赖 matplotlib、numpy 等开源库（各自许可适用）。示例数据为演示用自造数据。
