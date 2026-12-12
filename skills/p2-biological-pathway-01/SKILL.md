---
name: biological-pathway-figure
description: Create and edit source-bound biological mechanism/pathway figures with typed interactions, compartment constraints, evidence maps, quantitative legends, editable SVG and real PDF/PNG exports. Use for 生物机制图、通路图、跨膜转运和机制图局部编辑.
---

# 生物机制与通路图

先逐条读实际 `output_contract`，列出确切字段、类型、文件名、尺寸和编辑范围，再读材料。目标是交付正确、完整、能回查和修改的机制图；不能把导出成功当成科学任务完成。

## Workflow

先区分新绘与原图局部编辑。局部编辑只改授权对象，保留原始分组、坐标和未修改的连线。以下自动避让只适用于新绘。

新绘时逐条核对“起点、终点、端点符号、证据、所在区室”。特别检查 A→B→C 与 A→C 并存、双向独立作用及反馈。渲染器对未指定曲率的边尝试避开第三方节点和同轨反向边。曲线仅表示走线，反馈必须有材料依据和文字标记。若显式 curvature 导致冲突，保留约束并报告，获得允许后再调整。导出后在目标尺寸核对箭头是否可辨、标签是否挡线、跨膜位置是否正确。几何采样不覆盖全部文字和线线交叉，检查未通过时不得声称已完成。

### 1. 读实际输入，建立覆盖表

安装路径 `/skills/weekly-skill`；输入 `/input/case.json`、`task.md` 和材料实物；工作 `/app/work`；最终文件 `/app/output`。先运行 `python -B scripts/doctor.py --input /input --output /app/output` 核对环境。依赖、图式及边界见 [README.md](README.md) 和 [biological_extensions.md](templates/biological_extensions.md)。

打开所有与任务有关的正文、图注、图和源表，不按文件名或疾病标签猜通路。已有 SVG/源图先复制并保存哈希；局部编辑优先改原图，不重新画一张相似图替代。建立 `coverage`：每条实际要求对应实体/边/图例/文件及完成状态，不能只覆盖摘要或第一条信号链。

### 2. 从材料建立实体和原子机制断言

Agent 负责科学阅读，脚本负责可重复布局、导出和核验。可运行 `python -B scripts/build_plan.py --input /input --output /app/work/draft.json --require-sources` 辅助定位；它只产候选，不会把文字顺序推断成因果边。不要直接提交草稿。

每个实体记录稳定 `id`、`label`、`kind`、物种、同义名、分子身份 `identity`、状态 `state` 和来源。区分基因/蛋白、家族/成员、复合物/组分、细胞/区室；同名不自动合并。数据库 ID 仅用材料明确报告或真实核对的标识，缺失可保持未知，不编造 ID。跨区室出现的同一分子用相同 identity、不同位置状态节点；转运不能自动改变磷酸化状态。

每条边只表达一个机制断言，记录 source、target、relation、evidence、conditions、evidence_type。逐条回读最小充分片段，核对主体、作用、方向、否定、物种和实验条件；结合/共现不等于激活，相关不等于因果，综述引述不等于本研究实测。冲突条件分开记录，假说/推断使用 `certainty="uncertain"`，保留推导依据。确认后写 `review={supports_relation:true,supports_direction:true}`，不得为通过检查盲填 true。

每个实体、边和区室的来源为 `{path,quote,page|lines|pointer}`。PDF 使用实际 1-based 页码，文本用 1-based 行范围，JSON 用实际 JSON Pointer。必须是真实逐字短引；未写文本行范围时工具会据精确引文定位。脚本核对选中页/段、原文及文件哈希；引文命中仍不证明机制正确，Agent 必须审查语义。

### 3. 定作用端点、区室和真实数据映射

- activation：实线箭头；inhibition：红线 T 端；binding/association：无方向点线；phosphorylation：明确受修饰对象和 +P；ubiquitination：点划箭头；translocation：蓝虚线箭头；transcription/recruitment/conversion 按材料定义。
- **反馈是 role，不是作用类型**：负反馈写 `relation=inhibition, role=feedback`，保留 T 端并用曲线；正反馈保留 activation。不能用普通反馈箭头抹掉作用正负。无方向证据不补箭头。
- `groups` 用稳定 id、kind=compartment/membrane、members、region 和来源。分区应匹配胞外—膜—胞质—核等实际定位；受体跨膜，普通蛋白完整位于声明区室，转运两端必须是实际存在的不同区室且包含相应状态节点。不要凭常识添加材料未支持的核内副本。
- 优先指定源审核后的 position、区室 region 和必要 curvature；未指定时使用 NetworkX 强连通分量/层级和区室约束布局。图算法只辅助排版，不创造生物关系。复杂图可分面板，不能删掉任务要求的分支或反馈来避免拥挤。
- 定性图不虚构表达量、p 值、置信度。实际 CSV/TSV 数据通过 data_mappings 的 path/row/field/row_key 绑定 text、color、size、width；域和单位显式一致，row=首条数据记录为 1，不含表头。工具读取实际值并绘制色条/编码说明，不接受只写 renderer_implemented 的元数据。其他源表用环境已有解析工具显式适配，保留原表行列来源，不能冒充本适配器支持。

