# 合成原稿迁移示例

本示例是自造的三个页面：问题与方法、原生图表/表格、结果限制；数值 4.2/3.1 只说明接口，不是正式研究或比赛案例。

先执行 python -B examples/native_adapt/make_example.py --output /app/work/template-example 创建真实原稿、目标模板和 case.json，再运行：

python -B scripts/run.py --input /app/work/template-example --source-deck /app/work/template-example/source.pptx --template /app/work/template-example/target.pptx --plan examples/native_adapt/adapt_plan.json --output /app/output --work /app/work/adapt

目标模板主题、字体和页脚与源稿不同。实际核对每页、图表数值及工作簿、表格字符串精度、图片哈希、源备注、母版/layout/主题哈希和 PowerPoint/LibreOffice 导出；没有原生渲染器时只能 partial。生成的 PPTX/PNG/PDF 留在工作目录，不能进入文本提交包。
