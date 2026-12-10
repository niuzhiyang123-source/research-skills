---
name: slide-template
description: Use when adapting an academic PPTX to a supplied master/layout/template, auditing theme inheritance, placeholder slots, fonts, figure fitting, page consistency and native rendering.
---

# 学术 PPT 模板与格式适配

将实际内容填入实际 PPTX 模板的原生 layout/占位符，检查整册主题继承与统一导出。重点是**格式与继承正确且可编辑**：只改封面不算套用，把模板转成位图不算保留原生母版，缩小到不可读不算适配。

作品入口见 GITHUB_URL.txt；公开访问与版本核验按 [GITHUB_VERIFICATION.md](GITHUB_VERIFICATION.md)，核验失败如实记录。

## Workflow

1. 逐条读原始 output_contract，记录文件名、字段、目标模板、原稿、页数、语言、时长与格式硬约束。
2. 用下面的模板审计和 inspect_deck.py 读取真实对象、图表数据、备注及母版/layout/主题；保留源文件哈希。
3. 将源内容显式映射到目标 layout 与占位符，完成每页来源定位和图表比例计划；内容变更须获任务授权。
4. 从目标模板生成源审内容计划，逐页检查，不因首页合规就声称全册合规。
5. 原生 PPTX 导出 PDF/PNG，按 Validation 核对后按原合同回填 result.json；缺资料、槽位或导出时诚实 partial。

## 0. 输入与输出

- Skill 位于 `/skills/weekly-skill/`，输入为 `/input/case.json`、`task.md`、实际模板、现有 deck、论文或图表。
- `/app/work` 存原始文件副本与模板审计；输出 `/app/output` + `/app/outputs`。
- `result.json` 保留输入 `case_id` 与全部原始 `output_contract` 字段；无法确定项不虚构。
- 提交包只能放文本；实际 pptx/PDF/PNG 是运行产物。

## 1. 先读取真实模板结构

运行：

```bash
python -B scripts/make_plan.py --input /input --output /app/work/deck_plan.json
```

除材料索引外，`run.py` 会生成 `/app/work/template_report.json`。该报告含母版数量、layout 名称/索引、占位符 type/idx 和几何；可用 `scripts/slide_core.py` 的 `template_report()` 单独提取。

真实套用时：

1. 以输入 PPTX 作为 `Presentation()` 母文件，不拿默认 `Presentation()` 覆盖原主题。
2. 将幻灯片的 `role/title/bullets/visual` 对应到正确 `layout_name` 或 `layout_index`，而不是复制一段国外模板样式。
3. 检查标题、正文与图表槽位是否实际存在，记录页数、母版、主题字体、主题色、页脚和页码。
4. 源代码/原始 deck 只作输入，不直接改写。
5. 已有 deck 中无需改的页面与对象保持可编辑；任何内容修改都应有来源而不是再造主题无关的信息。

## 2. 规范适配计划

`templates/deck_plan.schema.json` 约束每页内容与图表来源。另可用 `templates/theme.example.json` 描述**自造演示模板**，用 `scripts/make_template.py` 产出真实可编辑 PPTX 供调试；这不替代平台或单位的实际模板。

在源计划中：

- 为每页明确 `slide_id,role,title,bullets`；已有纠错计划不要删除原备注。
- 指定 `layout_name`，或从真实角色和已有的原生 layout 中选择，不要把占位符 idx 当 layout index。
- `theme` 只设置明确需要覆盖的值。**未指定字体和字号时保留模板原生继承**。不要为每页手工指定不一致的主题色。
- 例外样式写入变更记录与限制，不把格式例外扩散到整册。
- 有多图并列时选实际能容纳的原生多对象布局；缺失则先明确安全分区，检查互遮与界外。
- `visual.asset_path` 来自真实材料，等比缩放，保留坐标轴/图例/刻度。无用图应删，不得通过拉伸填补空白。

## 3. 批量生成与编辑

```bash
python -B scripts/run.py --input /input --template /input/template.pptx \
  --plan /app/work/deck_plan.json --output /app/output --work /app/work
```

在同一母版体系内更新已有 deck 的某几页时，使用 `--template original.pptx --base-deck original.pptx --version v002`，完整计划中未改页标 action=keep。跨模板迁移时，先索引原稿并提取完整源内容计划，再 --template 目标模板生成；此时不传 --base-deck 原稿，否则会保留错误母版。逐页 diff 与 SHA-256 同新 deck 保存；未修改页面文本不被无故重写。

处理规则：

- 优先使用原生 title/body placeholder；没有合资格位时使用安全文本区并记录降级，不删除母版。
- 结构页面保留相对对齐和基线；正文与辅助信息字号有层级，不用无限自动缩小字体解决溢出。
- 模板中有多页/起始 deck 时先读取所有页，不能只处理前三页或首页。
- 内容页超上限必须按研究主线合并，新增页也仍用模板 layout。
- 每轮改图、换字体、换模板保存独立版本，不把 `final_v2` 当版本记录。

## 4. 原生渲染与一致性检查

