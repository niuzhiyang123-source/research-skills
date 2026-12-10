---
name: apparatus-workflow-figure
description: Use when source materials describe experimental apparatus, component interfaces, experimental procedures, material/energy flows or a technical route that must be drawn with editable scientific provenance.
---

# 实验装置与技术路线图

生成或编辑源驱动、可复跑的装置结构图、步骤流程图与技术路线图。保证部件/接口、编号、流动方向和实际材料一致；任何找不到依据的管路、步骤、参数或终点不得自动补齐。

公开作品入口见 `GITHUB_URL.txt`；核对公开作品时按 [GitHub 核验说明](GITHUB_VERIFICATION.md) 读取并访问实际链接。外网不可用时如实记录，绘图执行不依赖 GitHub。

## Workflow

1. 逐条读原始 `output_contract`，记录确切文件名、格式、尺寸、字段及修改范围；未知字段由 Agent 按含义填写，不按名称子串猜值。
2. 读全部实际材料，列实体数量、接口、步骤、流向及逐项来源；区分原文事实、图面约定和缺失信息。
3. 创建结构化计划，审查分支、回流和阶段；已有源图先复制，按要求局部修改，保留修改前后对应表。
4. 调用脚本绘制；材料规定空间位置或接口时显式填写 position 与端口，不使用默认拓扑布局冒充真实装配。
5. 检查渲染图并修改源计划；所有目标导出来自同一最终版本。
6. 完成下述验证后再按原契约回填结果；无法核验的内容列入 uncertainty，未完成导出或字段时保持 partial。

## 运行约定与产物

在 `/skills/weekly-skill/` 执行。读取 `/input/case.json`、`task.md` 与所有实际附件；工作目录 `/app/work`，结果 `/app/output`，同写 `/app/outputs` 镜像。`result.json` 必须保留原契约每个字段和 `case_id`；状态、来源、未决问题、限制、改动记录必填。

```text
figures/fig1.svg       真正可编辑的矢量图，带实体/文字/关系语义 gid
figures/fig1.pdf       带可抽取文字与字体嵌入的矢量导出
figures/fig1.png       真实 300 dpi 预览
schematic_plan.json    完整源计划，独立修改后重绘
figure_map.json        每个部件/步骤/条件的坐标和精确来源
qa_report.json         六项结构与导出检查
run_manifest.json      实际调用与输入哈希
result.json            output_contract 回填
```

## 最短完整流程

```bash
python -B scripts/doctor.py --input /input --output /app/output
python -B scripts/build_plan.py --input /input --output /app/work/schematic_plan.json --require-sources
```

随后**必须实际读取源材料**：PDF 用 `pypdf`、环境 PDF 文本/渲染工具，必要时 OCR；DOCX、XLSX、流程草图按实际内容读，不凭文件名推断。对源计划逐项核对单位、件数、接口、流向、步骤记录。自动生成的 `draft_from_material` 仅作候选，不能标为完成。

```bash
python -B scripts/run.py --stage auto --input /input \
  --plan /app/work/schematic_plan.json --work /app/work --output /app/output
```

覆盖参数：`--width 180 --height 100 --orientation horizontal --dpi 300`。先 `--stage plan` 写计划，修正后 `--stage render`。

## 计划字段

完整字段见 [plan.schema.json](templates/plan.schema.json)。核心为 `entities`、`relations`、`groups`、`layout`、`export`、`status`。

实体：`kind=material|device|step|input|output|condition|process|decision`。每个实体包含 `id`、`label`、`source(path, quote)`；步骤添加 `step_no`；同类部件用带原信息的稳定 ID 区分，不能只靠坐标猜两个同名设备是否一样。

关系：

| 语义 | 使用方式 |
| --- | --- |
| `material_flow` | 原料、蒸气、液体、废料的实际方向 |
| `energy_flow` | 电、热等能量方向，仅在材料明确时使用 |
| `information_flow` | 传感器/控制器/计算机的数据流 |
| `sequence` | 步骤顺序，不冒充物料流向 |
| `assembly` | 有依据的部件装配方向；普通包含用 `groups` |
| `parallel` | 并行处理；往返或循环用 `feedback` 虚线 |
| `measures` | 从设备到实际测量输出；必须有对应数据或定义 |

### 装置结构与几何

