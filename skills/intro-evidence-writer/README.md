# Intro Evidence Writer — 成稿优先修订

默认按SKILL.md从实际材料完成章节和任务要求的最小证据交付。先保存完整可编辑稿件，再复核文献综合、空白推导、贡献对应和具体作者问题。下述job接口是可选的逐句机器核验路径，适合确需精确定位或批量检查的场景。任务只要求章节时，无需把全部写作动作转换为大份JSON后才能交稿。

成稿判断参考 references/composition-review.md。该流程受本机ARS的论证构建、起草与可行动评审方法启发，按本题范围重新组织；没有复制或捆绑ARS运行时。直接流程与工具流程均需保留原case_id并遵守实际output_contract，不能把本包audit.json当成正式结果合同。

用于引言和相关工作起草/修改的证据工作流，支持中文、英文及任务要求的其他语言。Agent阅读真实材料、分组综合并写稿；脚本验证引用、来源、空白前提和贡献归属，导出完整可编辑Markdown。Python3.9+标准库；直接核对PDF时可选环境已有PyMuPDF，不会自动安装。没有账号、网络或其他全局Skill硬依赖。

## 调用

入口为SKILL.md，可请求“使用intro-evidence-writer，按给定材料写引言与相关工作，提供文献比较和空白—贡献证据对应”。目标是稿件，比较表和核验报告是附属证据。

在本目录执行虚构教学示例

```sh
python -B scripts/intro_workflow.py --root examples --job examples/job.json --out ../intro-example-run
```

平台上使用实际路径，例如

```sh
python -B /skills/weekly-skill/scripts/intro_workflow.py --root /input --job /app/work/job.json --out /app/output/intro-run
```

--out是原输入目录外的全新目录。退出码0为本工具检查通过，1为结果已保存但有待确认项，2为输入/调用错误。重跑用新目录。正式case_id与output_contract来自实际任务，不能用本例覆盖；本工具的audit.json不是正式result.json合同。

## job.json

| 字段 | 含义 |
|---|---|
| case_id | 原始任务标识 |
| sources[] | id、file为相对--root的真实原始材料，role说明来源身份；可附sha256。文献保留title/authors字符串数组/year，可附DOI、URL、type、container-title。未知元数据保持空值并列入问题表 |
| groups[] | id、title、basis。按实际问题、假设或方法路线分组，写清理由 |
| cards[] | 每篇的id、source_id、group_id、problem、method、setting、evaluation、finding、limitation及evidence |
| sections[] | id、title，按任务规定的实际章节顺序，不强制四个标题 |
| paragraphs[] | id、section_id、有序sentences数组；joiner默认空格，中文段内可设为空字符串 |
| required_sources[] | 可选，任务明确要求必须覆盖的文献source_id |
| excluded_sources[] | 可选，source_id、reason，说明不在当前写作范围内的原因；不能排除任务必需文献 |
| original_draft | 可选，file、sha256，为真实旧稿生成修改差异，不虚构历史 |
| writing_scope | 仅当实际任务限制写作范围时使用，含 required_roles、reason、task_evidence。默认检查完整引言的四类内容 |

source.role为literature、context、own_method、own_result、own_plan或search_log。角色须依据任务与实际材料确认，不能根据文件名推断。只有own_result能支持本文实测贡献；不能把literature的结果记成自己的。计划和已定义/实现的方法也分开记录。

如果任务明确只要求相关工作，可提供 `writing_scope`，例如 `required_roles: ["synthesis"]`。reason解释实际范围，task_evidence按下节的原文锚点格式引用可读任务说明，该来源须列入sources且role为context。脚本会回读任务短引，空角色列表、无依据或错位置的范围声明会报错。required_roles可选择background、prior_work、synthesis、gap、contribution，任务要求的全部角色都应列出。字段只控制内容覆盖检查，所有实际句子仍执行原有证据、引用、空白与贡献检查。任务范围语义由Agent对照原始任务确认。

每次运行新增 `manuscript-map.json` 和 `author-issues.md`。前者包含原case_id、句子ID、段落/章节ID、零基左闭右开的Unicode字符范围、最终文本、检查状态及已回读的证据。偏移以UTF-8解码后的字符计算。后者保存具体待核句子和问题，供作者逐项处理。它们为核验和继续编辑服务，主交付仍为完整可编辑稿件。`audit.json`的passed仅代表本工具检查范围，正式result.json按实际output_contract填写。

### 原文锚点

evidence为数组，每项含source_id、quote、location，并选一种实际定位方式

- UTF-8文本使用一基闭区间lines=[起行,止行]。
- JSON使用pointer定位到文本字段。若指向段落对象，必须提供真实paragraph_id，匹配其id/paragraph_id/xml:id，默认text字段或用text_field指定。对象已有source_id时必须对应论文。不能修改源文件来满足校验。
- PDF使用实际一基物理页page，由环境已有PyMuPDF读取。无法解析时记录限制，利用允许的真实解析结果并保留原页关联，不声称自动OCR成功。

