---
name: biological-pathway-figure
description: Use when biological source material must become an editable mechanism/pathway figure with source-bound entities, interaction semantics, compartment placement, data mapping and SVG/PDF/PNG exports.
---

# 生物机制图与通路图

将真实生物材料拆为**实体—关系—位置—数据编码**的源图式，再生成可编辑 SVG、矢量 PDF 和高分辨率 PNG。每条机制箭头与区室先回到材料，不靠常见通路图像装饰补全。

## 输入、工作空间与交付

在 `/skills/weekly-skill/` 运行。读取 `/input/case.json`、`task.md`、论文、实际源表和图稿，工作于 `/app/work`，最终图稿写入 `/app/output` 与 `/app/outputs`。`result.json` 保留全部 `output_contract` 字段与 `case_id`，文件缺项和不确定名称如实记录。

```text
figures/fig1.svg        实体/文字/边/分区均保留稳定语义 gid，真正可编辑
figures/fig1.pdf        文字可检索、Type 42 字体
figures/fig1.png        300 dpi 或指定高分辨率
schematic_plan.json     独立源图式与版本
figure_map.json         节点、边、区室、数值坐标与来源
qa_report.json          来源、图形语义、SVG/PDF/PNG、布局检查
run_manifest.json       原文件哈希和真实运行记录
result.json             合同回填及实际状态
```

## 1. 先审源材料，不要直接猜通路

```bash
python -B scripts/build_plan.py --input /input --output /app/work/schematic_plan.json --require-sources
```

候选计划只可协助定位。Agent 必须打开 PDF/图/表，实际阅读 gene/protein/receptor/complex/cell 的语境与物种，确认同义名、旧名和复合物成员。没有可靠官方标识时，`standard_id` 留空将被列为命名缺项；不能编造 UniProt/Entrez ID。仅在材料支持的语境下区分基因与蛋白，基因文本以斜体输出。

对每个实体保留 `source = {path,locator,quote}`，每条边保留 `evidence = {path,locator,quote}`；短引文必须与原文可回看，页码/行号与哈希分别保存。已有计数、置信度、证据强度若上图，应来自明确文件/行/列。相关领域权威引用仅在真实检索确认后才能补入来源表，不从记忆里补 DOI。

## 2. 编写机制图式

基础字段见 [plan.schema.json](templates/plan.schema.json)；本题的生物扩展见 [biological_extensions.md](templates/biological_extensions.md)。

### 实体与相互作用

实体类型为 `gene/protein/complex/cell/receptor`，也可按真实对象用 `cell` 等；化合物或条件用 `entity`，不要用 Proteins 伪装小分子。名称大小写、同义名和物种与源一致。

| 图中语义 | `relation` 与真实绘制 |
| --- | --- |
| 激活 | `activation`，灰实线箭头 |
| 抑制 | `inhibition`，红实线 + T 端；不是普通箭头 |
| 结合 | `binding`，绿点线，不写成生化反应产物 |
| 磷酸化 | `phosphorylation`，红箭头，材料明确时标注 `+P` |
| 泛素化 | `ubiquitination`，紫点划箭头 |
| 跨区室转运 | `translocation`，蓝虚线箭头，需 `compartment_from/to` |
| 反馈/非因果关联 | `feedback` / `association`，与激活方向分开 |

`binding/association` 不应自动转为 activation。促进、结合、募集、修饰、改构、转运分别按材料事实判断；直接证据与综述推测的强度不同，未知方向不要用漂亮箭头短路。

### 区室与布局

默认拓扑排布可承载线性、分支和反馈。对跨膜/多区室机制，额外写：

- `entity.position = {x_mm,y_mm}`，节点中心由源审核计划指定，不用源代码中任何分子实体坐标的固定案例答案。
- `groups` 中使用 `kind=compartment/membrane`、`label`、`members`、`region={x_mm,y_mm,width_mm,height_mm}` 和所需 `orientation`。每组均有 `source`。
- `translocation` 明确来自哪个区室、到哪个区室。脚本检查中心不出声明分区，转运两端必须明确且不相同；坐标数据来自源图式表达方案，不是声称实验测量了亚细胞位置。
- 只有真实分区才绘制边界。没有证据证明某蛋白进入核内，不在核内再复制一份节点。

