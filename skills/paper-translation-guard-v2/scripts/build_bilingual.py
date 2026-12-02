"""Render aligned source/translation arrays as editable Markdown, keeping gaps visible."""
import argparse
import json
from pathlib import Path

from audit_translation import audit, by_id


def render(sources, translations, glossary):
    report = audit(sources, translations, glossary)
    targets = by_id(translations)
    lines = ["# 双语对照稿", "",
             "自动检查状态：" + report["status"], "",
             "该状态仅覆盖输入清单和程序检查，案例完整性与翻译语义须另行核对。", ""]
    for source in sources:
        ident = source["id"]
        lines += ["## " + ident, "", "来源：" + "；".join(source.get("locations", [])), "",
                  "**原文**", "", source.get("source", ""), "", "**译文**", ""]
        rows = targets.get(ident, [])
        if not rows:
            lines += ["[未译：缺少对应条目]", ""]
        elif len(rows) > 1:
            lines += ["[重复条目：以下译文尚待合并确认]", ""]
        for row in rows:
            lines += [row.get("translation", "").strip() or "[译文为空]", "",
                      "状态：" + str(row.get("status", "missing")), ""]
            if row.get("note"):
                lines += ["待确认/修改说明：" + row["note"], ""]
    if glossary:
        lines += ["## 术语表", ""]
        for item in glossary:
            lines += ["- " + item["source"] + " → " + " / ".join(item["target"])]
        lines.append("")
    unknown = report["coverage"]["unexpected"]
    if unknown:
        lines += ["## 未对齐译文", "", "以下条目不在原文清单中，不能当作已核实内容。", ""]
        for ident in unknown:
            for row in targets[ident]:
                lines += ["### " + ident, "", row.get("translation", ""), ""]
    return "\n".join(lines), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "translations", "output", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--glossary", type=Path)
    args = parser.parse_args()
    outputs = (args.output.resolve(), args.report.resolve())
    inputs = {p.resolve() for p in (args.source, args.translations, args.glossary) if p}
    if outputs[0] == outputs[1] or any(p in inputs or p.exists() for p in outputs):
        parser.error("Output and report must be distinct new files, separate from inputs")
    try:
        read = lambda p: json.loads(p.read_text(encoding="utf-8-sig"))
        text, report = render(read(args.source), read(args.translations),
                              read(args.glossary) if args.glossary else [])
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        parser.error(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(text)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "coverage": report["coverage"]}))
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
