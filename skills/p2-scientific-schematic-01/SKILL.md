---
name: scientific-schematic
description: Use when task materials describe scientific entities, structures, mechanisms, experimental processes or an editable relationship diagram, especially when directions, containment, source evidence and SVG editing matter.
---

# 科研示意图生成与编辑

将实际材料转成**有来源绑定的科学实体关系图、结构图或流程示意图**，交付真正可编辑的 SVG、PDF/PNG、逐元素来源映射和导出检查。示意图不是插图；禁止为了美观虚构实体、激活/抑制方向、时间、浓度、验证门或数值。

## 工作合同

- 从 `/skills/weekly-skill/` 运行；当前文件所在目录为 Skill 根目录。
- 输入 `/input/case.json`、`/input/task.md` 与实际附件；输出 `/app/output`；工作文件 `/app/work`。
- `result.json` 必须含原 `case_id` 和 `output_contract` 的全部字段；无法解析的契约字段写 `null` 并列入 `unresolved_fields`，不得删除。
- 同时复制主要产物至 `/app/outputs`（仅名称镜像，目录结构以主输出为准）。
- 公开入口：[图式协议](templates/plan.schema.json)；权威输出字段以此说明和实际 `case.json` 为准。

## 执行顺序（必须先留中间证据）

### 1. 环境探测与真实材料审计

```bash
python -B scripts/doctor.py --input /input --output /app/output
```

读取 `case.json`，深搜 `case_id`、`output_contract`、导出和尺寸约束，不猜固定键路径。列出全部附件。逐份实际读取材料，非文本材料按下列降级读取：

| 材料 | 处理方式 |
| --- | --- |
| Markdown/TXT/TeX/JSON/CSV | 直接 UTF-8 读取；CSV 保留字段与单位；实际表格也启动定量分析 |
| PDF | `pypdf` 抽取文本；必要时使用环境提供 `pdf-text-tool`、`pdf-render-tool`、`ocr-tool` 检查图注和关键页。小区域看不清时局部放大，不能凭标题猜图 |
| DOCX | 读取 `word/document.xml` 段落 |
| XLSX | 使用已安装的 `openpyxl` 读取实际 sheet 与单元格 |
| PNG/JPEG/扫描页 | 视觉读取；如需要 OCR 但没有可用 OCR，明确记录未识别文字，不把图片文件名当内容 |
| 已有 SVG | 保留原图，做文字精确替换；关系或数值修改走源计划重绘，不向矢量文件粘贴覆盖图 |

先写出材料中的实体、原文标签、单位和关系短语。材料缺失与“还不能解释”分别记录，不能将它们都写成成功。

### 2. 写并审核源计划

```bash
python -B scripts/build_plan.py --input /input --output /app/work/schematic_plan.json --require-sources
```

自动计划只是候选列表，不是科学结论。**Agent 必须读实际材料，在 `/app/work/schematic_plan.json` 中修订完整实体、关系、来源与布局**。若任务仅为文字到结构化图，则至少保存自动计划并如实标记 `draft_from_material`；不能将推断画成实验事实。

将 `status` 标成 `agent_reviewed`，自检通过后才可交付 `success`。计划中 `title`、箭头文字、单位都从实际材料取；有两种互斥解释时，选有依据的一种并将争议写进 `uncertainty`。

### 3. 渲染与导出

```bash
python -B scripts/run.py --stage plan --input /input --plan /app/work/schematic_plan.json --work /app/work
python -B scripts/run.py --stage render --input /input --plan /app/work/schematic_plan.json --work /app/work --output /app/output
```

默认 180 mm 宽、300 dpi、可横向或纵向布局。任务指定尺寸、DPI、方向时优先；同义参数命令行可覆盖。`--stage auto` 在没有实际计划时只生成带 `partial` 状态的候选图，不能假装完成科研判断。

### 4. 独立检查与契约回填

运行末尾必须检查 `qa_report.json`、`figure_map.json`、`result.json`。修复布局/文字溢出后重跑，直到无 `fail`。原始材料所含的图表/物理定律没有复测证据时，不应在报告中宣称通过独立实验验证；只可复核来源和导出协议。

## 图式与正确性协议

### 实体

实体 ID 稳定且全局唯一：`lower_snake_case`；标签保留原文。`kind`：

| 类别 | 用法 |
| --- | --- |
| `input` | 外部刺激、样本或初始材料 |
| `process` | 有材料依据的过程、转换或机制节点 |
| `entity` | 蛋白、结构、模块、仪器器件等具名实体 |
| `condition` | 温度、抑制剂、约束、实验条件 |
| `decision` | 材料明确存在的判断或分支；不可为了好看增加 |
| `output` | 终点、读数、产物或结论 |
| `stage` | 真正的阶段节点；不要代替阶段分组 |

