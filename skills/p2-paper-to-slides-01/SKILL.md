---
name: paper-to-slides
description: Use when converting a paper or research report into an editable slide talk with a defensible mainline, page-level evidence locators, original figure references and non-duplicative speaker notes.
---

# 论文转学术汇报

执行“研究问题—方法—证据—局限”的结构性转写，交付可编辑 PPTX、逐页来源表、讲解备注与版本记录。保留原文结果与适用范围，不因页面需要补造概念图、案例、数字或结论。

公开作品入口在 `GITHUB_URL.txt`；核对公开性与版本时按 [GitHub 核验说明](GITHUB_VERIFICATION.md) 访问实际作品，失败如实记录。制作 PPT 不依赖 GitHub。

## Workflow

1. 逐条读取原始 output_contract，记录准确文件名/字段、听众、时长、硬页数、语言、指定模板与编辑范围。每项放入页级计划；脚本默认文件名不是合同要求的替代。
2. 实读全文、图表与图注，建立论文主线、本文/前人结果区分及缺失信息清单。
3. 按下述接口写页级计划，先确定每页唯一主张，再选证据、图表与备注；不能先套页数再编内容。
4. 使用真实模板与原生占位符生成可编辑 PPTX，保持母版、主题和画布。已有演示只修改授权页。
5. 从真实 PPTX 导出 PDF/PNG，逐页检查阅读顺序、图表、引用、字体与溢出，再更新计划并重导。
6. 完成 Validation，再按原契约回填 result.json；必填字段、关键证据或真实导出未完成时保持 partial/blocked。

## 运行约定

当前 Skill 路径 `/skills/weekly-skill/`；材料从 `/input/case.json`、`task.md` 和原始附件读取。工作空间 `/app/work`，最终生成文件和真实预览在 `/app/output`，同写 `/app/outputs`。`result.json` 保留全部原 `output_contract` 字段、`case_id` 和真实状态。

## A. 论文和各图先建可查索引

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
python -B scripts/make_plan.py --input /input --output /app/work/paper_deck_plan.json --max-slides 8
```

`make_plan.py` 只做材料定位草稿，必须自行阅读真实材料并审改；不能让它直接表示论文已经转化完成。

读取 PDF 的实际文字、页码、图和图注；页级引文使用 `path + page/section/figure/table + quote`。加密、乱码、扫描 OCR 或切图失败时必须保留缺口。前人文献结果和本文结果要分开，综述与比较协议与实验论文不要混同。

形成 `paper structure` 于 `/app/work/paper_structure.md`：核心研究问题、主要贡献、研究设计、每项关键证据及所在图表、适用条件与限制。页序从这个主线生成，而不是把 Abstract、1.1、1.2 等段落逐块搬入幻灯片。多个结果无效地拼在一页时拆成不同主张或只保留最关键证据。

## B. 逐页计划

字段与计划文件同 [deck_plan.schema.json](templates/deck_plan.schema.json)，`examples/short_talk/deck_plan.json` 为自造五页样本。

每页：

- `role` 用 `problem/method/result/limitation/conclusion` 或材料实际类型对应的英文短标签，避免仅用 `page_1`；`paper_type` 明确 `research/review/...`。
- `title` 是本页要传达的、由来源支持的判断；不只是泛泛的 `结果`。不擅自把支持性材料说成主结论。
- `bullets` 控制在一页能讲清的层次，一般不多于 6 点。保留原始单位、有效数字、误差条件、前提和措施定义。
- `evidence` 绑定具体原图、表、章节或数据，使用 `source_id,path,locator,quote`。引用编号和图注跨页要一致。
- `visual` 记录抽取的真实图片位置、来源 ID 与必要条件。没有取得原图就保留源定位和限制，不以占位图或示意图代替原实验结果。
- `speaker_notes` 包括 `narrative`、`transition`、必要的 `backup`。备注讲逻辑/过渡/补充证据，不照抄页面要点，不编造报告者或研究结果。

保留总结页不等于把摘要放回最后一页。必须至少总结实际材料给出的证据边界和能支持的结论。页数上限由 `max_slides` 与输入合同控制，超出即失败。

## C. 按真实模板生成并保留版本

```bash
python -B scripts/run.py --stage auto --input /input \
  --plan /app/work/paper_deck_plan.json --output /app/output --work /app/work
```

仅有一个输入 PPTX 时可识别为模板；多个 PPTX 必须显式选择，不能把起始演示误当模板。可从输入识别 PPTX 模板，用原有母版和原生 layout 填页面；或 `--template /input/template.pptx` 显式指定。不要覆盖源模板，或为了放更多内容压成不可读的字号。

模板里的示范页不是当前论文证据；新建汇报保留原生母版/layout/主题并清除副本中的示范页。已有 deck 的编辑须显式传 --base-deck，计划覆盖全页；未授权改动的页面标 `action: keep`，保持该页 XML/备注/图片与几何，最后核对逐页差异：

```bash
python -B scripts/run.py --input /input --plan /app/work/updated_plan.json \
  --template /app/work/original.pptx --base-deck /app/work/original.pptx \
  --version v002 --output /app/output --work /app/work
