# apparatus-workflow-figure

Apparatus, procedure, material-flow and technical-route figures with a traceable source plan and real SVG/PDF/PNG exports. Challenge `challenge-9034312d`.

## 调用

```bash
python -B scripts/build_plan.py --input /input --output /app/work/schematic_plan.json --require-sources
# 根据实际输入审核源计划，确认 status=agent_reviewed
python -B scripts/run.py --input /input --plan /app/work/schematic_plan.json --output /app/output
```

完整工作方式见 [SKILL.md](SKILL.md)，源计划字段见 [JSON Schema](templates/plan.schema.json)。

## 范围

- 实验装置：部件、设备接口、单元分组、材料给定数量的受控图元。
- 实验流程：原步骤号、并行、回流、阶段分组和终止条件。
- 技术路线：输入—方法—产出—验证的关系（只画来源支持者）。
- 物料/能量/信息流：用不同语义关系记录方向，不把顺序箭头当作物料流。
- 修改：改源计划后同源重绘 SVG/PDF/PNG，保存逐元素来源。

## 源图元

`device_symbols.py` 提供 `flask`、`receiver`、`condenser`、`column`、`pump`、`heat_source`、`detector`、`instrument` 的小型矢量几何。它们只作为材料已明确实体的标注符号，不宣称真实尺寸、隐藏部件或额外接口。缺少形状依据时使用文字实体框。

## 示例（自造）

| 目录 | 能力 |
| --- | --- |
| `examples/distillation/` | 蒸馏瓶、冷凝管、接收瓶、250 mL 样品及冷水方向 |
| `examples/technical_route/` | 四步编号流程，禁止凭空添加步骤或检测 |

```bash
python -B scripts/run.py --input examples/distillation \
  --plan examples/distillation/schematic_plan.json --output /tmp/apparatus_demo --no-mirror

python -B scripts/run.py --input examples/technical_route \
  --plan examples/technical_route/schematic_plan.json --output /tmp/route_demo --no-mirror
```

两个示例均生成可编辑 SVG、PDF、300 dpi PNG、源计划、六类检查、来源图和契约回填 JSON。材料与数据仅供演示，与正式赛题无关。

## 扩展与复用

关系和布局引擎与 `scientific-schematic` 同源；`workflow_rules.py` 检查编号、连接和流的终节点；`device_symbols.py` 是可扩展的几何模块，不需要改输入协议。新增图元只需在源审核计划中明确标识，并在渲染模块中补充几何。

不包含数值分析、统计推断或实验合理性评估，可连接 `scientific-data-figure` 来生成真实数据 chart。使用 PIL/pypdf/openpyxl 进行渲染检查；工具缺失不默认安装。

## 本地验证

本机已实际运行两个示例，六项检查通过（以本次运行报告为准）；本项是接口和输出验证，不代表固定案例评级或实验安全验证。

## 运行环境与公开核验

建议 Python 3.10+、matplotlib 3.8+、numpy 1.24+、Pillow 10+、pypdf 4+；解析 Office 时按需使用 openpyxl。先运行 `python -B scripts/doctor.py` 探测环境；缺依赖时使用环境允许的安装方式，例如 `python -m pip install matplotlib numpy Pillow pypdf`，字体按实际语言发现，不能用空白导出件降级。

支持显式 position 和 source_port/target_port 控制图面接口；不宣称按真实尺寸装配。GitHub 入口及核验方式见 [GITHUB_VERIFICATION.md](GITHUB_VERIFICATION.md)。核心工具由本项目维护，方法参考 sci-agent 的 sci-figures（MIT）及本地 academic-figure-skill；不是它们的完整分发或官方背书。