`position` 与 `region` 均使用 mm，单位专用于画质/空间布局，不能与实验量纲相混。矩形节点是结构符号，不表示细胞或分子实际比例。

### 数据与图例

定性机制不得虚构表达量、p 值、倍数变化或误差条。有真实数据时，在 `data_mappings` 中声明 `node/source.field/visual_channel/scale/unit`；文字通道可以直接绑定数值。声明颜色、大小或线宽时还要写明 `renderer_implemented`，否则检查明确提示“仅写元数据不足以完成视觉编码”。

定量图应使用同仓 `scientific-data-figure` 的真实源表绘图方法，保留每根柱/线/点到 `table/row/column` 的映射和数值单位；图表与机制源计划共同登记于交付物，不可凭空写相对倍数。若用外部原始图，保留其来源与原比例尺，不能以 AI 背景图代替。

图例由 `bio_semantics.py` 按**实际用到的关系**与节点类别生成：箭头端点、颜色/线型在图与图例中一致。类别色与定量色应分开，不让类别颜色同时伪装表达量。

## 3. 运行、修改与验证

```bash
python -B scripts/run.py --stage plan --input /input --plan /app/work/schematic_plan.json
python -B scripts/run.py --stage render --input /input --plan /app/work/schematic_plan.json \
  --output /app/output --work /app/work
```

审计划并确认状态、引文和类型后再 render。对于关键科学结构缺失，`status=partial`，不能靠 auto-plan 声称自动推断正确。

修改实体标签时改源计划重新导出 SVG/PDF/PNG。若仅替换 existing SVG 文字，可用：

```bash
python -B scripts/run.py --edit /app/work/fig1.svg --set '旧名称=新名称' --output /app/output
```

局部 SVG 修改保留原语义 ID 和几何，随后必须按同一份计划重导其它导出件，不能两个版本混交。旧版本 SVG/PDF/PNG、计划、来源图和 QA 同版本保存。

打开 PNG 复核实体命名、箭头端点、反馈回路、跨膜方向、图例和文字遮挡。自动检查共 6 类：来源回看、机制语义词典/身份与分区核对、SVG 文本、PDF 字体与文字、PNG 分辨率、几何及文本适框。**脚本不能判断通路机制在本研究中的真实性，因此提示或限制属于真实交付，不可用风格美化掩盖。**

## 4. 失败与边界

- 适用于来源明确的常规科研与教学可视化。遇到会帮助设计、改造或传播危险生物因子的内容，省略有风险的机制细节和操作信息，按合同记录范围，仅交付安全且有来源的部分。

- 缺方向/关系类型：不自动补 activation/inhibition，保留结果和需要复核的边。
- 同名基因/蛋白歧义：保留原字符串，记录未知 ID/物种，不能跨文献私自统一。
- 数值与文字/图表矛盾：在不确定性中列出具体文件与值，不静默选一个版本。
- 实体过多或可读性差：保持页级主线，拆图或减少非核心注释，不以缩到无法阅读解决。
- PDF 乱码/加密、图图源缺失：使用平台已有解析/渲染工具；不可读则 partial，不从领域标签猜内容。
- 无可用材料：退出码 2；渲染失败退出码 1，并保留源计划与错误。
- 本 Skill 不负责新实验设计、统计推断或论文正文章节写作。

## 最小自造示例

```bash
python -B scripts/run.py --input examples/receptor_pathway \
  --plan examples/receptor_pathway/schematic_plan.json --output /tmp/pathway-demo --no-mirror
```

`receptor_pathway` 已实际运行：结合、激活、磷酸化、跨区室转运和 T 端抑制，并实际导出 SVG/PDF/PNG，6 项检查通过。L/R/K1/I 和 Reporter gene 都是自造标签，不代表预验证生物通路；示例没有表达量，因此没有虚构数值。外部程序化图元可选扩展 `bio_semantics.py`，其核心不依赖另一目录或私有资源。