任一部件不能仅靠名字就断言一个未知接口。源文件明确容器/冷凝管/泵/加热器/检测器时，可在 Device 实体指定 `symbol`：`flask / receiver / condenser / column / pump / heat_source / detector / instrument`。源没有形状的，保留有标签的实体框，并用 `small_label` 或分组注释描述实际接口，而不是添加看似专业但没有依据的配件。

图上连接必须按材料与接口约束接好，不能因布局方便倒流。构型/比例在材料明确时表达；否则只表达结构关系，不声称尺寸按比例绘制。`small_label` 不必统一重命名原文。

可指定实体 `position: [x_mm, y_mm]` 固定图面位置。关系可指定 `source_port` / `target_port` 为 `top / bottom / left / right`；冷凝管另支持 `lower_left / upper_right`，分别对应图元的下左、上右接口。端口必须由材料支持，图面位置只表示布局；缺少真实接口时不推断物理装配。复杂装置可直接使用环境提供的 SVG/矢量工具精修源文件，再重导并更新来源映射。

### 步骤与阶段

- `step_no` 必须对应材料原步骤号或已明确的编号方案。脚本检查重复编号和与编号相反的 sequence 箭头；显式回路使用 feedback。实体数组顺序不是原文顺序。
- 主流程按拓扑层排布，不依赖文件枚举顺序。正文中并列的步骤不应无端变成先后。
- 分支、回流、终止条件只在来源明确时绘制；需要判断才使用 `decision` 菱形。
- 阶段/组使用 `groups = [{label,members}]` 虚线分区；`stage` 可补充原文阶段名。
- 计算结果、误差指标、阈值、验证条件等若被绘制，必须与源材料关联的文件、字段或原文短语绑定。

### 来源与修改

每个实体的 `source` 和每条边的 `evidence` 保留真实相对路径、精确原文引文；可添加 PDF 页码和字符位置。不同文件版本使用 SHA-256。若材料只有示意图没有文字，先用渲染/OCR读取，引用文件名和页号，标记未识别部分。

改部件名称、标签、流向、步骤时改源计划，统一重导 SVG/PDF/PNG。仅需 SVG 文字替换时：

```bash
python -B scripts/run.py --edit /app/output/figures/fig1.svg --set '旧标签=新标签' --output /app/output
```

局部编辑之后，PDF/PNG 必须从相应源计划重新生成，不可混用不同版本的图。

## Validation

导出过程检查六项：

1. 来源文件是否存在、每个引文是否精确可回看；
2. 步骤编号、器件连接信息与物料/能量/信息边是否自洽；
3. SVG 是否保留文字而非嵌位图；
4. PDF 是否包含全部实体文字，所用字体是否实际嵌入；
5. PNG 像素与 DPI 是否达标；
6. 实体是否越界/重叠，节点文字是否适合边界。

打开实际 PNG，再检查遮挡、错误连接和方向；`qa pass` 只表示自动检查，不代替科学判断。添加步骤编号、流向检查并不能证明实验合理性，应在 `limitations` 保留这一边界。

## Failure modes

- 缺关键组件或管线信息：产出已有部分并把缺项写进 `uncertainty`；不补齐未知箭头。
- 同一对象有不同描述：保留原文两套来源，指出冲突，不默认后文覆盖前文。
- 无可用材料/计划：退出码 2，明确失败原因。
- 局部工具缺失：退出降级路径，不使用空白 PDF/PNG 充当产物。
- 渲染失败：退出码 1，保存计划和可读日志，不声称已完成。
- 本 Skill 不负责统计建模/拟合（`scientific-data-figure`）、通路机制独有语法（`biological-pathway-figure`）或论文正文写作。

## 示例

`examples/distillation/`：装置部件、样品量、冷凝水走向；`examples/technical_route/`：连续步骤编号。均为自造示例，不是实验安全操作规程、正式赛题答案或平台结果。

```bash
python -B scripts/run.py --input examples/distillation \
  --plan examples/distillation/schematic_plan.json --output /tmp/apparatus --no-mirror
```

## 实现

采用本项目已经验证的 `scientific-schematic` 关系图内核，并增加设备图元、步骤编号/连接一致性和流向语义。颜色与导出门禁沿用本地 `academic-figure-skill`：语义色、矢量优先、文本可编辑、Type 42、300 dpi。全部脚本随本目录交付，无本机私有路径依赖或预制答案。

## 执行预算

平台上限 900 秒、64 次模型请求；先保存可用的源计划与诚实状态，优先完成原契约。预留时间打开实际预览、检查改动范围及重导。脚本自检不等于科学正确性，平台负责正式对照评测，不自编评分。
