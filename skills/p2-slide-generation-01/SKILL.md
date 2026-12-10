---
name: slide-generation
description: Use when research materials must become an editable scientific presentation or an existing PPTX needs source-bound content, figure, audience, language or layout edits with evidence maps and version diffs.
---

# 学术 PPT 生成与编辑

把研究材料组织成**可编辑、可讲、可复核、可回退版本**的学术演示文件。保留论文/材料事实与限定，按照页级主张重排内容；不把论文段落贴成幻灯片，不把相似风格图片当实验图，不把模板封面好看当整册适配。

公开入口见 `GITHUB_URL.txt`；公开访问与同版核验见 [GITHUB_VERIFICATION.md](GITHUB_VERIFICATION.md)。

## Workflow

1. 逐条读取原始 output_contract，记录准确文件名、字段、目标听众、语言、时长、硬页数、模板与可修改范围。
2. 阅读真实材料、图表与起始演示；先列页级主张和证据，区分新建、全页重排与定点编辑。
3. 新建稿使用源审核 deck_plan；定点编辑优先使用下述 edit_deck.py，避免重建未授权页面。
4. 真实 PPTX 导出 PDF/PNG；按 Validation 做来源与逐页视觉核对，修改后同源重导。
5. 按原合同回填 result.json；未完成字段、来源或原生渲染时保留 partial，不按字段名子串猜值。

## 运行契约

- 入口目录 `/skills/weekly-skill/`，脚本均从该目录调用。
- 读取 `/input/case.json`、`task.md`、真实论文及图表、实际 PPTX 模板、需要编辑的起始 deck。
- `/app/work` 保存源材料索引、模板报告、编辑前版本计划；成品完整写入 `/app/output` 并镜像 `/app/outputs`。
- `result.json` 必须有原 `case_id`、原 `output_contract` 字段、真实状态、来源、未决问题、限制、改动与 QA 记录。不确定字段不编造。
- 运行生成二进制文件是正当产物；**提交包本身不得包含生成后的 pptx/pdf/png**。

## 1. 审计输入

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
python -B scripts/make_plan.py --input /input --output /app/work/deck_plan.json --max-slides 8
```

先读取任务中的固定页数、时长、目标听众、模板和编辑指令。所有输入文件，特别是 PDF，不使用预设答案或仅文件名推断。材料索引记录真实页码或行号、源文件哈希、图表提及与不可读部分。

- 论文结果：区分“前人研究”与“本文结果”，不将示意图当测量图。
- 数值：沿用原有效数字、误差与单位，不自行取整或提升置信度。渲染页须标明原始数据、图/表或结论的定位。
- 图像：能读取就抽取真实图片并增加 `source_id` 与图号；无法取图就保留文字引用和 `uncertainty`，不用占位曲线代替。
- PDF 加密/乱码：使用环境提供的 PDF 文本、渲染、OCR 工具；仍不可读时按部分结果说明，不能按标题控制内容。
- PPTX：读取真实 `slide_masters`、`slide_layouts`、占位符和已有页面内容，并保留原 master。页数超过上限或监测到超大文件时先保存计划与异常记录。

## 2. 编写页级计划与证据绑定

计划字段见 [deck_plan.schema.json](templates/deck_plan.schema.json)。示例只是接口演示，不是正式答案。尽量按以下主线组织而非按论文自然段顺序：

研究问题 → 学术缺口/比较口径 → 方法与验证 → 关键证据 → 适用边界/结论。

**一页一个主张**，标题表达该页结论或所回答的问题。每页具备 `role`、`slide_id`、`title`、`bullets`、`speaker_notes`；证据页还要 `evidence` 与源的 `path,locator,quote`；图片页要 `visual.asset_path,source_id,caption`。不为了覆盖某类页面而添加无材料依据的章节。

引用定位与正文引用分开管理：PPT 上的 `SG_source` 是小号短定位，材料原图/图注、`figure_map.json` 是完整证据；同一 `Fig.3` 不应在不同页指向不同文件。标注数据依据与总结的限制条件。

讲稿备注至少包括：`narrative`（怎么讲与哪里是主结论）、`transition`（到下一页的逻辑）、可选 `backup`（问答证据或限制）。不要照抄页面项目符号。避免在备注中写入演讲者姓名、任务没有的机构署名或虚构参与经历。

固定页数与明确的模板格式都是硬限制；通过合并/拆页和凝练文本解决，不把整段隐藏在备注中来假装页面未超载。

## 3. 生成或编辑

```bash
python -B scripts/run.py --stage auto --input /input \
  --plan /app/work/deck_plan.json --output /app/output --work /app/work