### 4. 保存计划并实际渲染

按 [图式说明](templates/biological_extensions.md) 写 `/app/work/schematic_plan.json`。逐边审核后写 plan.review.status=reviewed、实际 coverage；保留不确定项和修改记录。建议先保存可用部分，再完善。

```bash
python -B scripts/run.py --stage plan --input /input --plan /app/work/schematic_plan.json --output /app/output
python -B scripts/run.py --input /input --plan /app/work/schematic_plan.json --output /app/output --work /app/work
```

输出 `figures/fig1.svg/.pdf/.png`、`schematic_plan.json`、`figure_map.json`、`qa_report.json`、`run_manifest.json` 和 `result.json`。SVG 保留可编辑 text 与稳定 ID，图元和图例共用形状/端点；PDF 保留文字，PNG 为指定 dpi。布局不可读时修改计划后重导，不能只提高分辨率掩盖错误。

### 5. 已有图稿局部编辑

```bash
python -B scripts/run.py --input /input --edit /input/original.svg --set '旧名称=新名称' --output /app/output
```

此命令精确修改唯一文字，保留原文件、几何和 ID，再用实际可用的 Inkscape/CairoSVG 导出 PDF/PNG；MuPDF 对虚线转换有已知丢失风险，仅无虚线时允许后备转换，不能静默降低关系表达。重复文字需按 ID 修改，不能任意改第一个。可用 `--patch /app/work/patch.json` 按 ID set 属性或 remove 元素；每项必须有 reason、经源核验的 evidence。修改箭头时检查原 SVG 的 marker/path/端点，不能只改线条颜色就宣称激活变抑制。新增图元或复杂格式用现有原生工具/明确 SVG 适配器完成，并保留未改元素及版本。

初次编辑为 partial。实际检查修改、证据和预览后，可提供 `--edit-review review.json`，内容须含 status=reviewed、原始 original_sha256、与 edit_map 一致的 changes 以及实际覆盖表 coverage。无法导出时保留 SVG 和具体错误，不伪造 PDF 或完成状态。

### 6. 合同回填和提交交付物

原始 case_id 必须保留，实际合同每个字段都需有正确类型和实际结果。通用字段自动生成；其他字段通过计划 contract_values 或 `--contract-values values.json` **显式**适配，路径必须指到真实产物；不得按含有 figure/page 等子串猜语义。重新读取 result.json 和产物，检查字段、值、类型、文件名、原始 ID 和版本。

`parse.status`、`export_status`、`case_status` 各自说明解析、导出和任务是否完成。有缺项、语义待核实、未完成合同或缺必交导出件均不能报 complete；保留 missing_information/uncertainty。仅全部覆盖、来源及导出检查通过并完成科学审阅时才报 success/complete。不自报官方增益或估算分数。

## Validation

1. 核对实际任务覆盖：所有必需实体、边、并行分支、反馈、图例和文件都在，不以示例答案代替实际材料。
2. 核对身份与状态：基因/蛋白、物种、别名、复合物组分、状态变化与转运身份分别清楚；ID 缺失诚实报告。
3. 逐边回原页/段核验作用、方向、否定、条件和证据性质；路径或引文存在不等于科学支持。
4. 检查受体跨膜、节点完整归属、跨区室端点、负反馈 T 端和分支；实际打开 PNG/PDF 看遮挡、穿线、短边和裁切，自动检查不能替代视觉审阅。
5. 从源表行列重取每个数值，核对颜色/大小/线宽/文字及共享域和图例；无数据不做定量编码。
6. 打开 SVG 改一个标签并重导；检查原文件不变、未改图层保留、SVG/PDF/PNG 同版本，字体、尺寸、dpi 和全部标签可用。
7. 回读 result.json，验证实际合同字段类型与产物存在、科学不确定性与状态自洽；检查记录进入 verification/qa，失败保留部分产物。

## Failure modes

| 症状 | 动作 |
|---|---|
| 缺方向、别名/物种歧义、来源冲突 | 保留独立身份/不确定项，不补因果；回原材料核对 |
| 图注和正文表述不一致 | 分别列证据及条件，不能静默选一个 |
| 缺材料、PDF 扫描或错序 | 用实际 PDF 渲染/OCR 和页图；不足时说明位置及影响 |
| 分区过窄、箭头不可见、穿过节点 | 调整位置、画布、曲率或拆面板，保留所有科学信息 |
| 字体缺失或导出工具不可用 | 查 doctor 和真实预览；换可用字体/转换器，不能把截图冒充可编辑源 |
| 合同未知字段或类型不匹配 | 明确适配并回读，未解决保持 partial |

## Budget and examples

平台预算 900 秒/64 次模型请求。先读合同和原材料、保存计划及部分结果；随后集中完成科学审核和一次渲染修正，避免反复整图重建。自造示例 `examples/receptor_pathway`、`examples/feedback_data` 仅演示调用、分支/负反馈/转运及真实表格绑定，不是官方案例，也不证明官方性能。直接把上述 --input/--plan 换为示例路径即可运行。

可复用方法来源见 [REUSE.md](REUSE.md)。公开作品入口见根目录 GITHUB_URL.txt；绘图不依赖访问 GitHub。不得用外部知识补造源材料结论。
