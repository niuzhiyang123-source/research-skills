"""Audit bilingual block coverage and selected scientific invariants."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from review_cues import review_pair


NORMAL = str.maketrans("０１２３４５６７８９［］（），．％＋−–—／", "0123456789[](),.%+---/")
NUM = r"(?<![A-Za-z0-9.])[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?(?![0-9]|\.[0-9])"
NUMBER = re.compile(NUM)
CITATION = re.compile(r"\[\s*[0-9]+(?:\s*[-,;]\s*[0-9]+)*\s*\]")
MATH = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|(?<![\\$])\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)", re.S)
GROUPED = re.compile(r"(?<![A-Za-z0-9.,])[0-9]{1,3}(?:,[0-9]{3})+(?![0-9,])")
SUPERSCRIPT = re.compile(r"[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+")
SUPER_TO_ASCII = str.maketrans("⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "+-0123456789")
OBJECT_REF = re.compile(
    r"(?P<kind>\b(?:fig(?:ure)?s?|tab(?:le)?s?|eq(?:uation)?s?)\.?|图|表|公式|式)"
    r"\s*\(?\s*(?P<base>[sS]?\d+)(?P<panel>\(?[a-z]\)?)?(?![a-z0-9])\s*\)?",
    re.I,
)
UNITS = {
    "mg": "mg", "毫克": "mg", "µg": "µg", "μg": "µg", "ug": "µg", "微克": "µg",
    "g": "g", "克": "g", "kg": "kg", "千克": "kg", "mL": "mL", "毫升": "mL",
    "µL": "µL", "μL": "µL", "微升": "µL", "L": "L", "升": "L",
    "°C": "°C", "° C": "°C", "℃": "°C", "摄氏度": "°C", "%": "%", "％": "%",
    "mm": "mm", "毫米": "mm", "cm": "cm", "厘米": "cm", "m": "m", "米": "m",
    "km": "km", "千米": "km", "秒": "s", "s": "s", "ms": "ms", "毫秒": "ms",
    "min": "min", "分钟": "min", "h": "h", "小时": "h", "kPa": "kPa", "Pa": "Pa",
    "MHz": "MHz", "GHz": "GHz", "kWh": "kWh", "dB": "dB", "mol": "mol",
}
UNIT_PAT = "|".join(re.escape(unit) for unit in sorted(UNITS, key=len, reverse=True))
UNIT_TERM = rf"(?:{UNIT_PAT})(?![A-Za-z])(?:\s*\^[+-]?[0-9]+)?"
SEPARATOR = r"(?:\s*[/·*]\s*|\s+)"
QUANTITY = re.compile(rf"(?P<number>{NUM})\s*(?P<units>{UNIT_TERM}(?:{SEPARATOR}{UNIT_TERM})*)")
UNIT_FACTOR = re.compile(rf"(?P<operator>[/·*]?)\s*(?P<unit>{UNIT_PAT})(?![A-Za-z])(?:\s*\^(?P<power>[+-]?[0-9]+))?")


def literal_prose(text):
    prose = MATH.sub(" ", text).translate(NORMAL)
    prose = CITATION.sub(" ", prose)
    return GROUPED.sub(lambda match: match[0].replace(",", ""), prose)


def quantity_key(match):
    unit_expression = match["units"]
    # Keep unit scales and multiplicities. Product factors are commutative.
    units = []
    for factor in UNIT_FACTOR.finditer(unit_expression):
        power = int(factor["power"] or 1)
        if factor["operator"] == "/":
            power = -power
        units.append((UNITS[factor["unit"]], power))
    units.sort()
    rendered = " ".join(unit if power == 1 else f"{unit}^{power}" for unit, power in units)
    return f"{match['number']} {rendered}"


def object_key(match):
    kind = match["kind"].lower().rstrip(".")
    kind = "fig" if kind.startswith("fig") or kind == "图" else "table" if kind.startswith("tab") or kind == "表" else "eq"
    return kind + ":" + match["base"].casefold() + (match["panel"] or "").strip("()").casefold()


def by_id(rows):
    grouped = {}
    for row in rows:
        key = row.get("id")
        if not isinstance(key, str) or not key:
            raise ValueError("Every block requires a stable nonempty string ID")
        grouped.setdefault(key, []).append(row)
    return grouped


def markers(text):
    # Match math in its original form. In particular, normalize neither signs nor subscripts there.
    math = [next(group.strip() for group in match.groups() if group is not None) for match in MATH.finditer(text)]
    prose = MATH.sub(" ", text).translate(NORMAL)
    cites = [re.sub(r"\s+", "", item) for item in CITATION.findall(prose)]
    prose = literal_prose(text)
    objects = [object_key(match) for match in OBJECT_REF.finditer(prose)]
    prose = OBJECT_REF.sub(" ", prose)
    prose = SUPERSCRIPT.sub(lambda match: "^" + match[0].translate(SUPER_TO_ASCII), prose)
    quantities = [quantity_key(match) for match in QUANTITY.finditer(prose)]
    numbers = NUMBER.findall(QUANTITY.sub(" ", prose))
    return {"math": math, "citations": cites, "quantities": quantities, "numbers": numbers, "objects": objects}


def term_present(text, term):
    # Permit Chinese adjacency; English terms match at Latin word boundaries.
    left = r"(?<![A-Za-z0-9_])" if term[:1].isascii() and term[:1].isalnum() else ""
    right = r"(?![A-Za-z0-9_])" if term[-1:].isascii() and term[-1:].isalnum() else ""
    return bool(re.search(left + re.escape(term) + right, text, re.IGNORECASE))


def audit_block(source, target, glossary):
    issues = {}
    original = source.get("source", "")
    translated = target.get("translation", "")
    status = target.get("status")
    if not isinstance(source.get("locations"), list) or not source["locations"] or not all(
        isinstance(location, str) and location.strip() for location in source["locations"]
    ):
        issues["source_anchor"] = "Supply at least one concrete source location"
    if status != "translated":
        issues["uncertainty"] = target.get("note") or f"Unresolved translation status: {status}"
    if not original.strip() or not translated.strip():
        issues["missing_text"] = "Source or target text is empty"
        return issues
    translated_markers = markers(translated)
    for field, values in markers(original).items():
        actual = translated_markers[field]
        if Counter(values) != Counter(actual):
            issues[field] = {
                "missing": dict(Counter(values) - Counter(actual)),
                "unexpected": dict(Counter(actual) - Counter(values)),
            }
        elif field == "math" and values != actual:
            issues[field] = {"source_order": values, "translated_order": actual}
    term_issues = []
    for term in glossary:
        if not term_present(original, term["source"]):
            continue
        forbidden = [name for name in term.get("forbidden", []) if term_present(translated, name)]
        if forbidden or not any(term_present(translated, name) for name in term["target"]):
            term_issues.append({"source": term["source"], "approved": term["target"], "forbidden_seen": forbidden})
    if term_issues:
        issues["terminology"] = term_issues
    return issues


def audited_row(source, target, glossary):
    issues = audit_block(source, target, glossary)
    review, semantic_issues = review_pair(literal_prose(source.get("source", "")),
                                         literal_prose(target.get("translation", "")))
    if semantic_issues:
        issues["semantics"] = semantic_issues
    return {"id": source["id"], "locations": source.get("locations", []),
            "issues": issues, "semantic_review": review}


def audit(sources, translations, glossary):
    expected, actual = by_id(sources), by_id(translations)
    if not expected or any(len(items) != 1 for items in expected.values()):
        raise ValueError("Source inventory must be nonempty with unique IDs")
    for item in glossary:
        if (not isinstance(item["source"], str) or not item["source"].strip()
                or not isinstance(item["target"], list) or not item["target"]
                or not all(isinstance(t, str) and t.strip() for t in item["target"])):
            raise ValueError("Glossary entries require source text and at least one approved rendering")
    known = [row["id"] for row in translations if row["id"] in expected]
    order = {key: idx for idx, key in enumerate(expected)}
    coverage = {"expected": len(expected), "missing": [key for key in expected if key not in actual],
                "unexpected": [key for key in actual if key not in expected],
                "duplicates": [key for key, group in actual.items() if len(group) > 1],
                "ordered": known == sorted(known, key=order.get)}
    blocks = [audited_row(items[0], actual[key][0], glossary)
              for key, items in expected.items() if key in actual and len(actual[key]) == 1]
    flags = Counter(issue for row in blocks for issue in row["issues"])
    status = "needs_review" if (flags or not coverage["ordered"]
                               or any(coverage[key] for key in ("missing", "unexpected", "duplicates"))) else "passed"
    return {"status": status, "coverage": coverage, "issue_counts": dict(flags), "blocks": blocks,
            "scope": "Literal markers and narrow contradiction cues; semantic_review is a checklist, not a confirmed error or a substitute for reading the source."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "translations", "report"):
        parser.add_argument(f"--{field}", required=True, type=Path)
    parser.add_argument("--glossary", type=Path)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("--report must be a new file")
    files = {"source": args.source, "translations": args.translations}
    if args.glossary:
        files["glossary"] = args.glossary
    try:
        raw = {key: path.read_bytes() for key, path in files.items()}
        data = {key: json.loads(text.decode("utf-8-sig")) for key, text in raw.items()}
        report = audit(data["source"], data["translations"], data.get("glossary", []))
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    report["input_sha256"] = {key: hashlib.sha256(text).hexdigest() for key, text in raw.items()}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"status": report["status"], "coverage": report["coverage"],
                      "issue_counts": report["issue_counts"]}, ensure_ascii=True))
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