```

- 有模板时自动发现并保留其 master 与 layout 结构。可用 `--template /input/真实模板.pptx` 明确指定。
- 修改已有 deck：将原始文件复制到 `/app/work` 后续生成不能覆盖原件，运行增加 `--template /app/work/source.pptx --base-deck /app/work/source.pptx --version v002`。为只修改的页写清 action、reason 与证据，未修改页保留来源。
- 文本压缩、换受众、语言转换、改图等操作都先修改源 JSON，注意保留数字/单位、图号和避免虚构；再保存新版本与 `revision_diff.json`，而不是用“final2.pptx”覆盖旧稿。
- 图表必须来自已定位的真实文件。指定图中 `visual.asset_path` 可相对输入根路径。脚本等比缩放，不任意拉伸；图注不放来源支持范围之外的结论。
- 当有特定框槽缺失、占位符异常或主题信息不全时，用已有 native layout 的安全文本区域并记录降级；不删除母版或只适配前三页。

## 4. 导出与复核

默认先尝试环境已有的 LibreOffice 从真实 pptx 转换 PDF；找到 `$SOFFICE_PATH` 时使用该程序，找不到时在 `uncertainty` 中明确记录“需用环境 office-renderer 或 Microsoft PowerPoint 打开导出”。**不要凭空安装 Office。**

当缺渲染器，脚本会生成 `slides_preview.pdf` 和逐页 PNG；这是按同一份源计划绘制的预览，标记为 `preview_pdf_not_native_office`，**不是 PPTX 的原生导出**。因此最终 `status=partial`，直到补原生导出。原生转换成功后才把 PDF 标为 `native_export_pdf`。

在 Office 或转换器中最终人工检查：

- 页面总数及固定观众/时长是否相符；一页一个主张、解释顺序可讲；
- 对象上的文字/数字/单位/图号与来源一致，图的作用及限定都写在页或备注；
- 字号可读，文本不溢出或自动缩到过小，图片保持比例，不裁切坐标或图例；
- 模板母版、标题框、主题字体与配色、页脚和页码贯穿全册；
- 备注在正确页面且不只是正文重复；转 PDF 后仍与实际 PPTX 一致。

脚本校验包括：PPTX 可打开与页数、页面文字存在、备注、越界几何、模板绑定、导出记录、证据映射。文件检查不能替代第 2 步来源审查和第 4 步视觉审查。

## 交付结构

```text
deck_vNNN.pptx             真正可编辑演示文件，图表嵌入、备注逐页对应
deck_plan.json            页级内容、来源与版本，可复跑
slide_evidence_map.json   逐页/逐条引用与素材定位
qa_report.json            文件、版面、模板、备注、导出及证据检查
slides_preview.pdf        若无原生渲染：注明备用预览，不冒充 Office 导出
slide_NN.png              预览图
revision_diff.json        编辑前后逐页文本与哈希记录
run_manifest.json         环境、版本、文件哈希和实际渲染方式
result.json               原合同字段 + case_id + summary + sources + limits + 修改
```

## Validation

1. 页数、顺序、主张、数字与单位、图表编号逐项对照输入合同和实际源材料；原图缺失时不画虚构曲线。
2. 每页证据路径、真实页码/图表号、引文与版本核对，文件不存在或页码错位不能通过。
3. 文字、表格、备注仍为原生可编辑对象；指定模板的母版、layout、主题及尺寸保留。多个 PPTX 必须显式区分模板和起始文件。
4. 实际 PPTX 导出的 PDF 页数、可提取标题和字体嵌入检查通过；逐页打开 PNG 检查溢出、遮挡、图注与字号。
5. 修改前后的原件哈希、页/对象 XML、备注、图片及几何对比；未授权页保持不变。
6. 讲稿负责过渡、强调和可备查证据，不重复正文，不把单次观察升级为因果或显著性。
7. 失败、缺失或不确定内容分别说明；技术校验通过不等于科学叙事质量已由人工认证。正式对照由平台执行，不自造分数。

## Failure modes

- 材料或图无法定位：只交付可证实部分，状态 `partial`，不使用数据美观的样式弥补事实缺口。
- 不自动预测新结论、补全数据、选择模型、执行统计检验；这些由来源或对应科研图 Skill 负责。
- 原生 Office 服务超出可控环境时不伪报成功；保留 PPTX、源计划和实际失败日志，指示使用 `office-renderer` 导出。
- 如果超出了展示页数/任务时间或模板缺失而无法同时满足，明确列出冲突，不擅自覆盖用户硬要求。

## 最小示例

`examples/short_talk/` 含自造材料、结果 CSV 和可复审的五页计划；内容是接口示例，不支撑真实科学结论。

```bash
python -B scripts/run.py --input examples/short_talk \
  --plan examples/short_talk/deck_plan.json --output /tmp/slide-demo --no-mirror
```

## 实现与资源

`python-pptx` 创建可编辑 PPTX，`zipfile`/XML 与 `pypdf` 读取真实版本和材料，matplotlib 只用于显式标注的备用预览，缺失 Office 时保持部分状态。采用本项目 existing typography/color/export 规则的思想；没有 vendor 模板、本机私有路径或固定论文答案依赖。

## 定点编辑接口

```bash
python -B scripts/edit_deck.py --input /input --source /input/start.pptx --edits /app/work/edits.json --output /app/output
```

edits.json 格式：
```json
{"edits":[{"slide_index":2,"shape_id":3,"text":"由源材料支持的新表述"}],"evidence":[{"path":"paper.pdf","page":2,"quote":"实际原文引文"}]}
```

slide_index 从1起，shape_id 用 python-pptx 读取实际对象 ID；也可用唯一 shape_name。原生表格可另指定 `cell:[row,column]`（从0起）；备注修改指定 speaker_notes。找不到对象、空操作、越界索引必须失败，不能悄悄编辑其他对象。定点文本替换保留首段/首文本 run 样式；复杂富文本应先分析对象 runs，按原 XML 精修并重新渲染，不能声称保留全部行内格式。不得修改源 PPTX。

新增/重排全页使用 run.py 和完整 deck_plan；--base-deck 编辑完整计划时，未修改页使用 action=keep。可选 `table` 按原 CSV 逻辑记录/列生成可编辑表格，示例与 schema 已包含。

## 依赖与预算

Python 3.10+、python-pptx、Pillow、pypdf、PyMuPDF；Windows 已有 PowerPoint 用 render_powerpoint.py 和 pywin32，Linux 用已有 LibreOffice（SOFFICE_PATH）或环境 office-renderer。备用预览不是 PPTX 实际渲染，缺原生工具保持 partial。不自动安装 Office，不依赖其他本机 Skill。

平台上限900秒、64次模型请求；先保存可用稿和诚实状态，预留原生导出与逐页检查时间。方法参考已下载 sci-presentations；没有预制正式答案或基础 Agent 对照成绩。
