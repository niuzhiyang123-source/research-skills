# 可核验的科研文献翻译

从 [SKILL.md](SKILL.md) 开始。校验器需要 Python 3.10+ 标准库。PDF 提取、OCR、表格读取与最终渲染使用任务环境已有工具。先固定原文清单，避免翻译后为迎合输出改动原文。

```sh
python3 scripts/audit_translation.py --source source.json --translations translated.json --glossary glossary.json --report audit.json
```

- `source.json` 是按阅读顺序排列的数组，每项包含 `id`、`source` 和具体位置数组 `locations`。
- `translated.json` 每项包含相同的 `id`、`translation` 和 `status`。未完全核实的项用 `uncertain`、`unreadable` 或 `missing`，补充 `note`。
- `glossary.json` 可选。每项有源术语 `source` 和许可译名数组 `target`，也可给容易误用的 `forbidden` 数组。按上下文逐次复核，词形或同形异义需要另外判断。
- 输出为全局覆盖、按块的问题、实际输入哈希和原文锚点。退出码 0 表示这些显式检查通过，1 表示有待核查项，2 表示调用无效。
- 常见复合单位会按量值和单位因子检查，能区分 `mg/mL` 与 `mg/L`、`m/s²` 与 `m/s`，并识别 `mg mL⁻¹` 与 `mg/mL` 的写法等价。数字千位逗号只在普通数字文本中规范化，方括号引文保留自己的分隔符。图表和公式的常见单个编号及子编号保留类型。
- `semantic_review` 给出来源定位下的复核类别。典型的显式矛盾进入 `issues.semantics`，例如同一阈值的上下界对调，或相同实验组的比较方向被反转。只出现高风险词而缺乏足够对应证据时，保留复核提示。

## 最小示例

以下为人工构造示例，三个数组分别保存到对应输入文件。

```json
[{"id":"B1","source":"Latency was 25 ms [4].","locations":["Sample p.1, paragraph 1"]}]
```
```json
[{"id":"B1","translation":"时延为25毫秒[4]。","status":"translated"}]
```
```json
[{"source":"latency","target":["时延"],"forbidden":["吞吐量"]}]
```

示意结果是 `passed`。如果误写为 25 秒，报告会在 B1 列出原单位与译文单位的差异；如果漏译 B1，则列出缺失 ID。

## 生成实际双语稿

对同一组数组运行下列命令，可生成按原顺序排列、带来源和未译标注的可编辑 Markdown。输出与报告必须是不同的新文件。退出码 0 表示现有程序检查通过，1 表示已生成稿件但仍有待核查项，2 表示输入或调用无效。该工具不生成翻译，也不决定案例完成状态。

```sh
python3 scripts/build_bilingual.py --source source.json --translations translated.json --glossary glossary.json --output bilingual.md --report delivery-audit.json
```

最小示例中，稿件包含 B1、原文 `Latency was 25 ms [4].`、译文 `时延为25毫秒[4]。` 及其来源。删除译文条目后仍生成部分稿，B1 显示未译，报告返回待核查，不能宣称交付完整。可用新输出路径重复生成修订稿，不覆盖原输入。实际合同指定其他格式时使用其格式。

## 维护与复用

本次从75分归档保留原校验脚本，增强合同核对、逐块成稿、缺口处置与实际交付。借鉴本机 nature-reader 的稳定段号、跨页定位和全文保留方法；运行时不依赖该本机 Skill。资源仅依赖 Python 标准库，不携带正式答案或测试结果。新增术语和检查规则应同时验证正确译法与错误译法，避免以机械匹配取代语义复核。GitHub 附加分须另行提供真实公开作品链接，不将占位链接计为已完成。

## 检查能力边界

脚本支持常见中英文单位、数字型方括号引文与常见 LaTeX 数学定界符。合法单位换算、括号嵌套单位、编号范围、变量重命名和不常见引文格式需回原文复核。语义规则只覆盖少数明确模式。单元格对应、跨句指代、复合否定、语义改写、因果和块内数字顺序仍需逐条核验。源清单完整性和案例要求的 `result.json` 另行核对。
