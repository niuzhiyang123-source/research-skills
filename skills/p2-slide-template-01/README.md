# slide-template

Native master/layout adaptation, placeholder-slot mapping, typography, consistent editable decks and rendering evidence. Task `ppt-710fbc72`.

## 输入/输出

输入：实际 `PPTX` 模板、可选现有 deck、论文与素材、`case.json/output_contract`。

完整输出包括可编辑 deck、逐页证据表、主题/layout 报告、PDF/PNG 预览、QA、版本 diff、运行 manifest、合同完整 `result.json`。保留输入副本，不改原模板。

## 调用

```bash
python -B scripts/run.py --input /input --template /input/template.pptx \
  --plan /app/work/deck_plan.json --output /app/output --work /app/work
```

- 先用 `make_plan.py` 建立索引；真实内容经源审查填入 `deck_plan.json`。
- 用 `layout_name` 或真实 `layout_index` 选择原生布局。未指定文字字体/字号时继承模板。
- 更新原稿使用 `--base-deck` 与递增版本号，输出 `revision_diff.json`。
- 原生导出优先 `SOFFICE_PATH` / 环境 office-renderer；否则保留明确标注的备用预览与 partial 状态。
- 详情见 [SKILL.md](SKILL.md)。

## 母版一致性审计

`domain_rules.py` 对原始与输出的 `ppt/slideMasters/*.xml`、`ppt/slideLayouts/*.xml`、`ppt/theme/*.xml` 分别计算 SHA-256。检测到改变则报告 fail。其它检查包括实际使用 layout、合法槽位、显式字号和文本越界；最后仍应通过真实 Office 渲染检查图片裁切、换字体和全册一致性。

## 可编辑示例模板

`templates/theme.example.json` 是自造的 16:9 母版与两种原生占位符布局。它仅为接口演练：

```powershell
python -B scripts/make_template.py --spec templates/theme.example.json --output /tmp/source_template.pptx
# 把生成的 PPTX 与 examples/short_talk/ 的内容放在自己的输入目录中
python -B scripts/run.py --input <该输入目录> --template <该输入目录>/source_template.pptx `
  --plan examples/short_talk/deck_plan.json --output /tmp/template-demo --no-mirror
```

不把这份自造模板当作任何单位的官方模板，也不用默认值覆盖实际模板的母版和主题。

## 依赖与验证

`python-pptx` 为主要编辑依赖，`pypdf/Pillow/matplotlib` 用于文档与预览处理。原生 Office 缺失时不伪报导出成功。源图像缺失、槽位不足、加密 PDF 和页数超限分别写入实际异常。

本地通过自造 PPTX 模板执行了实际母版/布局检查；输出 detail 见 `qa_report.json`，不以文本自述补充平台分数。

本版本复用已验证的 Python 原生导出、来源与模板组件；支持 placeholder_map 显式槽位和 inspect_deck.py 实际对象索引。跨模板迁移不将原稿作为 --base-deck，避免保留旧母版。Windows pywin32 为可选依赖；Linux 用现有 LibreOffice/office-renderer。公开核验入口 GITHUB_VERIFICATION.md。


## v2 原稿原生适配

有原 PPTX 时：run.py --input /input --source-deck /input/source.pptx --template /input/template.pptx --plan /app/work/adapt_plan.json --output /app/output --work /app/work。

原页完整映射，显式 master_index/layout_index/placeholder_map；object_map 以源 shape_id 对应目标 placeholder_idx，可保留原生图表及其工作簿、表格、图片和备注。native_adapt.py 负责原生对象关系链和唯一部件名，format_rules.py 检查继承字号、槽位、标题交叠和合同类型。支持范围、复杂对象限制及示例计划见 SKILL.md；原生动画/跨页超链接需实际适配，不能虚报支持。所有源稿、模板和运行二进制均留在工作/输出目录，不进入提交包。
