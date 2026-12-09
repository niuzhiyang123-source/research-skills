# biological-pathway-figure

Biological entities, activation/inhibition, chemical modification, translocation and compartment layout with editable provenance. Challenge `challenge-83d4f050`.

```bash
python -B scripts/run.py --input /input --plan /app/work/schematic_plan.json --output /app/output --work /app/work
```

先读取实际材料后再写 `schematic_plan.json`。自动候选计划仅为草稿，不应跳过源审核。

## 主要能力

- `gene/protein/complex/receptor/cell`，基因斜体，标准 ID 缺失明确记录；
-  activation、inhibition（T 端）、binding、phosphorylation、ubiquitination、translocation、feedback 的不同边样式与真正图例；
- `groups.region` 的胞质/细胞核等边界，`membrane` 双线示意，`entity.position` 的明确 mm 坐标；
- 每个实体、边、区室的路径/引文，鉴定的数值可另绑行/列；
- 真实 SVG/PDF/300dpi PNG、源计划、版本、坐标图、QA 与合同信息；
- 保留结构和 ID 的 SVG 文本替换及可回退版本。

完整说明与失败处理：[SKILL.md](SKILL.md)。机制扩展约定：[biological_extensions.md](templates/biological_extensions.md)。

## 自造示例

`examples/receptor_pathway/` 是已实测的简通路：配体结合、受体激活、磷酸化、入核和抑制剂调控；结构及每一样式均在真实 PNG 中可见。分子名和数据是自造，不是预设生物结论。

```bash
python -B scripts/run.py --input examples/receptor_pathway --plan examples/receptor_pathway/schematic_plan.json --output /tmp/pathway-demo --no-mirror
```

本例 6 项检查通过；不代表真实分子标识、统计推断或平台 Judge 已通过。

## 实现与依赖

采用同仓验证的 `scientific-schematic` 内核，增加 `bio_semantics.py` 的边/图例编码和 `bio_rules.py` 的位置/方向/标准名检查。必需 matplotlib/numpy，视图/输入解析按需使用 pypdf、Pillow、openpyxl，不依赖本机 XeLaTeX 或私有资产。
