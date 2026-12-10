# 模板与复用资源

- `deck_plan.schema.json`：页级角色、主张、来源、素材和演讲备注规范；可按实际论文类型扩展页面角色，但不能放松固定案例的硬约束。
- `scripts/slide_core.py`：所有 PPT 图题共用的可编辑文件/导出/版本/合同内核。
- `scripts/materials.py`：支持 PDF/DOCX/PPTX/纯文本/CSV/TSV/JSON；未支持或不可读的解析不可标为成功。XLSX 由 Agent 用已有表格工具读取。
- `scripts/evidence.py`：精确引文按去空白文本回看，并保留页码和引用定位；能否回看和原始科学可靠性分别记录。

## 环境边界

原生 PowerPoint/LibreOffice 不可用时，内置 Matplotlib 预览只用于版面抓错，交付状态 partial。若运行环境提供 `office-renderer`，应优先用它完成真实 PPTX→PDF/PNG，再将版本哈希、实际返回页面数和生成记录写入 manifest。不得以预览脚本伪称原生导出。

没有附带机构商标、字体文件、二进制 PPTX/PDF 资源；缺实体模板时不生成冒称特定会议/单位的母版。
