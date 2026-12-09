# 生物图式扩展

在基础 `plan.schema.json` 上，源实体可以添加：

```json
{
  "id": "example_protein",
  "kind": "protein",
  "standard_id": "仅录真实源中的规范标识",
  "species": "源所示物种",
  "position": {"x_mm": 80, "y_mm": 40}
}
```

`standard_id` 来自原文或真正检索后的命名证据，缺失要报告，不得按名称假造。

`groups` 扩展：

```json
{
  "label": "Cytosol",
  "kind": "compartment",
  "members": ["example_protein"],
  "region": {"x_mm": 70, "y_mm": 20, "width_mm": 60, "height_mm": 60},
  "source": {"path": "method.pdf", "quote": "实际原文引文"}
}
```

`kind=membrane` 配合 `orientation=vertical|horizontal` 绘制双线膜带。其语义来自源审核的分区计划，不代表按比例解剖尺寸。`region` 是布局单位 mm，不能与实验物理量纲混用。

`relation=translocation` 必须有 `compartment_from` 和不同的 `compartment_to`。`relation=activation/inhibition/phosphorylation/ubiquitination` 每条均需精确来源引文。

有真实源数据时：

```json
{"node": "example_protein", "source": {"path": "table.csv", "quote": "对应源行"},
 "field": "expression", "visual_channel": "text|color|width|size", "unit": "原文单位",
 "scale": "linear", "renderer_implemented": "实际绘制模块"}
```

`data_mappings` 的元数据不自动使颜色、线宽或大小进入画面；非文本通道必须确认真实渲染链路，或由同仓数据图脚本输出有逐值源映射的图。图例不得暗示与实物大小无关的颜色是表达量编码。
