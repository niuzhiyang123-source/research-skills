---
name: talk-structure
description: Use when organizing an academic talk for a specific audience and time budget, choosing page-level claims and evidence, writing non-redundant narration, and preparing source-backed Q&A plus an editable PPTX.
---

# 学术汇报内容组织

把已有研究材料组织为**目标明确、听众合适、时间可执行、证据可追溯、能接问答**的报告。控制取舍与讲解顺序，不按论文目录机械搬页；基于已有素材，不增加虚拟实验或成果。

公开作品入口在 GITHUB_URL.txt，按 [GITHUB_VERIFICATION.md](GITHUB_VERIFICATION.md) 核对匿名访问及公开版本。

## Workflow

1. 逐条读原始 output_contract，记录准确文件名、字段、受众、时长是否含问答、硬页数、模板、语言及可修改范围。
2. 实读已有内容与图表，按目标和受众列纳入/舍弃的证据、理由与支持页；不按论文目录自动搬页。
3. 写完整源审计划，明确逐页唯一主张、来源、讲解与过渡，以及问答已知/未知边界。
4. 审查时间闭合与内容密度后生成，使用真实模板和原生对象，导出实际 PPTX 的 PDF/PNG。
5. 按 Validation 对源、逐页预览、讲稿与问答做核对，最后按原合同填 result.json；缺项保持 partial。

## 输入与交付

在 `/skills/weekly-skill/` 执行。读取 `/input/case.json`、`task.md`、实际论文/结果/图表/PPTX 模板或起始 deck，以及任务固定的受众、时长和页数。`/app/work` 存材料索引与源计划，`/app/output` 与 `/app/outputs` 存最终文件。

除可编辑 `deck_vNNN.pptx`、PDF/PNG、来源表和版本 diff 外，额外交付：

- `talk_structure.json`：目标、听众定位、逐页角色与讲述路径；
- `content_selection.json`：纳入/舍弃内容的依据、来源和取舍理由；
- `timing_plan.json`：全页秒数、问答秒数、剩余切换时间；
- `qa_cards.json`：问题、短回答、来源和所支持页面；
- `qa_report.json`、`run_manifest.json`、`result.json`：检查、实际渲染器、版本和原合同。

## 1. 定义目标与真实约束

原材料索引：

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
```

必须确认而非猜测：指定听众/职务与其先验知识、报告目的、讲述时长（是否含问答）、页数上限、模板、让听众最终理解或决定什么。

在源计划写：

- `report_goal`：本次报告的可核查目标与听众可通过哪些信息检验；
- `audience_profile`：`role`、`prior_knowledge`、`concerns`、`terminology_scope`。组会、答辩、评审不能机械共用术语深度和铺垫长度；
- `selection_policy`：为什么优先这些证据；
- `inclusions`：源 ID、目的和支持页；
- `exclusions`：舍弃/降级内容及理由。如果缺失材料导致未知，写待补证据而非用常识补齐。

组会可先讲方法与进度风险；答辩突出原创性与验证；评审优先说明证据支撑了哪个结论。这些是组织策略，不替代任务与论文本身。任何事实仍读实际 PDF/源表；缺图、乱码、加密、图表无法定位时保留对应的 partial 记录。

## 2. 页级主张、证据与时间

每页包含 `slide_id/role/seconds/title/bullets`，标题为一个主张，支撑该页的 `evidence = [{source_id,path,locator,quote}]`。论文数值、指标定义、误差、图号和适用条件不可按印象改写。

采用具体材料所需的骨架，例如：

问题/争议 → 比较条件 → 方法 → 核心证据 → 结论与边界。

页序必须服务听众而不是复制 Abstract/Introduction/Methods/Results 的标题顺序。每页一般只保留一个主张和有限要点，避免把完整实验细节塞进主页面；必要时将附录证据写入 `backup` 或附设源绑定的备用页，仍遵守页数上限。

`seconds` 每页必须为正，`duration_minutes` 是输入给定的时段预算（不是实测演讲时长），`qa_seconds` 预留问答。脚本验证：

$$
\sum_i \mathrm{seconds}_i + \mathrm{transition\_seconds} + \mathbf{1}_{\mathrm{includeQA}}\mathrm{qa\_seconds} \leq 60 \times \mathrm{duration\_minutes}.
$$

超时先缩短讲解或合并次要页，不能默默突破硬时间。将切换/暂停余量计入 planning，不能用零秒页伪装符合预算。

在 `speaker_notes` 中分别写：

- `narrative`：本页怎么讲、强调哪一点，与 page bullets 有实质区别；
- `transition`：为什么自然切到下一页；
- `backup`：遇到追问时回到哪个证据，引用 `q01` 等问答卡 ID；
- `uncertainty`：如需，明确数据未知和原结论的适用范围。

## 3. 有源问答预演

`q_and_a` 每一张卡有 `id/question/short_answer/evidence/supporting_slide_ids`（规范见 `talk_plan.schema.json`）。问题围绕真实可能被追问的机制假设、数据/切分、比较口径、限制与复现条件生成。

`short_answer` 是可现场说的短口径，证据必须来自真实 `path + locator + quote`。回答内容只到材料能支持的程度：

- 没做显著性检验，不把两个数值差写成显著改善；
- 只有一次验证，不编造外部可重复性；
- 未提供实施细节，回答“需要哪份源材料才能确定”，而不是补造模型或样本。

只写虚构 FAQ 名而没有证据的回答不可标为完整。未知卡可标 `unknown=true`，仍需真实说明缺什么，来源引用材料本身的缺失陈述。很多期望问题并不能从一篇材料得到答案，应记录为明确未知而不是生成专业外观答案。

## 4. 先生成组织卡，再编辑 PPT

不需要 PPTX 时也能先检查和交付组织结果：

```bash
python -B scripts/domain_rules.py --input /input --plan /app/work/talk_plan.json --output /app/output
```

再按同一计划生成/编辑可编辑 deck：

```bash
python -B scripts/run.py --input /input --plan /app/work/talk_plan.json \
  --template /input/actual_template.pptx --output /app/output --work /app/work
