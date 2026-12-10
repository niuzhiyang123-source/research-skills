---
name: graphical-abstract
description: Use when a paper or experimental record needs a single-page Graphical Abstract with problem–method–result–conclusion panels, source-bound chart values, editable SVG/PDF/PNG exports and traceable versions.
---

# Graphical Abstract（图形摘要）

按一页的叙事密度呈现**研究问题 → 方法路线 → 核心结果 → 结论及边界**。关键实体、关系和数值都要回到真实材料；简洁不是装饰性口号，不把通用图标或数值图形的视觉冲击当作证据。

公开作品入口见 `GITHUB_URL.txt`，核对公开性与版本时按 [GitHub 核验说明](GITHUB_VERIFICATION.md) 访问实际作品；访问失败如实记录。绘图本身无需联网。

## Workflow

1. 逐条读原始 output_contract，记录准确文件名、字段、格式、画布尺寸、语言与编辑范围，不按字段名子串猜答案。
2. 阅读实际论文、表格与原图，提取问题、方法、核心证据、结论及限制；把科学事实与叙事箭头分开。
3. 写有来源的中间计划，优先最关键的视觉主线；原图编辑先复制原件，限定改动范围。
4. 按下述接口同源生成 SVG/PDF/PNG；复杂机制或期刊指定构图可用原生 SVG 工具绘制，仍交付逐元素来源及修改记录。
5. 打开实际预览，检查科学含义、视觉比例、文字、接口与图例，不以脚本 pass 代替科学判断。
6. 完成 Validation，再按原始合同回填 result.json；必填字段未完成或关键证据未核验时标 partial/blocked，不声称完成。

## 运行与产出

当前目录 `/skills/weekly-skill/`；读取 `/input/case.json`、`task.md`、实际论文、表格与原始参考图。`/app/work` 放中间计划和版本，`/app/output` + `/app/outputs` 交付全部实际文件。

```text
figures/fig1.svg        真正文字/面板/数据条与文字，命名 gid 可编辑
figures/fig1.pdf        同源矢量 PDF，可提取文字与验证字体
figures/fig1.png        300 dpi（可按约定覆盖）
schematic_plan.json     单页源图式（四角色、短主张、表行列）
figure_map.json         面板与逐数值表行列映射
qa_report.json          来源、四要素、数值回看、导出和布局检查
result.json             原始 case_id、合同、来源、限制、真实状态
run_manifest.json       实际参数、环境、文件哈希和运行时间
```

## 1. 先读原图和源数据

不要把任务或【图像型高热度 caption】当作科学结论。打开实际 PDF/论文、CSV/TSV/XLSX、JSON/可读图表，记录：研究问题与比较对象、方法顺序、最重要的 1–2 个结果、允许到什么程度推广、相关限制。

XLSX/复杂统计图形需要数值表时，先使用当前环境的表格解析工具输出有明确选择理由的真实 CSV 子集，并保留上游表/行/列及转换版本。渲染器不会从自然语言推测精确数值。

工具只能建立源候选；四部分源审计划必须由 Agent 依据当前材料编写，不能先套“好增长/显著提升”再反查证据。

## 2. 编写单页计划

规范见 [abstract.schema.json](templates/abstract.schema.json)，`examples/study_summary/schematic_plan.json` 已给可直接运行的自造示例。

信息必须覆盖以下四个角色。内置渲染器每角色一个面板；它是可选版式，任务要求其他布局时可用原生 SVG 自由编排，保留相同证据结构，不能强行套四个文字框：

| role | 必须表达什么 | 不能做什么 |
| --- | --- | --- |
| `problem` | 研究对象、问题或比较矛盾 | 无来源背景、过多术语堆砌 |
| `method` | 实验/技术/计算路线，标清前后关系 | 自己补造模型或处理步骤 |
| `result` | 核心定性结果或实际数据图 | 新编数字、四舍五入改写有效数字 |
| `conclusion` | 证据支持的结论和适用边界 | 从一次测量推出普遍因果或显著性 |

每面板提供 `title`、一句短 `claim`、`source {path,locator,quote}`；methods 补充 1–3 条 `bullets`。不要强塞完整摘要，关键结论比覆盖更多测量细节优先。

布局使用约 200×126 mm 的问题/方法/结果三个并列区域 + 结论横带。箭头只表示阅读/叙事方向，物种、分子或细胞真实机制关系仍要从来源审查，不能把所有面板箭头理解为因果效应。

## 3. 真实数值到条形高度

不虚构任何数值。要显示名义比较的条形图时，在 result 面板配置：

```json
"data": {
  "source": {"path": "results.csv", "quote": "对应的表头", "table": 1},
  "rows": [2, 3], "category_field": "model", "value_field": "rmse",
  "axis_label": "RMSE"
}
```

