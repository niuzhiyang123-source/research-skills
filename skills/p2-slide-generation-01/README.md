# slide-generation

Editable scientific PPT generation and source-bound revision from actual materials. Challenge `challenge-6ad93034`.

## 端到端流程

```bash
python -B scripts/materials.py --input /input --output /app/work/material_index.json
python -B scripts/make_plan.py --input /input --output /app/work/deck_plan.json --max-slides 8
# 人工/Agent 逐页审读源材料后，将草拟计划改为源审计划
python -B scripts/run.py --input /input --plan /app/work/deck_plan.json \
  --output /app/output --work /app/work
```

默认自动发现输入 PPTX 模板，保留母版与布局继承关系。修改原稿时增加：

```bash
--template /app/work/source.pptx --base-deck /app/work/source.pptx --version v002
```

`--base-deck` 提供真实的逐页 diff 对象；输出另存为新版本，不覆盖原稿。所有输入素材、输出合同和硬页数要求都取实际 `case`，不复制自造示例。

## 产物

- `deck_vNNN.pptx`：可编辑 PPTX，使用原生 master/layout，文字、图、表格和备注可修改。
- `deck_plan.json`：页级主线、标题、项目符号、引用和备注计划。
- `slide_evidence_map.json`：每页来源、原图/表定位、引文回看情况与源文件哈希。
- `slides.pdf`：仅原生 Office 转换成功时输出。
- `slides_preview.pdf` / `slide_NN.png`：缺 Office 时同源计划的**备用预览**，明确不是原生导出。
- `qa_report.json`：文件、备注、几何、模板、导出与引文检查。
- `revision_diff.json`：变更页面、原/新文本和 deck 哈希。
- `run_manifest.json`、`result.json`、`/app/outputs` 镜像。

## 科学内容与版式边界

标题应是一页的主张，不能只是 `Results` 或整段论文。内容改变仍须保留原数字、单位、图号、误差与限定；不替论文虚构新结果、显著性或实验信息。讲稿负责解释、过渡与补充证据，不复述页面内容。

图片使用输入中的真实图切图/图表导出；等比缩放，不以装饰图甚至随手生成的曲线代替。缺图时记录缺口。`material` 越难读越需明确未解析部分，而不是依赖文件名猜测科学领域。

## 示例（自造）

```bash
python -B scripts/run.py --input examples/short_talk \
  --plan examples/short_talk/deck_plan.json --output /tmp/slide-demo --no-mirror
```

`examples/short_talk/` 是自造的五页试验接口：RMSE 9.8 和 8.4、数据切分限制与页级证据均可直接核对；它不是正式赛题或真实发现。

## 环境

必需：Python 和 `python-pptx`；材料解析按需使用 `pypdf`、Pillow。预览回退依赖 matplotlib。原生导出使用已有的 LibreOffice/`SOFFICE_PATH` 或环境 `office-renderer`。无渲染服务时不联网安装，输出可信的部分状态。

## 本地真实验证

已运行自造五页案例：生成 `deck_v001.pptx`、预览 PDF 和 5 张 PNG；文件可重新读取，标题逐页检查、备注、几何、模板绑定和引文回看通过。无 Office 时导出项为 warn，结果状态 partial。详情见运行输出的 `qa_report.json`；没有宣称平台评分或原生 Office 渲染通过。

本版本复用已测试的 Python 原生渲染、严格源定位和模板组件，增加 scripts/edit_deck.py。按 SKILL.md 的定点编辑接口只修改目标页/对象，保留原件和未改页。Windows pywin32 为可选依赖；Linux 不需要。GITHUB_URL.txt 与 GITHUB_VERIFICATION.md 为公开核验入口。