脚本优先尝试已有 LibreOffice，将 `SOFFICE_PATH` 指向可用程序。若环境提供 `office-renderer`，使用其导出真实 PPTX 的 PDF/PNG，并将文件、命令及版本记录到 manifest。

没有真实渲染器才生成 `slides_preview.pdf` + `slide_NN.png`。它是根据同源计划绘制的**辅助预览**，所以 `native_export=false`、`status=partial`；不能把它标成 PPTX 原生导出或声称模板/换机一致已验证。

最终逐页检查：封面与正文，字号和主题字体，页脚和页码一致性，图表等比与图例可读性，备注是否正确挂页、图片丢失/裁切/母版遮挡。出现跨机替代时记录源字体、实际字体与渲染器版本。

QA 包括原通用文件/证据/导出检查，并额外检查：

1. 原始 `slideMasters/slideLayouts/theme` XML 的 SHA-256 是否在产物中保持不变；
2. 是否存在有效原 layout index，以及本册实际使用哪些原 layout；
3. 显式字号是否低于阈值，源定位/图注的小字号例外单独报告。

脚本报告只提供技术检查，不包含原生 Office 的视觉确认，也不认证任意模板的排版合理性。

## 5. 异常和边界

- 模板不存在/损坏：不要用默认模板伪装“已完成适配”，明确缺少原生输入。
- 缺 body/title 槽：记录 layout 的真实结构，并使用可编辑安全文本区。
- 源图片失效：保留可定位的原文说明和 `uncertainty`，不生成替代曲线。
- 字体缺失：记录实际回退、重新渲染；不把其它字体硬编码为原主题字体。
- pptx 能打开但不可投映：如渲染/尺寸或文字缺失，降级 status 并保留剩余页面，不当完全成功。
- 本任务不负责重写科研结论、生成新的实验结果或验证科研图表本身；可与科研绘图 Skill 串联。

## 示例与实现

```bash
python -B scripts/make_template.py --spec templates/theme.example.json --output /tmp/source_template.pptx
# 将 source_template.pptx 放在输入目录，再调用：
python -B scripts/run.py --input <真实输入目录> --template /tmp/source_template.pptx \
  --plan examples/short_talk/deck_plan.json --output /tmp/template-demo --no-mirror
```

共享 `slide-generation` 的 PPTX/证据/版本/预览内核；`domain_rules.py` 增加母版部件哈希、原生 layout 与显式字号检查。`make_template.py` 可复用文本布局定义生成合法 PPTX 模板；完整流程不依赖本机私有字体或二进制资源进入提交包。

## Validation

1. 目标模板与起始文件均实际可读，不用通用默认样式冒充模板。原始哈希不变；核对所有 master/layout/theme 部件及使用的真实 layout。
2. 逐页原文、数字、单位、图表号、备注和来源对齐；从原稿搬运是格式适配，不允许顺手改科学结论或漏删负面结果。
3. 页数与标题逐页对应合同；检查源图比例、坐标轴/图例、字号下限和目标槽位，不用整页截图代替可编辑对象。
4. 每页检查页脚、页码与目标模板的显示规则；原生部件哈希相同不自动证明页脚已实际显示，仍需逐页预览。
5. PPTX 真实导出的 PDF 页数和可提取标题一致，字体嵌入；检查原生文字范围、图像、表格的遮挡与裁切。备用预览保持 partial。
6. 没有匹配的 layout/槽位要明确失败或声明降级，禁止静默选择别的模板；显式格式例外写入变更记录。
7. 原始 case_id/合同字段保留；不按字段名子串猜值，未完成项保持 partial。平台负责固定对照，不自编分数。

## 源稿读取与槽位接口

```bash
python -B scripts/inspect_deck.py --source /input/source.pptx --output /app/work/source_inventory.json
```

每页可选 `placeholder_map: {"title":0,"body":1,"visual":2}`，数值是目标 layout 的真实 placeholder idx，不是 layout index。角色必须占用不同槽位；找不到显式槽位则报错。有独立图像槽位时保持正文原框，图片在图像框内等比 contain，图注单独预留位置；不裁坐标轴或拉伸。

跨模板迁移按 inventory 中完整文字、表格原字符串、图片哈希、原生 chart 数值与备注构建目标内容计划，逐项对照，必要时用原生 PPTX 工具保留图表/复杂组对象。不能把本工具未覆盖的 SmartArt/动画/复杂富文本扁平化后谎称全编辑；缺支撑能力明确部分交付及原件定位。inspect_deck 仅索引，不自动重写科研内容。

## 依赖与预算

Python 3.10+、python-pptx、Pillow、pypdf、PyMuPDF；Windows 已有 PowerPoint 用 render_powerpoint.py 和 pywin32，Linux 用已有 LibreOffice/SOFFICE_PATH 或实际 office-renderer。缺工具不安装 Office，保留真实错误和 partial；所有必要代码随包，不要求其他本机 Skill。方法参考已下载 sci-presentations。

平台900秒、64次模型请求；先保存可编辑稿和诚实状态，预留真实导出与整册检查时间。提交资源仅 UTF-8 文本，PPTX/PDF/PNG 在运行时生成。