- `rows` 是 **CSV 从 1 开始、包含表头的逻辑记录行号（带换行的引号字段仍为一条记录）**，程序再读取源文件，按指定 `category_field/value_field` 取实际字符串及数值。
- 各柱 `text` 保留原始数字字符串，不用格式化造成精度漂移；柱高按实际数值比例绘制，保证视觉编码与源表一致。
- 每个值在 `figure_map` 写入 `source.path/row/column,value,raw_value`；QA 再独立解析同一个源行/列比对，防止错表/错位。
- 多个量纲不要放同轴；应拆图或只保留论文最重要的单类指标。没有数字源就写定性结果，不为图形饱满造数据。

当前定量模块为源行选择的分类条形图，不做置信区间、线性回归、显著性或样本聚合。需要那些图形时，先让相应计算/绘图技能按上游真实结果计算，再保存真实文件和参数；不得直接画未经计算的误差棒。

定性结果面板和图例的所有标签与绑定来源一致。类别色仅用于区分对象，不自动宣称为连续量色阶。比例尺、坐标轴、单位若见原始图/记录，完整保留；缺失则不猜。

## 4. 生成与编辑

```bash
python -B scripts/run.py --stage plan --input /input --plan /app/work/schematic_plan.json
python -B scripts/run.py --stage render --input /input --plan /app/work/schematic_plan.json \
  --output /app/output --work /app/work
```

修改标题、结论、方法、表格路径/行号时就改源计划，输出新版本；不将 PNG 覆盖为可编辑源。仅用 `run.py --edit 原SVG --set 旧名=新名` 的文字替换可保留旧几何/ID，但对应 PDF/PNG 要按新计划重导，保留一致的版本号。

打开 PNG 检查四角色是否完整，阅读顺序是否清楚，结论横带是否过长重复，柱上的数值、系列标签、单位是否与表格一致。检查字体替换、文本溢出、裁切以及实体名称与源对象一致。内置版式随画布高度分配区域；过长文字完整保留并报溢出，不静默截断。修改措辞或在合同允许时调整画布后重新导出。

## Validation

自动检查覆盖 7 项：来源回看、四角色结构、逐数值源单元、SVG 文本、PDF/字体、PNG 分辨率、几何/文本适框。结果数据属于结果面板的有意嵌套区域，检查会明确列出，不能将未授权的节点互叠当作这种结构豁免。

1. 确认原始 case_id、必填字段、准确文件路径均对应合同；未知语义字段由 Agent 依据任务填写。
2. 各关键主张、实体、箭头都有源定位与版本；逐字命中只证明引用存在，方向和结论仍需科学审查。
3. 每个数值的类别、行、列、原字符串和实际值一致；柱从零基线编码，负数不能被截去，不补显著性或误差棒。
4. 四角色齐全且主线清楚，叙事方向不冒充机制因果。
5. SVG 保留命名图层与文字，PDF 实际嵌入字体且可提取文字，PNG 尺寸/DPI 合同达标。
6. 查看实际预览，检查遮挡、文字溢出、图例/单位、关系方向、色觉与灰度可读性；长标签不能静默删字。
7. 编辑后对照原件，非指定结构不变；所有导出件同源重生，失败或缺项如实标注。

## Failure modes

仅解释文字/纯定性结果也是允许的，但没有源数据就没有数据图。运行失败退出码 1；来源材料不足退出码 2；不可读图、表格或缺核心机制先记录 partial。

## 5. 边界与复用

缺图不能生成替代实验图；物种/实体名称歧义保留并注明；多版本源表和数值不一致先澄清。若目标页面宽度 journal-specific，使用已知宽度和同计划源长宽比，不临时拉长遮挡内容。

该任务不负责新模型算法、统计检验或论文正文。通过此处路径产生的是可编辑科研图形和来源记录，不是平台 Judge 或实验真实性的保证。

```bash
python -B scripts/run.py --input examples/study_summary --plan examples/study_summary/schematic_plan.json --output /tmp/abstract-demo --no-mirror
```

本自造例 7 项检查均通过，实际比较了 CSV 中 `2/3` 行的 `rmse=9.8/8.4`。它只用于复现调用、显示布局与数值映射，不构成真实研究结论。

## 实体关系图接口

非结论面板可选 `visual`，含 `entities` 与 `relations`；每实体有 id、label、source，可指定 `position: [0..1, 0..1]` 表示面板内位置。每关系有 source/target（实体 ID）、relation、label、evidence。支持 sequence、activation、inhibition（T 形端）、association、binding、feedback（虚线）、conversion、translocation；这些都是声明的语义，不由渲染器推断。

参见 `examples/qualitative_mechanism/` 的完整自造示例。有数值图的面板不同时放 visual，避免悄悄漏图；复杂空间层级、膜/核分区和专门图元需按源材料用矢量工具绘制，更新图层映射。没有源支持的机制则使用定性文字，不能编造箭头。

## 预算与依赖

平台上限 900 秒、64 次模型请求；先保存可用源图和诚实状态，预留导出与预览检查时间。Python 3.10+、matplotlib 3.8+、numpy 1.24+、Pillow 10+、pypdf 4+；使用 `scripts/doctor.py` 探测实际环境，解析 Office 时按需使用环境工具。来源和方法参考本项目的 sci-figures（MIT 方法论）与 academic-figure-skill；运行所需代码已随包提供，不依赖其他本机 Skill。