```

## D. 实际渲染与双重校验

优先用环境提供的 `office-renderer` 或现有 LibreOffice/PowerPoint 从真实 PPTX 导出 PDF/PNG。找不到 `soffice` 时可设置 `SOFFICE_PATH`。不假定二进制工具一定存在，不联网安装大型办公套件。

若渲染缺失，本脚本输出的 `slides_preview.pdf` 与逐页 PNG 来于同源计划，是**备用预览**。结果与 manifest 必须注明 `native_export=false`、`status=partial`，不能把这份 PDF 当 PPTX 的真实导出。

最终用实际 Office 渲染查看：长标题是否换行破坏版心，图例与坐标是否被裁，字体是否被换导致不一致；套用的母版、页脚和配色是否贯穿全册，备注是否落在正确页和不过度重复正文。

共 12 项自动检查：文件和页面、标题内容、备注存在性、几何、模板绑定、渲染记录、来源回看，以及论文主线覆盖、备注重复、论文到页映射。**科学叙事质量必须通过真实源审读与视觉检查，不能用文件名存在代替。**

## Validation

1. 论文问题、方法、关键证据、结论与限制形成主线；综述按证据组织，不伪造实验流程。标题是本页可支持的判断，不能把相关性、单次观察升级为因果或显著性。
2. 每页按路径、页码/图表号和逐字引文核对来源；路径不存在、页码错位、源版本冲突均不能通过。每个数字与单位逐项回到原图表，缺口保留，不按合同字段名猜值。
3. 图表对象、编号、图注和条件一致；示意图、本文实验、前人结果分清。不能用装饰图替代缺失实验图。
4. 原生 PPTX 中标题、正文、表格及备注可继续编辑。指定模板的原始母版/layout/主题/画布保留；页数、听众、时长符合实际输入。
5. 备注提供过渡、强调与问答证据，不重复正文；图像引用同时进入页脚和证据表，图表复杂时在备注解释。
6. 实际导出的 PDF 页数与 PPTX 一致，每页标题可提取，字体确有嵌入；打开每页 PNG 检查遮挡、表格字太小、图片变形、图注错位与缺字。原生文字溢出必须修复，不能只靠矩形未越界就判通过。
7. 编辑后对照原件与版本 diff；变更须限于授权页。未知合同字段由 Agent 按任务语义填写，未填时标 partial；平台负责正式对照，不自行编造增益分。

## Failure modes

输出结构见 `README.md`，含 PPTX、PDF/PNG、`deck_plan.json`、`slide_evidence_map.json`、`qa_report.json`、`revision_diff.json` 和 `run_manifest.json`。

- 论文主体可读而个别图不可提取：partial，保留正文与定位并解释缺图，不凭空绘图。
- 全文不可读：返回退出码 2，不能凭文件名或领域标签写科普 PPT。
- 无模板：使用通用可编辑默认母版，明确没有机构模板合规性认证。
- 模板缺不均占位符：保留其它母版和 slot，采用安全文本区域并记录降级。
- 生成失败：退出码 1 并保留已有来源表和可读错误。
- 页数/模板/论文内容三者冲突：先按固定硬页数整合主线，不能增加虚构页或用小号字塞满页面。
- 本 Skill 不做新实验、统计推断或论文正文改写。图表需要新数据时交给拼接的数据图 Skill，新增结论明确不能凭空补写。

## 最小调用与实现

```bash
python -B scripts/run.py --input examples/short_talk \
  --plan examples/short_talk/deck_plan.json --output /tmp/paper-talk --no-mirror
```

所有示例材料均为自造示范，没有固定案例或平台截图。底层复用本项目 `slide-generation` 的 PPTX/来源/布局/导出组件，并增加 paper narrative role 审查、讲稿分离和页级论文映射。全部脚本自包含。

## 可编辑源表与渲染接口

页级 `table` 可指定 `{"path":"results.csv","rows":[2,3],"columns":["model","rmse"]}`。rows 为含表头、从 1 开始的 CSV 逻辑记录行号；渲染后是 PowerPoint 原生可编辑单元格，保留原字符串，逐格来源和哈希进入 slide_evidence_map。不要把不同量纲改成同一指标，也不从表格自动推断显著性。

原生导出支持现有 LibreOffice（SOFFICE_PATH）或 Windows 已安装 PowerPoint（随包 `scripts/render_powerpoint.py`，仅 Windows 分支需要 pywin32）。Linux 不需要 pywin32。环境 office-renderer 若有不同接口，先发现实际命令并使用它导出当前 PPTX，再更新 result 与预览检查。无可用原生工具时备用预览保持 partial；禁止把从计划另画的 PDF 说成 PPTX 导出。

## 执行预算与依赖

平台上限 900 秒、64 次模型请求；先保存源文件、证据映射与诚实状态，预留真实导出和逐页检查时间。Python 3.10+、python-pptx 1.0+、Pillow 10+、pypdf 4+；LibreOffice PDF 转 PNG 可用 PyMuPDF，备用计划预览按需使用 matplotlib。全部必要脚本随包提供，不依赖其他本机 Skill。方法借鉴已下载的 sci-presentations（MIT 方法论），不宣称为其完整分发或官方背书。
