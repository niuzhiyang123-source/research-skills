"""Input discovery, table loading and figure-plan inference.

Pure standard library except openpyxl (only when an .xlsx is present).
No pandas dependency, so the same code runs on older and newer runtimes.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SKIP_DIRS = {".git", "__pycache__", ".ipynb_checkpoints", "node_modules", ".idea", ".vscode"}
DATA_EXT = {".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".json"}


# --------------------------------------------------------------------------- io

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: str, root: str) -> str:
    try:
        return os.path.relpath(path, root).replace("\\", "/")
    except ValueError:
        return path


def iter_files(root: str) -> List[str]:
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            out.append(os.path.join(dirpath, fn))
    return sorted(out)


def read_text(path: str) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def read_json(path: str) -> Any:
    return json.loads(read_text(path))


# ------------------------------------------------------------------- cell parse

_PM_RE = re.compile(r"^\s*([+-]?[\d.,]+)\s*(?:\u00b1|\+/-|\+-)\s*([\d.,]+)\s*$")
_THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$")
_COMMA_DECIMAL_RE = re.compile(r"^[+-]?\d+,\d{1,2}$")


def parse_number(raw: Any) -> Tuple[Optional[float], Optional[float]]:
    """Parse a cell into (value, sd). Supports '12.3 \u00b1 0.4' style cells."""
    if raw is None:
        return None, None
    if isinstance(raw, bool):
        return None, None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return (val if math.isfinite(val) else None), None
    text = str(raw).strip()
    if not text:
        return None, None
    match = _PM_RE.match(text)
    if match:
        value, _ = parse_number(match.group(1))
        sd, _ = parse_number(match.group(2))
        return value, sd
    text = text.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("%", "").replace("\u00a0", "").replace(" ", "")
    if text in {"-", "--", "NA", "na", "N/A", "n/a", "NaN", "nan", "null", "None",
                "nd", "ND", "n.d.", "n.d", "N.D.", "\u2014"}:
        return None, None
    if text[:1] in {"<", ">", "\u2264", "\u2265", "~", "\u2248", "\u223c"}:
        text = text[1:]
    if _THOUSANDS_RE.match(text):
        text = text.replace(",", "")
    elif _COMMA_DECIMAL_RE.match(text):
        text = text.replace(",", ".")
    try:
        value = float(text)
    except ValueError:
        return None, None
    return (value if math.isfinite(value) else None), None


_UNIT_RE = re.compile(r"^(.*?)\s*[\(\[]\s*([^\)\]]+?)\s*[\)\]]\s*$")


def split_unit(name: str) -> Tuple[str, Optional[str]]:
    """'Yield (%)' -> ('Yield', '%');  'T (K)' -> ('T', 'K');  'Yield / %' -> ('Yield', '%')."""
    label = str(name).strip()
    match = _UNIT_RE.match(label)
    if match and match.group(2).strip():
        return match.group(1).strip(), match.group(2).strip()
    if " / " in label:
        head, _, tail = label.rpartition(" / ")
        tail = tail.strip()
        if head.strip() and 0 < len(tail) <= 6 and " " not in tail:
            return head.strip(), tail
    return label, None


def classify(values: Sequence[Any]) -> str:
    present = [v for v in values if v is not None and str(v).strip() != ""]
    if not present:
        return "empty"
    numeric = 0
    for value in present:
        val, _ = parse_number(value)
        if val is not None:
            numeric += 1
    if numeric / len(present) >= 0.8:
        return "numeric"
    return "categorical"


# ----------------------------------------------------------------------- table

@dataclass
class Table:
    id: str
    path: str
    sheet: Optional[str]
    header_row: Optional[int]
    columns: List[Dict[str, Any]]
    rows: List[Dict[str, Any]]
    parsed: List[Dict[str, Optional[float]]]
    row_numbers: List[int]
    sd: List[Dict[str, Optional[float]]] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def by_name(self, name: str) -> Optional[Dict[str, Any]]:
        for col in self.columns:
            if col["name"] == name:
                return col
        return None

    def numeric_columns(self) -> List[Dict[str, Any]]:
        return [c for c in self.columns if c["dtype"] == "numeric"]

    def categorical_columns(self) -> List[Dict[str, Any]]:
        return [c for c in self.columns if c["dtype"] == "categorical"]

    def distinct(self, name: str, cap: int = 200) -> List[Any]:
        seen: List[Any] = []
        for row in self.rows:
            val = row.get(name)
            if val is None or str(val).strip() == "":
                continue
            if val not in seen:
                seen.append(val)
                if len(seen) >= cap:
                    break
        return seen

    def summary(self) -> Dict[str, Any]:
        return {
            "table_id": self.id,
            "path": self.path,
            "sheet": self.sheet,
            "rows": len(self.rows),
            "columns": [
                {"name": c["name"], "label": c["label"], "unit": c["unit"], "dtype": c["dtype"]}
                for c in self.columns
            ],
            "notes": self.notes,
        }


def _is_header_row(cells: Sequence[Any]) -> bool:
    present = [c for c in cells if c is not None and str(c).strip() != ""]
    if len(present) < 2:
        return False
    numeric = sum(1 for c in present if parse_number(c)[0] is not None)
    return numeric / len(present) < 0.5


def _clean_header(cells: Sequence[Any], width: int) -> List[str]:
    names: List[str] = []
    used: Dict[str, int] = {}
    for idx in range(width):
        raw = cells[idx] if idx < len(cells) else None
        name = "" if raw is None else str(raw).strip()
        if not name:
            name = "col%d" % (idx + 1)
        if name in used:
            used[name] += 1
            name = "%s_%d" % (name, used[name])
        else:
            used[name] = 1
        names.append(name)
    return names


def build_table(
    raw_rows: Sequence[Sequence[Any]],
    table_id: str,
    path: str,
    sheet: Optional[str] = None,
    first_line: int = 1,
) -> Optional[Table]:
    rows = [list(r) for r in raw_rows]
    rows = [r for r in rows if any(c is not None and str(c).strip() != "" for c in r)]
    if not rows:
        return None
    # drop leading title rows that occupy a single cell
    header_idx = None
    for idx in range(min(5, len(rows))):
        non_empty = [c for c in rows[idx] if c is not None and str(c).strip() != ""]
        if len(non_empty) < 2:
            continue
        if _is_header_row(rows[idx]):
            header_idx = idx
            break
        break
    width = max(len(r) for r in rows)
    if header_idx is None:
        names = ["col%d" % (i + 1) for i in range(width)]
        data_rows = rows
        header_row = None
    else:
        names = _clean_header(rows[header_idx], width)
        data_rows = rows[header_idx + 1 :]
        header_row = first_line + header_idx
    columns: List[Dict[str, Any]] = []
    columns_raw: Dict[str, List[Any]] = {n: [] for n in names}
    for row in data_rows:
        for idx, name in enumerate(names):
            columns_raw[name].append(row[idx] if idx < len(row) else None)
    for idx, name in enumerate(names):
        dtype = classify(columns_raw[name])
        label, unit = split_unit(name)
        columns.append(
            {
                "name": name,
                "label": label,
                "unit": unit,
                "dtype": dtype,
                "index": idx,
                "missing": sum(
                    1 for v in columns_raw[name] if v is None or str(v).strip() == ""
                ),
            }
        )
    parsed: List[Dict[str, Optional[float]]] = []
    sd: List[Dict[str, Optional[float]]] = []
    for row in data_rows:
        prow: Dict[str, Optional[float]] = {}
        srow: Dict[str, Optional[float]] = {}
        for idx, name in enumerate(names):
            cell = row[idx] if idx < len(row) else None
            val, err = parse_number(cell)
            prow[name] = val
            srow[name] = err
        parsed.append(prow)
        sd.append(srow)
    out_rows: List[Dict[str, Any]] = []
    for row in data_rows:
        out_rows.append({name: (row[idx] if idx < len(row) else None) for idx, name in enumerate(names)})
    notes: List[str] = []
    if header_row is None:
        notes.append("no header row detected; generated column names")
    return Table(
        id=table_id,
        path=path,
        sheet=sheet,
        header_row=header_row,
        columns=columns,
        rows=out_rows,
        parsed=parsed,
        row_numbers=list(range(1, len(out_rows) + 1)),
        sd=sd,
        notes=notes,
    )


def _attach_sd(table: Table) -> Table:
    return table


# --------------------------------------------------------------------- readers

def load_csv(path: str, table_id: str = "t1") -> List[Table]:
    text = read_text(path)
    if not text.strip():
        return []
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    try:
        rows = list(csv.reader(io.StringIO(text), dialect))
    except csv.Error:
        rows = [line.split(",") for line in text.splitlines()]
    table = build_table(rows, table_id, path)
    return [table] if table else []


def load_xlsx(path: str, table_id: str = "t1") -> List[Table]:
    try:
        from openpyxl import load_workbook
    except ImportError:
        return []
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception:
        return []
    tables: List[Table] = []
    for idx, name in enumerate(wb.sheetnames):
        ws = wb[name]
        rows = [[cell.value for cell in row] for row in ws.iter_rows()]
        table = build_table(rows, "%s_s%d" % (table_id, idx + 1), path, sheet=name)
        if table and len(table.rows) >= 1:
            tables.append(table)
    try:
        wb.close()
    except Exception:
        pass
    return tables


def load_json_table(path: str, table_id: str = "t1") -> List[Table]:
    try:
        data = read_json(path)
    except Exception:
        return []
    rows: List[List[Any]] = []
    if isinstance(data, list) and data and isinstance(data[0], dict):
        names: List[str] = []
        for item in data:
            for key in item:
                if key not in names:
                    names.append(key)
        rows.append(names)
        for item in data:
            rows.append([item.get(k) for k in names])
    elif isinstance(data, dict):
        for key in ("data", "rows", "records", "table"):
            val = data.get(key)
            if isinstance(val, list) and val and isinstance(val[0], dict):
                names = []
                for item in val:
                    for k in item:
                        if k not in names:
                            names.append(k)
                rows.append(names)
                for item in val:
                    rows.append([item.get(k) for k in names])
                break
        if not rows:
            scalar_lists = {k: v for k, v in data.items() if isinstance(v, list) and v}
            if len(scalar_lists) >= 2:
                names = list(scalar_lists)
                length = max(len(v) for v in scalar_lists.values())
                rows.append(names)
                for i in range(length):
                    rows.append([scalar_lists[n][i] if i < len(scalar_lists[n]) else None for n in names])
    if not rows:
        return []
    table = build_table(rows, table_id, path)
    return [table] if table else []


def load_tables(files: Sequence[str]) -> List[Table]:
    tables: List[Table] = []
    for path in files:
        ext = os.path.splitext(path)[1].lower()
        base = os.path.basename(path)
        if ext in {".csv", ".tsv"} or (ext == ".txt" and _looks_delimited(path)):
            tables.extend(load_csv(path, base))
        elif ext in {".xlsx", ".xlsm"}:
            tables.extend(load_xlsx(path, base))
        elif ext == ".json" and base.lower() not in {"case.json"}:
            if _looks_like_table_json(path):
                tables.extend(load_json_table(path, base))
    return tables


def _looks_delimited(path: str) -> bool:
    text = read_text(path)
    lines = [line for line in text.splitlines() if line.strip()][:5]
    if len(lines) < 2:
        return False
    for delim in (",", "\t", ";"):
        counts = [line.count(delim) for line in lines]
        if min(counts) >= 1 and len(set(counts)) == 1:
            return True
    return False


def _looks_like_table_json(path: str) -> bool:
    try:
        data = read_json(path)
    except Exception:
        return False
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return True
    if isinstance(data, dict):
        for key in ("data", "rows", "records", "table"):
            if isinstance(data.get(key), list) and data[key] and isinstance(data[key][0], dict):
                return True
        lists = [v for v in data.values() if isinstance(v, list) and v]
        return len(lists) >= 2
    return False


# ------------------------------------------------------------------ case meta

CASE_ID_KEYS = ("case_id", "caseId", "id", "task_id", "taskId", "instance_id")
CONTRACT_KEYS = ("output_contract", "outputContract", "contract", "outputs")


def first_key(data: Any, keys: Sequence[str]) -> Any:
    if not isinstance(data, dict):
        return None
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None


def deep_find(data: Any, keys: Sequence[str], depth: int = 3) -> Any:
    found = first_key(data, keys)
    if found is not None or depth <= 0:
        return found
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, (dict, list)):
                found = deep_find(value, keys, depth - 1)
                if found is not None:
                    return found
    elif isinstance(data, list):
        for value in data[:5]:
            if isinstance(value, (dict, list)):
                found = deep_find(value, keys, depth - 1)
                if found is not None:
                    return found
    return None


def load_case(input_root: str) -> Dict[str, Any]:
    candidates = [
        os.path.join(input_root, "case.json"),
        os.path.join(input_root, "task.json"),
    ]
    case: Any = None
    for path in candidates:
        if os.path.isfile(path):
            try:
                case = read_json(path)
                break
            except Exception:
                case = None
    if case is None:
        for path in iter_files(input_root):
            if path.lower().endswith(".json") and os.path.basename(path).lower() not in {"case.json"}:
                try:
                    data = read_json(path)
                except Exception:
                    continue
                if isinstance(data, dict) and (first_key(data, CASE_ID_KEYS) or first_key(data, CONTRACT_KEYS)):
                    case = data
                    break
    case = case or {}
    case_id = first_key(case, CASE_ID_KEYS) or os.path.basename(os.path.abspath(input_root))
    contract = first_key(case, CONTRACT_KEYS)
    constraints = deep_find(case, ("constraints", "requirements", "style", "spec"))
    return {
        "case_id": str(case_id),
        "contract": contract,
        "constraints": constraints,
        "raw": case,
    }


# ----------------------------------------------------------------- plan infer

CHART_WORDS = {
    "bar": ["bar", "column", "柱状", "柱形", "条形", "直方"],
    "line": ["line", "trend", "curve", "折线", "曲线", "时间序列", "trajectory", "course"],
    "scatter": ["scatter", "correlation", "散点", "相关", "regression"],
    "box": ["box", "boxplot", "箱线", "箱型", "distribution", "分布"],
    "heatmap": ["heatmap", "heat map", "热图", "热力", "matrix", "矩阵"],
}
ERROR_WORDS = ("sd", "s.d", "sem", "s.e.m", "std", "stdev", "error", "误差", "\u00b1", "ci")
PANEL_WORDS = ("panel", "subfigure", "多面板", "分图", "a)", "(a)", "b)", "(b)", "combined")

PALETTES = {
    "okabe_ito": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#56B4E9", "#F0E442", "#666666"],
    "nature": ["#3B6FB6", "#D1495B", "#EDAE49", "#66A182", "#8D6E63", "#7E57C2", "#26A69A", "#455A64"],
    "mono": ["#1a1a1a", "#4d4d4d", "#808080", "#b3b3b3", "#d9d9d9"],
}


def _extract_title(task_text: str) -> str:
    """Pick up an explicit title instruction such as '图题：XXX' or 'Title: XXX'."""
    match = re.search(r"(?:图题|标题|figure title|title)\s*[：:]\s*(.+)", task_text, re.I)
    if not match:
        return ""
    title = match.group(1).strip().strip("\"'“”「」")
    return title.splitlines()[0][:80] if title else ""


def _mentions(text: str, word: str) -> bool:
    return word.lower() in text.lower()


def _pick_kind(task_text: str, table: Table) -> Tuple[str, List[str]]:
    rationale: List[str] = []
    kinds = [k for k, words in CHART_WORDS.items() if any(_mentions(task_text, w) for w in words)]
    numeric = table.numeric_columns()
    categorical = table.categorical_columns()
    time_like = next((c["name"] for c in numeric
                      if any(word in c["name"].lower() for word in TIME_WORDS)), None)
    if kinds:
        if time_like and "line" in kinds:
            rationale.append("task text names %s and %s increases like time -> line"
                             % (", ".join(kinds), time_like))
            return "line", rationale
        if "bar" in kinds and categorical:
            rationale.append("task text names %s and the table has categories -> bar" % ", ".join(kinds))
            return "bar", rationale
        if "heatmap" in kinds and len(numeric) >= 2:
            rationale.append("task text names %s -> heatmap" % ", ".join(kinds))
            return "heatmap", rationale
        if "scatter" in kinds and len(numeric) >= 2:
            rationale.append("task text names %s -> scatter" % ", ".join(kinds))
            return "scatter", rationale
        rationale.append("task text names chart type(s): %s" % ", ".join(kinds))
        return kinds[0], rationale
    if time_like and len(numeric) >= 2:
        rationale.append("%s increases like time -> line" % time_like)
        return "line", rationale
    if len(numeric) >= 3 and len(categorical) <= 1:
        rationale.append(">=3 numeric columns and few categories -> heatmap")
        return "heatmap", rationale
    if len(numeric) >= 2 and len(categorical) == 0:
        rationale.append("two numeric columns and no category -> scatter")
        return "scatter", rationale
    if categorical and numeric:
        levels = len(table.distinct(categorical[0]["name"]))
        if levels > 12:
            rationale.append("x has %d levels -> line" % levels)
            return "line", rationale
        rationale.append("one category and one numeric column -> bar")
        return "bar", rationale
    rationale.append("no clear shape; default to bar")
    return "bar", rationale


def _match_column(task_text: str, columns: Sequence[Dict[str, Any]]) -> Optional[str]:
    lowered = task_text.lower()
    best = None
    best_len = 0
    for col in columns:
        name = col["name"]
        if name.lower() in lowered and len(name) > best_len:
            best = name
            best_len = len(name)
        elif col["label"].lower() in lowered and len(col["label"]) > best_len:
            best = name
            best_len = len(col["label"])
    return best


TIME_WORDS = ("time", "date", "hour", "day", "week", "month", "year", "minute",
              "时间", "日期", "小时", "天", "周", "月", "年", "时刻")


def _choose_x(task_text: str, table: Table, kind: str, numeric, categorical) -> Tuple[str, List[str]]:
    """Pick the x column: an explicit category, a time axis, then the first category."""
    notes: List[str] = []
    match = _match_column(task_text, categorical)
    if match:
        notes.append("x=%s matched a category named in the task" % match)
        return match, notes
    if kind == "line":
        for col in numeric:
            if any(word in col["name"].lower() for word in TIME_WORDS):
                notes.append("x=%s looks time-like" % col["name"])
                return col["name"], notes
        for col in numeric:
            vals = [row.get(col["name"]) for row in table.parsed]
            nums = [v for v in vals if isinstance(v, (int, float))]
            if len(nums) >= 3 and all(b > a for a, b in zip(nums, nums[1:])):
                notes.append("x=%s increases monotonically" % col["name"])
                return col["name"], notes
    if categorical:
        notes.append("x=%s is the first categorical column" % categorical[0]["name"])
        return categorical[0]["name"], notes
    match = _match_column(task_text, numeric)
    if match:
        notes.append("x=%s matched a numeric column named in the task" % match)
        return match, notes
    if numeric:
        notes.append("x=%s is the first numeric column" % numeric[0]["name"])
        return numeric[0]["name"], notes
    notes.append("x=%s falls back to the first column" % table.columns[0]["name"])
    return table.columns[0]["name"], notes


def infer_plan(
    tables: Sequence[Table],
    task_text: str,
    case_id: str,
    size_mm: Sequence[float] = (180, 110),
) -> Dict[str, Any]:
    if not tables:
        return {
            "figure_id": "fig1",
            "panels": [],
            "status": "no_table",
            "rationale": ["no tabular input found"],
            "style": {"palette": "okabe_ito", "size_mm": list(size_mm), "dpi": 300},
        }
    lowered_task = task_text.lower()
    named = [t for t in tables if os.path.basename(t.path).lower() in lowered_task]
    if named:
        named.sort(key=lambda t: lowered_task.find(os.path.basename(t.path).lower()))
        pool = named + [t for t in tables if t not in named]
    else:
        pool = sorted(tables, key=lambda t: (len(t.numeric_columns()), len(t.rows)), reverse=True)
    primary = pool[0]
    kind, rationale = _pick_kind(task_text, primary)

    numeric = primary.numeric_columns()
    categorical = primary.categorical_columns()
    x_name, x_notes = _choose_x(task_text, primary, kind, numeric, categorical)
    rationale.extend(x_notes)

    x_col = primary.by_name(x_name) or primary.columns[0]

    error_name = None
    for col in primary.columns:
        lowered = col["name"].lower()
        if any(word in lowered for word in ERROR_WORDS) and col["dtype"] == "numeric":
            error_name = col["name"]
            break

    y_candidates = [c for c in numeric if c["name"] not in {x_name, error_name}]
    if not y_candidates:
        y_candidates = [c for c in numeric if c["name"] != x_name] or numeric or [primary.columns[-1]]
    y_names = [c["name"] for c in y_candidates[:4]]

    series_name = None
    for col in categorical:
        if col["name"] == x_name:
            continue
        levels = len(primary.distinct(col["name"]))
        if 1 < levels <= 8:
            series_name = col["name"]
            break

    if kind == "heatmap":
        y_names = [c["name"] for c in numeric if c["name"] != x_name][:8] or y_names

    panel = {
        "panel_id": "a",
        "table": primary.id,
        "kind": kind,
        "x": x_name,
        "y": y_names,
        "series": series_name,
        "error": error_name,
        "x_label": x_col["label"],
        "y_label": _join_labels([c for c in primary.columns if c["name"] in y_names]),
        "x_unit": x_col["unit"],
        "y_unit": next((c["unit"] for c in primary.columns if c["name"] in y_names and c["unit"]), None),
        "title": _extract_title(task_text),
    }

    units = []
    for name in y_names:
        column = primary.by_name(name) or {}
        unit = column.get("unit")
        units.append(unit)
    panels: List[Dict[str, Any]] = []
    if len(y_names) > 1 and kind in {"bar", "line", "scatter"} and len(set(units)) > 1:
        for idx, name in enumerate(y_names):
            column = primary.by_name(name) or {"label": name, "unit": None}
            panels.append(
                {
                    "panel_id": "abcd"[idx],
                    "table": primary.id,
                    "kind": kind,
                    "x": x_name,
                    "y": [name],
                    "series": series_name,
                    "error": error_name,
                    "x_label": x_col["label"],
                    "y_label": column["label"],
                    "x_unit": x_col["unit"],
                    "y_unit": column.get("unit"),
                    "title": _extract_title(task_text),
                }
            )
        rationale.append(
            "y columns carry different units (%s) -> one panel per measure"
            % ", ".join(str(u) for u in units)
        )
    else:
        panels = [panel]
    extra = [t for t in pool[1:] if len(t.numeric_columns()) >= 1]
    if extra and any(_mentions(task_text, w) for w in PANEL_WORDS):
        for idx, table in enumerate(extra[:3]):
            kind_i, kind_notes = _pick_kind(task_text, table)
            rationale.extend(kind_notes)
            nums = table.numeric_columns()
            cats = table.categorical_columns()
            x_i, x_notes = _choose_x(task_text, table, kind_i, nums, cats)
            rationale.extend(x_notes)
            y_i = [c["name"] for c in nums if c["name"] != x_i][:3] or [table.columns[-1]["name"]]
            cols = [table.by_name(n) or {"label": n, "unit": None} for n in y_i]
            panels.append(
                {
                    "panel_id": "abcdef"[idx + len(panels)],
                    "table": table.id,
                    "kind": kind_i,
                    "x": x_i,
                    "y": y_i,
                    "series": None,
                    "error": None,
                    "x_label": (table.by_name(x_i) or {}).get("label", x_i),
                    "y_label": _join_labels(cols),
                    "x_unit": (table.by_name(x_i) or {}).get("unit"),
                    "y_unit": next((c.get("unit") for c in cols if c.get("unit")), None),
                    "title": _extract_title(task_text),
                }
            )
        rationale.append("task text asks for a multi-panel figure; %d panels" % len(panels))

    return {
        "figure_id": "fig1",
        "case_id": case_id,
        "panels": panels,
        "style": {"palette": "okabe_ito", "size_mm": list(size_mm), "dpi": 300, "font": None},
        "rationale": rationale,
        "status": "planned",
    }


def _join_labels(columns: Sequence[Dict[str, Any]]) -> str:
    if not columns:
        return ""
    units = {c["unit"] for c in columns if c.get("unit")}
    if len(units) == 1 and all(c.get("unit") for c in columns):
        return "%s (%s)" % (", ".join(c["label"] for c in columns), next(iter(units)))
    labels = []
    for col in columns:
        label = col["label"]
        if col.get("unit"):
            label = "%s (%s)" % (label, col["unit"])
        labels.append(label)
    return ", ".join(labels)
