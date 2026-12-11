# 运行与图式

版本 2.0，在 58 分提交 #152616 的来源、编辑 SVG 和导出工具基础上改进。实际平台分数待正式测评；本地检查不等于官方评分。

## 依赖

Python 3.10+，matplotlib、numpy、Pillow、pypdf；NetworkX 用于 SCC/拓扑布局，缺失时有有界确定性布局回退并记录。PyMuPDF 可加强字体核验及 SVG 转换；虚线源图必须使用 Inkscape 或 CairoSVG（含可用系统 Cairo 库）；MuPDF 会丢失部分虚线，禁止用其替代后宣称完整。需要时运行 python -m pip install cairosvg；Windows 可设置 CAIRO_DLL_DIRECTORY，或使用已安装的 Tesseract Cairo 库。jsonschema 若可用则按字段 schema 核验，无该包仍核验基本类型。安装按评测环境现有权限执行，不依赖本机绝对路径。

```bash
python -B scripts/doctor.py --input /input --output /app/output
python -B scripts/run.py --input /input --plan /app/work/schematic_plan.json --output /app/output --work /app/work
```

最小示例：--input examples/feedback_data --plan examples/feedback_data/schematic_plan.json，工作与输出目录设在示例目录之外。示例数值和机制均为自造教学输入；示例输出在运行时真实生成，未将二进制结果放入 Skill。

## 实现

- scripts/pathway_io.py：逐页/行/JSON Pointer 引文、哈希、源表映射、显式合同、原 SVG 编辑与转换。
- scripts/bio_rules.py：生物实体、条件、作用、区室和转运身份检查。
- scripts/pathway_render.py：SCC/区室布局、语义图元、图例、真实数据通道、SVG/PDF/PNG 和图面检查。
- scripts/schematic_core.py：保留原版材料读取、字体及文件工具；渲染/来源检查委托新模块，避免两套判断。
- scripts/build_plan.py：候选脚手架，禁止从文本先后创造机制边。

所有脚本都不能独立判定未知生物机制。Agent 必须实际读输入，审核每条边，再按真实合同交付；未知信息要保留。本工具不完成新实验设计、统计推断或自动发现新通路。

输出 result.json 的 case_status 区分 complete/incomplete；parse、export_status 和 verification 分别报告各阶段。对实际合同中未知字段写显式 contract_values，不能靠字段子串猜值。