领域实体过多或跨区室时，按材料的结构进行显式分组，不要仅把全文标题堆成行。

### 关系（不是装饰性单向箭头）

`sequence` 箭头表示材料给出的前后顺序；
`activation` 普通实心箭头；
`inhibition` 红色 T 端（不是激活箭头）；
`contains` 用 `groups[].members` 虚线边界表达；
`feedback` 虚线回环；
`parallel` 并列流程；
`measures` 指向真实测量节点；
`association` 虚线关联；
`conversion`、`input`、`output`、`promotes` 由具体材料决定方向。

`relation.label` 写材料支持的动作，不要全部写“过程”或“结果”。不是同一级的关系不能用排版伪装为包含。若只有并列标签，不要添加机制箭头。

### 来源

每个实体保留 `source = {path, quote, char_start?}`，每条关系保留 `evidence = {path, quote, page?}`。`quote` 应是支持该项的**精确原文短句**；不得搜索源材料并不存在的长句。脚本检查文件是否存在、引文能否精确回看，结果进入 `qa_report.source_traceability`。

一个短句支持多个元素可以复用；不能把找不到具体依据的实体写成已验证。随材料提供的文献版本、文件名、页码或定位应当保留。

### 视觉

采用固定科学语义色：输入/基线蓝、过程绿、条件紫、重点橙、抑制红；同一语义不随重复运行重新取色。文本优先选取覆盖中文且可正常字重的字体；缺字警告进入不确定性。使用白底、不超过必要饱和色，颜色不是唯一编码：节点有文字，分组有边界，抑制有 T 端，反馈有虚线。

单端箭头不可穿过节点文字；条目不使用过小字体硬挤。必须检查元数据 `text_fits` 与实际 PNG。若两段材料关系过密，拆成清晰的主图与辅助图，不靠装饰性图标填充。

## 源文件编辑

文字修改优先修改源 JSON 中对应实体的 `label`，然后完整渲染，保证 SVG/PDF/PNG 同源。局部 SVG 文字替换（不改几何）可用：

```bash
python -B scripts/run.py --edit /app/output/figures/fig1.svg \
  --set '旧标签=新标签' --output /app/output
```

这一局部接口只生成编辑后 SVG 和 `edit_map.json`；需要 PDF/PNG 交付时应**回到源计划重绘**，不能把未更新的导出件当成新版本。

## 产物结构

```text
output/
  figures/fig1.svg       真正矢量图，文字保留 <text>，实体与文字有语义 gid
  figures/fig1.pdf       嵌入字体的 PDF，可检索文字
  figures/fig1.png       150–1200 dpi 可调、默认 300 dpi 的真实位图预览
  schematic_plan.json    完整、可复跑的源计划
  figure_map.json        每个实体的坐标、文字框、引用与每条关系证据
  qa_report.json         可视化五项检查、验证状态、失败与警告
  run_manifest.json      实际命令、耗时、版本、输入哈希
  result.json            原契约字段 + case_id + 状态 + 源 + 限制 + 改动记录
```

五项检查：实引来源、SVG 可编辑性、PDF 字体与可提取文本、PNG DPI/像素、布局重叠/裁切/文字框。科学内容评分还会核对关系、方向和层级，文件检查 **不替代科学复核**。

## 异常与边界

- 无法读取源材料、没有关系依据：保留已写计划和失败 `result.json`，不生成包装成结论的空图。
- 单个字体或 PDF 文本工具不可用：Use actual material via available environment tools；记录降级，不能用 `matplotlib` fallback 冒充中文渲染成功。
- 源证据与导出语法冲突：以源科学关系为准，修正布局；不得改成简单漂亮但错误的流程链。
- 不做统计图表数值计算（同仓库 `scientific-data-figure`），不负责论文写作或艺术插画，也不从图片像素臆测基因名、浓度、时间或单位。
- `templates/plan.schema.json` 是接口规范，`examples/` 是已标注的自造演示材料，不是正式赛题答案。

## 方法与来源

渲染采用本地确定性 Python + matplotlib。颜色语义、文字可编辑、PDF Type 42 和 300 dpi 输出采用项目已有 `academic-figure-skill` 的矢量/中文字体思想，脚本复制到本 Skill 后独立运行，不依赖项目私有路径。引用复用仅涉及方法，不含任何固定案例答案。
