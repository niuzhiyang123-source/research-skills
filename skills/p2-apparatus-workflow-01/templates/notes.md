# 资源说明

- `plan.schema.json`：装置、工艺步骤、物料/能量/信息流向、步骤编号的源计划规范。
- `examples/`：两个**自造演示**案例；`device_symbols.py` 是源计划显式声明的矢量图元。
- 装置图元只是一种受控几何表达，不表示真实尺寸、 omitted port 或额外内部结构。
- `flask / receiver / condenser / column / pump / heat / heat_source / detector / instrument` 可复用；未声明 `symbol` 时使用标注节点，不自动猜画的器件形状。
- `run.py` 输出 SVG、PDF、PNG，Pillow、PyPDF、openpyxl 分别用于像素、文本与表格检查；缺工具时降级并在报告中注明。