location进一步写章节、图表/公式编号、行列或具体段落。原文短引只折叠空白匹配，保存原字符与文件哈希。JATS段落ID不能标为PDF页。表格/图像只读到题注时不能臆测像素或底层数据。

### 文献卡片与比较

limitation包含status、text和必要evidence。status为reported/not_reported/unavailable/not_applicable，reported必须有本篇原文短引；其他状态记录具体阅读范围及原因。card.evidence支撑问题、方法、场景和发现，不能拿另一篇的限制补到本篇。

evaluation保留实际数据/评价条件；不清楚就写not_reported。需要定量比较时采用字段dataset、split、metric、metric_direction、protocol，它们须可对应同一条件，并保留来源。数据、指标、方向或协议不同不直接排名。量化结果放在finding并逐项核对对象、数值与单位。相同表格字段并不自动证明科学可比性。

### 句子与论证链

每个sentence包含唯一id、完整text、kind、citations数组及所需来源。text直接组成成稿，不是待填模板；脚本不会替Agent写正文。

kind为background、prior_work、synthesis、gap、contribution或transition。实质论断需要原文证据。transition只能承接结构，不能把无来源的事实藏在其中。引用采用可编辑Pandoc键，例如[@a; @b]，必须与citations=['a','b']一致；多篇共引须各有相应证据。最终目标格式由实际CSL/BST或任务要求生成，脚本不冒充完成全部APA/GB/T排版。

- synthesis写card_ids、comparison='descriptive'或'quantitative'及reason。至少比较两篇实际文献，从卡片继承证据。reason说明比较轴与科学取舍，不能只是说“综合了两篇”。定量比较需同一完整评价条件。
- gap写premises为卡片ID、gap_type、scope、scope_text与reason。gap_type为reported_limitation/reporting/inconsistency。reported_limitation的前提必须是已报告限制，not_reported不能充当方法无能力的证据。reporting仅表述当前材料信息不足；inconsistency须不同来源且检查实际条件。
- scope为provided_corpus或documented_search。scope_text须实际出现在成稿中，写明归纳范围；后者还要有search_log原文定位。两篇给定材料或有限检索不能支持全局首创/无人研究的断言。
- contribution写stage、addresses和alignment_reason。stage为planned/implemented/measured，对应own_plan/own_method/own_result；planned应在正文明确未来或计划。addresses引用真实gap句子ID，alignment_reason解释如何回应。性能胜负等实测措辞需要本文结果证据。
- 条件/限定有风险时记录conditions或具体reason，解释如何保留原意。工具仅提示限定线索，不能代替语义核对。

所有实质句子均应登记，不能漏掉无引用的背景断言。材料不足时交付真实部分成果与作者问题，不能把需要确认的贡献改成unsupported事实以追求完整。未解决的空白会传递影响依赖它的贡献判断。

## 输出

| 文件 | 内容 |
|---|---|
| manuscript.md | 完整章节结构和通过检查的文字；疑点句以明确AUTHOR QUERY注释留位 |
| proposed.md | 所有原候选句，供编辑和作者确认，不冒充无疑点清稿 |
| comparison-matrix.md | 路线、问题、方法、条件、发现与限制对照 |
| argument-map.md | 空白范围、前提卡片、贡献阶段和本文证据位置 |
| evidence-matrix.json | 原写作输入、元数据、来源和完整论证链 |
| references.json | 文献及实际引用源的CSL-JSON中间库，作者按原记录的literal保留，未知年份不编造 |
| audit.json | 来源哈希、引用/卡片/句子问题、覆盖、缺少部分与具体已定位证据 |
| revision.diff / revision-source.json | 只有提供真实original_draft时产生，保存旧稿到实际清稿的差异与原哈希 |

比较表和证据JSON可能含待复核候选，需结合audit问题表判断，不是独立真值。正式交付按实际合同保留所需产物。Word/TeX请从同一正文和引用库生成，检查实际渲染/编译，不把Markdown或提纲当作任务要求的最终Office稿件。

## 边界与复核

检查内容为原文存在、引用绑定、元数据缺项、限定线索、选定数值、来源角色与论证链接。它不能自动证明科学主张、分组、空白或贡献正确，也不能确认作者/DOI真实存在。元数据需根据给定库或允许的官方记录核对；引用某篇不等于它支持整段内容。

单个数字在短引中出现也不保证单位、对象与比较方向正确。检查完必须逐句回读。绝对创新/最优措辞进入作者复核，优先缩小为有证据的范围。缺文献、缺本文方法/结果、库为空、格式未知、源内冲突、原文不可读分别说明，不能补造。核心不联网、不做无关求解/作图，不自动安装大依赖。

examples为虚构研究素材，两篇文献、两条路线、一个有限范围空白及本文方法/合成结果。它说明接口，不是正式案例或真实实验。正式三个案例和对照由平台提供。v1.0由本项目新编，来源检查借鉴本机paper-notes/nanopub/citation工具并自包含，未捆绑其他Skill或第三方论文。维护时保留实际失败输入和回归结果，不按自报得分扩张规则。