```

修改已有 deck 增加 `--base-deck /app/work/original.pptx --version v002`，同时保存原先文件和逐页 diff。模板未被提供时用默认母版，但如实标记没有符合某单位模板的证明。

原生导出优先现有 LibreOffice/`SOFFICE_PATH` 或环境 office-renderer。无原生渲染时输出标明的计划预览 `slides_preview.pdf` 与逐页 PNG，`status=partial` 且 `native_export=false`，不以此冒充 PPTX 原生渲染。最终仍须打开实际 PPTX/PDF 检查承载正文、模板字体、每页备注、图片比例和可读性。

## 5. 验收与不适用

自动检查：PPTX 可编辑与页数、标题、备注存在、几何、模板绑定、导出记录、来源回看，以及目标听众、时长预算和问答证据。另核对取舍 reason 能回到源材料，备用的问答页没有脱离原数据。

- 源数据缺失：只组织已有部分，识别最小补充材料；不补造实验数据或文献。
- 数字/图号冲突：列出原文件冲突，保留待核状态，不静默任取一个版本。
- 时长/模板/信息优先级冲突：先满足实际硬约束并调整内容，在限制中记录不能同时满足的部分。
- 原生 Office 不可用：保持 PPTX 与计划交付并明确缺失渲染，不虚构软件安装。
- 本 Skill 不负责新研究、论文逐字改写、统计推断或 new plot；可使用相邻科研绘图 Skill 的真实产物及来源映射。

## 自造最小示例

```bash
python -B scripts/domain_rules.py --input examples/short_talk --plan examples/short_talk/talk_plan.json --output /tmp/talk-plan
python -B scripts/run.py --input examples/short_talk --plan examples/short_talk/talk_plan.json --output /tmp/talk --no-mirror
```

五页共220秒、问答60秒、切换10秒、预留10秒，共300秒。三条问答的原句都可回看（显著性、外部效度、采集/训练缺口），不是凭空 FAQ。全部数据自造且与结果固定案例无关。

## Validation

- 检查受众、报告目标、先验知识、关注点和术语范围对应本次输入，不能只换一个 audience 标签而不改变铺垫、重点或问答。
- time_budget_includes_qa 明确总时段是否含问答，默认 true；逐页 seconds、transition_seconds、qa_seconds 只计一次。不能用负值、NaN 或缺失时长伪造余量；计入部分不得超过 duration_minutes*60。时间为计划估计，不能宣称实测排练保证不超时。
- 纳入项指向有效 source_id、slide_id 和目的；舍弃项注明理由，不能删掉导致结论反转的条件/负面结果。
- 主张、数字、图表号与单位对照实际材料；页码错位、缺文件、引文不存在不能通过。讲稿讲过渡、限定与备查证据，不重复正文。
- 每张问答卡有来源与支持页；答不出的说明 unknown 和缺项，不靠常识补实验参数，不让 unsupported answer 变成 complete。
- 确认原生模板/master/layout/主题、可编辑文本与表格、页数和未修改页；打开真实导出，检查字体、文字溢出、图注与截图裁切。技术通过不能替代科学审读。
- root case_id 与原合同一致；未填字段、资料缺失、渲染失败分别记录。平台执行固定对照，不自造增益和评分。

## 运行依赖与预算

随包已有严格来源、原生模板及 Python 导出组件。Python 3.10+、python-pptx、Pillow、pypdf、PyMuPDF；Windows 现有 PowerPoint 可用 render_powerpoint.py（需 pywin32），Linux 用已有 LibreOffice/SOFFICE_PATH 或实际环境 office-renderer。缺原生工具保持 partial，备用计划预览不冒充 PPTX 导出。所有依赖与代码自包含，不要求其他本机 Skill；方法参考已下载的 sci-presentations。

900秒、64次模型请求上限；先保存诚实的可用稿与计划，预留真实导出、时间核对和逐页预览。数据与图只读源材料，报告组织不负责产生新实验。
