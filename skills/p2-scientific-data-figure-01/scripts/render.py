"""Matplotlib rendering for the data-figure skill.

Every drawn primitive is recorded with its source (table, row, column) so the
figure can be audited element by element.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.text import Text

from figkit import PALETTES, Table

CJK_FONTS = [
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "Source Han Sans CN",
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans SC",
    "PingFang SC",
    "WenQuanYi Zen Hei",
    "Arial Unicode MS",
]
LATIN_FONTS = ["Arial", "Helvetica", "DejaVu Sans"]

_STYLE_DONE = False


def has_cjk(text: str) -> bool:
    for ch in text:
        if "\u4e00" <= ch <= "\u9fff":
            return True
    return False


def available_fonts() -> set:
    return {f.name for f in font_manager.fontManager.ttflist}


def _has_normal_weight(name: str) -> bool:
    weights = {getattr(f, "weight", 400) for f in font_manager.fontManager.ttflist if f.name == name}
    return any(300 <= int(w) <= 500 for w in weights if isinstance(w, (int, float)))


def pick_font(texts: Sequence[str]) -> Tuple[str, List[str]]:
    available = available_fonts()
    warnings: List[str] = []
    if any(has_cjk(t) for t in texts if t):
        present = [name for name in CJK_FONTS if name in available]
        for name in present:
            if _has_normal_weight(name):
                return name, warnings
        if present:
            warnings.append("CJK fonts present but none registered at normal weight: %s" % present[0])
            return present[0], warnings
        warnings.append("no CJK font found; Chinese labels may render as boxes")
    for name in LATIN_FONTS:
        if name in available:
            return name, warnings
    return "DejaVu Sans", warnings


def configure(font: str) -> None:
    global _STYLE_DONE
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [font] + CJK_FONTS + LATIN_FONTS + ["DejaVu Sans"],
            "font.size": 8,
            "axes.titlesize": 8.5,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "legend.fontsize": 7,
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.width": 0.8,
            "ytick.major.width": 0.8,
            "xtick.major.size": 3,
            "ytick.major.size": 3,
            "lines.linewidth": 1.0,
            "lines.markersize": 3.5,
            "patch.linewidth": 0.4,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "axes.unicode_minus": False,
            "savefig.transparent": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )
    _STYLE_DONE = True


def _colors(style: Dict[str, Any], count: int) -> List[str]:
    palette = PALETTES.get(style.get("palette", "okabe_ito"), PALETTES["okabe_ito"])
    if count <= len(palette):
        return palette[:count]
    return [palette[i % len(palette)] for i in range(count)]


def _label_with_unit(label: str, unit: Optional[str]) -> str:
    label = (label or "").strip()
    if unit and unit not in label:
        return "%s (%s)" % (label, unit)
    return label


def _col_label(table: Table, name: str) -> str:
    column = table.by_name(name) or {}
    return column.get("label") or name


HATCHES = ["", "//", "\\\\", "..", "xx", "++", "oo", "--"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def _hatch(index: int, groups: int) -> Optional[str]:
    return HATCHES[index % len(HATCHES)] if groups >= 4 else None


def _marker(index: int, groups: int) -> str:
    return MARKERS[index % len(MARKERS)] if groups >= 4 else "o"


def _ordered(values: Sequence[Any], numeric: bool) -> List[Any]:
    seen: List[Any] = []
    for value in values:
        if value is None or str(value).strip() == "":
            continue
        if value not in seen:
            seen.append(value)
        if len(seen) > 200:
            break
    if numeric:
        try:
            return sorted(seen, key=lambda v: float(str(v).replace(",", "")))
        except (TypeError, ValueError):
            return seen
    return seen


def _pad_y(ax, fraction: float = 0.10, bottom_zero: bool = False) -> None:
    """Keep the top tick label away from the canvas edge.

    If the padded limit lands exactly on a major tick, the tick label would sit
    on the axes edge and be clipped; nudge the limit until the top tick is
    strictly below it.
    """
    low, high = ax.get_ylim()
    if high <= low:
        return
    top = high + (high - low) * fraction
    ax.set_ylim(low, top)
    for _ in range(4):
        ticks = [t for t in ax.get_yticks() if t > low]
        if not ticks or ticks[-1] < top - (high - low) * 1e-6:
            break
        top += (high - low) * 0.02
        ax.set_ylim(low, top)
    if bottom_zero and low >= 0:
        ax.set_ylim(0, ax.get_ylim()[1])


def _render_bar(ax, panel, table: Table, style) -> Dict[str, Any]:
    x_name, y_names = panel["x"], panel["y"]
    series_name = panel.get("series")
    error_name = panel.get("error")
    rows = table.rows
    x_numeric = (table.by_name(x_name) or {}).get("dtype") == "numeric"
    cats = _ordered([row.get(x_name) for row in rows], x_numeric)
    cat_index = {c: i for i, c in enumerate(cats)}
    series_values = _ordered([row.get(series_name) for row in rows], False) if series_name else [None]
    groups = len(series_values) * len(y_names)
    colors = _colors(style, max(1, groups))
    width = 0.8 / max(1, groups)
    elements: List[Dict[str, Any]] = []
    drawn = 0
    for y_idx, y_name in enumerate(y_names):
        for si, series in enumerate(series_values):
            gidx = y_idx * len(series_values) + si
            xs, ys, es, refs = [], [], [], []
            categories_seen = set()
            for ri, row in enumerate(rows):
                if series_name and row.get(series_name) != series:
                    continue
                val = table.parsed[ri].get(y_name)
                if val is None or row.get(x_name) is None:
                    continue
                category = row[x_name]
                if category in categories_seen:
                    raise ValueError(f"Multiple rows for category {category!r}, series {series!r}, measure {y_name!r}; provide explicit aggregation or another grouping column")
                categories_seen.add(category)
                xs.append(cat_index[category] + (gidx - (groups - 1) / 2.0) * width)
                ys.append(val)
                err = table.sd[ri].get(y_name) if ri < len(table.sd) else None
                if error_name:
                    err = table.parsed[ri].get(error_name)
                if err is not None and (not math.isfinite(err) or err < 0):
                    raise ValueError(f"Invalid error magnitude at data row {table.row_numbers[ri]}")
                es.append(err)
                refs.append((ri, {"table": table.id, "row": table.row_numbers[ri], "column": y_name}))
            if not xs:
                continue
            label = series if series_name else (_col_label(table, y_name) if len(y_names) > 1 else None)
            if series_name and len(y_names) > 1:
                label = f"{_col_label(table, y_name)} / {series}"
            bars = ax.bar(
                xs,
                ys,
                width=width * 0.92,
                color=colors[gidx % len(colors)],
                edgecolor="#222222",
                linewidth=0.4,
                label=label,
                yerr=[float("nan") if err is None else err for err in es] if any(err is not None for err in es) else None,
                capsize=2.0,
                error_kw={"elinewidth": 0.6, "capthick": 0.6, "ecolor": "#333333"},
                hatch=_hatch(gidx, groups),
                zorder=2,
            )
            drawn += len(xs)
            for patch, value, err, (ri, ref) in zip(bars, ys, es, refs):
                element_id = f"{panel['panel_id']}.bar.{gidx}.{ref['row']}"
                patch.set_gid(element_id)
                elements.append(
                    {
                        "element_id": element_id,
                        "panel": panel["panel_id"],
                        "mark": "bar",
                        "series": label,
                        "x": table.rows[ri][x_name],
                        "x_source": {**ref, "column": x_name},
                        "value": value,
                        "error": err,
                        "error_source": {**ref, "column": error_name or y_name} if err is not None else None,
                        "source": ref,
                    }
                )
    ax.set_xticks(range(len(cats)))
    labels = [str(c) for c in cats]
    ax.set_xticklabels(labels, rotation=30 if (len(labels) > 4 and max(len(s) for s in labels) > 8) else 0,
                       ha="right" if (len(labels) > 4 and max(len(s) for s in labels) > 8) else "center")
    ax.set_xlabel(panel.get("x_label") or x_name)
    ax.set_ylabel(_label_with_unit(panel.get("y_label") or ", ".join(y_names), panel.get("y_unit")))
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
    if series_name or len(y_names) > 1:
        ax.legend(frameon=False, loc="best")
    _pad_y(ax, bottom_zero=True)
    return {"elements": elements, "drawn": drawn, "categories": len(cats)}


def _render_line(ax, panel, table: Table, style) -> Dict[str, Any]:
    x_name, y_names = panel["x"], panel["y"]
    series_name = panel.get("series")
    series_values = _ordered([row.get(series_name) for row in table.rows], False) if series_name else [None]
    groups = len(series_values) if series_name else max(1, len(y_names))
    colors = _colors(style, max(1, groups))
    elements: List[Dict[str, Any]] = []
    drawn = 0
    for y_idx, y_name in enumerate(y_names):
        for si, series in enumerate(series_values):
            gidx = si if series_name else y_idx
            points = []
            for ri, row in enumerate(table.rows):
                if series_name and row.get(series_name) != series:
                    continue
                xv = table.parsed[ri].get(x_name)
                yv = table.parsed[ri].get(y_name)
                if xv is None or yv is None:
                    continue
                points.append((xv, yv, ri))
            if not points:
                continue
            points.sort(key=lambda p: p[0])
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            label = series if series_name else (_col_label(table, y_name) if len(y_names) > 1 else None)
            ax.plot(xs, ys, marker=_marker(gidx, groups), color=colors[gidx % len(colors)], label=label, zorder=2)
            drawn += len(points)
            for xv, yv, ri in points:
                elements.append(
                    {
                        "element_id": "%s.%s.%d" % (panel["panel_id"], y_name, ri),
                        "panel": panel["panel_id"],
                        "mark": "point",
                        "series": label,
                        "x": xv,
                        "value": yv,
                        "source": {"table": table.id, "row": table.row_numbers[ri], "column": y_name},
                    }
                )
    ax.set_xlabel(_label_with_unit(panel.get("x_label") or x_name, panel.get("x_unit")))
    ax.set_ylabel(_label_with_unit(panel.get("y_label") or ", ".join(y_names), panel.get("y_unit")))
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
    if series_name or len(y_names) > 1:
        ax.legend(frameon=False, loc="best")
    _pad_y(ax)
    return {"elements": elements, "drawn": drawn, "categories": None}


def _render_scatter(ax, panel, table: Table, style) -> Dict[str, Any]:
    x_name, y_names = panel["x"], panel["y"]
    series_name = panel.get("series")
    series_values = _ordered([row.get(series_name) for row in table.rows], False) if series_name else [None]
    groups = len(series_values) if series_name else max(1, len(y_names))
    colors = _colors(style, max(1, groups))
    elements: List[Dict[str, Any]] = []
    drawn = 0
    for y_idx, y_name in enumerate(y_names):
        for si, series in enumerate(series_values):
            gidx = si if series_name else y_idx
            xs, ys, ris = [], [], []
            for ri, row in enumerate(table.rows):
                if series_name and row.get(series_name) != series:
                    continue
                xv = table.parsed[ri].get(x_name)
                yv = table.parsed[ri].get(y_name)
                if xv is None or yv is None:
                    continue
                xs.append(xv)
                ys.append(yv)
                ris.append(ri)
            if not xs:
                continue
            label = series if series_name else (_col_label(table, y_name) if len(y_names) > 1 else None)
            ax.scatter(xs, ys, s=14, color=colors[gidx % len(colors)], edgecolor="white",
                       marker=_marker(gidx, groups), linewidth=0.3, label=label, zorder=2)
            drawn += len(xs)
            for xv, yv, ri in zip(xs, ys, ris):
                elements.append(
                    {
                        "element_id": "%s.%s.%d" % (panel["panel_id"], y_name, ri),
                        "panel": panel["panel_id"],
                        "mark": "point",
                        "series": label,
                        "x": xv,
                        "value": yv,
                        "source": {"table": table.id, "row": table.row_numbers[ri], "column": y_name},
                    }
                )
    ax.set_xlabel(_label_with_unit(panel.get("x_label") or x_name, panel.get("x_unit")))
    ax.set_ylabel(_label_with_unit(panel.get("y_label") or ", ".join(y_names), panel.get("y_unit")))
    ax.set_axisbelow(True)
    ax.grid(True, color="#e6e6e6", linewidth=0.5)
    if series_name or len(y_names) > 1:
        ax.legend(frameon=False, loc="best")
    _pad_y(ax)
    return {"elements": elements, "drawn": drawn, "categories": None}


def _render_box(ax, panel, table: Table, style) -> Dict[str, Any]:
    x_name, y_names = panel["x"], panel["y"]
    series_name = panel.get("series")
    cats = _ordered([row.get(x_name) for row in table.rows], False)
    series_values = _ordered([row.get(series_name) for row in table.rows], False) if series_name else [None]
    group_count = len(series_values) if series_name else max(1, len(cats))
    colors = _colors(style, max(1, group_count))
    elements: List[Dict[str, Any]] = []
    drawn = 0
    width = 0.7 / max(1, len(series_values))
    for y_idx, y_name in enumerate(y_names):
        for si, series in enumerate(series_values):
            data, positions = [], []
            for ci, cat in enumerate(cats):
                pairs = []
                for ri, row in enumerate(table.rows):
                    if row.get(x_name) != cat:
                        continue
                    if series_name and row.get(series_name) != series:
                        continue
                    val = table.parsed[ri].get(y_name)
                    if val is not None:
                        pairs.append((val, table.row_numbers[ri]))
                if pairs:
                    data.append([v for v, _ in pairs])
                    positions.append(ci + (si - (len(series_values) - 1) / 2.0) * width)
                    for v, row_no in pairs:
                        elements.append(
                            {
                                "element_id": "%s.%s.%d.%d.%d" % (panel["panel_id"], y_name, ci, si, row_no),
                                "panel": panel["panel_id"],
                                "mark": "box",
                                "series": series if series_name else y_name,
                                "x": cat,
                                "value": v,
                                "source": {"table": table.id, "row": row_no, "column": y_name},
                            }
                        )
            if not data:
                continue
            bp = ax.boxplot(
                data,
                positions=positions,
                widths=width * 0.85,
                patch_artist=True,
                showfliers=True,
                medianprops={"color": "#222222", "linewidth": 0.8},
                boxprops={"linewidth": 0.6},
                whiskerprops={"linewidth": 0.6},
                capprops={"linewidth": 0.6},
                flierprops={"marker": "o", "markersize": 2, "markerfacecolor": "none",
                            "markeredgecolor": "#666666", "markeredgewidth": 0.4},
            )
            for i, patch in enumerate(bp["boxes"]):
                patch.set_facecolor(colors[(si if series_name else i) % len(colors)])
                patch.set_alpha(0.55)
            drawn += len(data)
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels([str(c) for c in cats],
                       rotation=30 if (len(cats) > 4 and max(len(str(c)) for c in cats) > 8) else 0,
                       ha="right" if (len(cats) > 4 and max(len(str(c)) for c in cats) > 8) else "center")
    ax.set_xlabel(panel.get("x_label") or x_name)
    ax.set_ylabel(_label_with_unit(panel.get("y_label") or ", ".join(y_names), panel.get("y_unit")))
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
    _pad_y(ax, bottom_zero=True)
    return {"elements": elements, "drawn": drawn, "categories": len(cats)}


def _render_heatmap(ax, panel, table: Table, style, fig) -> Dict[str, Any]:
    x_name, y_names = panel["x"], panel["y"]
    cats = _ordered([row.get(x_name) for row in table.rows], False)
    matrix = np.full((len(y_names), len(cats)), np.nan)
    row_of_cat: Dict[Any, Any] = {}
    for yi, y_name in enumerate(y_names):
        for ri, row in enumerate(table.rows):
            if row.get(x_name) in cats and ri < len(table.parsed):
                val = table.parsed[ri].get(y_name)
                if val is not None:
                    matrix[yi, cats.index(row.get(x_name))] = val
                    row_of_cat[row.get(x_name)] = table.row_numbers[ri]
    if np.all(np.isnan(matrix)):
        raise ValueError("heatmap has no numeric values")
    finite = matrix[np.isfinite(matrix)]
    cmap = "RdBu_r" if finite.min() < 0 < finite.max() else "viridis"
    im = ax.imshow(matrix, aspect="auto", cmap=cmap)
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels([str(c) for c in cats], rotation=30 if len(cats) > 4 else 0,
                       ha="right" if len(cats) > 4 else "center")
    ax.set_yticks(range(len(y_names)))
    ax.set_yticklabels([(table.by_name(y) or {}).get("label", y) for y in y_names])
    ax.set_xlabel(panel.get("x_label") or x_name)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    unit = panel.get("y_unit") or next(((table.by_name(y) or {}).get("unit") for y in y_names), None)
    if unit:
        cbar.set_label(unit, fontsize=7)
    cbar.ax.tick_params(labelsize=6)
    elements: List[Dict[str, Any]] = []
    annotate = len(cats) * len(y_names) <= 64
    for yi, y_name in enumerate(y_names):
        for ci, cat in enumerate(cats):
            val = matrix[yi, ci]
            if not np.isfinite(val):
                continue
            if annotate:
                ax.text(ci, yi, "%.3g" % val, ha="center", va="center", fontsize=6,
                        color="white" if abs(val) > (np.nanmax(np.abs(matrix)) * 0.55) else "#222222")
            elements.append(
                {
                    "element_id": "%s.%s.%d" % (panel["panel_id"], y_name, ci),
                    "panel": panel["panel_id"],
                    "mark": "cell",
                    "series": y_name,
                    "x": cat,
                    "value": float(val),
                    "source": {"table": table.id, "row": row_of_cat.get(cat), "column": y_name},
                }
            )
    return {"elements": elements, "drawn": len(cats) * len(y_names), "categories": len(cats)}


def _layout(panel_count: int, width_mm: float = 180.0) -> Tuple[int, int]:
    if panel_count <= 1:
        return 1, 1
    if width_mm < 120 and panel_count <= 3:
        return panel_count, 1
    if panel_count == 2:
        return 1, 2
    if panel_count == 3:
        return 1, 3
    if panel_count == 4:
        return 2, 2
    cols = 3
    rows = (panel_count + cols - 1) // cols
    return rows, cols


def render_figure(
    plan: Dict[str, Any],
    tables: Dict[str, Table],
    outdir: str,
    all_text: str = "",
) -> Dict[str, Any]:
    style = plan.get("style") or {}
    size_mm = style.get("size_mm") or [180, 110]
    dpi = int(style.get("dpi") or 300)
    panels = plan.get("panels") or []
    if not panels:
        raise ValueError("plan has no panels")

    labels = []
    for panel in panels:
        labels.extend([panel.get("x_label") or "", panel.get("y_label") or "", panel.get("title") or ""])
    font, warnings = pick_font(labels)
    requested = style.get("font")
    if requested:
        if requested in available_fonts():
            font = requested
        else:
            warnings.append("requested font %s is not installed; using %s" % (requested, font))
    if not _STYLE_DONE:
        configure(font)

    width_in = float(size_mm[0]) / 25.4
    height_in = float(size_mm[1]) / 25.4
    try:
        fig = plt.figure(figsize=(width_in, height_in), layout="constrained")
    except TypeError:
        fig = plt.figure(figsize=(width_in, height_in))
        try:
            fig.set_layout_engine("constrained")
        except Exception:
            pass

    rows, cols = _layout(len(panels), float(size_mm[0]))
    gs = fig.add_gridspec(rows, cols)
    elements: List[Dict[str, Any]] = []
    panel_reports: List[Dict[str, Any]] = []
    failed: List[Dict[str, Any]] = []

    for idx, panel in enumerate(panels):
        ax = fig.add_subplot(gs[idx // cols, idx % cols])
        table = tables.get(panel.get("table")) or next(iter(tables.values()))
        kind = panel.get("kind", "bar")
        try:
            if kind == "bar":
                result = _render_bar(ax, panel, table, style)
            elif kind == "line":
                result = _render_line(ax, panel, table, style)
            elif kind == "scatter":
                result = _render_scatter(ax, panel, table, style)
            elif kind == "box":
                result = _render_box(ax, panel, table, style)
            elif kind == "heatmap":
                result = _render_heatmap(ax, panel, table, style, fig)
            else:
                raise ValueError("unsupported panel kind: %s" % kind)
            elements.extend(result["elements"])
            if panel.get("title"):
                ax.set_title(panel["title"], loc="left")
            if len(panels) > 1:
                ax.text(-0.12, 1.06, panel.get("panel_id", "a"), transform=ax.transAxes,
                        fontsize=9, fontweight="bold", va="top")
            panel_reports.append(
                {
                    "panel_id": panel.get("panel_id"),
                    "kind": kind,
                    "table": table.id,
                    "drawn": result.get("drawn"),
                    "categories": result.get("categories"),
                    "status": "ok",
                }
            )
        except Exception as exc:  # keep other panels, report this one
            ax.text(0.5, 0.5, "panel %s failed: %s" % (panel.get("panel_id"), exc),
                    ha="center", va="center", fontsize=7, color="#b00020", transform=ax.transAxes,
                    wrap=True)
            panel_reports.append(
                {"panel_id": panel.get("panel_id"), "kind": kind, "status": "failed", "error": str(exc)}
            )
            failed.append({"panel_id": panel.get("panel_id"), "error": str(exc)})

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bbox = fig.bbox
    tick_axis: Dict[int, Any] = {}
    for axis in fig.axes:
        for tick_text in list(axis.get_xticklabels()) + list(axis.get_yticklabels()):
            tick_axis[id(tick_text)] = axis
    clipped = []
    for text in fig.findobj(Text):
        if not text.get_visible():
            continue
        content = text.get_text()
        if not content or not content.strip():
            continue
        if id(text) in tick_axis:
            # ticks outside the current view limits are not drawn at all
            axis = tick_axis[id(text)]
            position = text.get_position()
            x0, x1 = sorted(axis.get_xlim())
            y0, y1 = sorted(axis.get_ylim())
            if not (x0 - 1e-9 <= position[0] <= x1 + 1e-9 and y0 - 1e-9 <= position[1] <= y1 + 1e-9):
                continue
        try:
            extent = text.get_window_extent(renderer)
        except Exception:
            continue
        if (extent.x0 < bbox.x0 - 1 or extent.x1 > bbox.x1 + 1
                or extent.y0 < bbox.y0 - 1 or extent.y1 > bbox.y1 + 1):
            clipped.append(content.strip()[:60])

    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir, plan.get("figure_id", "fig1"))
    svg_path, pdf_path, png_path = base + ".svg", base + ".pdf", base + ".png"
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(pdf_path, format="pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(png_path, format="png", dpi=dpi, metadata={"Software": None})
    plt.close(fig)

    if len(elements) > 20000:
        warnings.append("element map truncated to 20000 entries")
        elements = elements[:20000]

    return {
        "files": {"svg": svg_path, "pdf": pdf_path, "png": png_path},
        "elements": elements,
        "panels": panel_reports,
        "failed_panels": failed,
        "clipped_text": clipped,
        "fig_size_mm": list(size_mm),
        "dpi": dpi,
        "font": font,
        "warnings": warnings,
    }
