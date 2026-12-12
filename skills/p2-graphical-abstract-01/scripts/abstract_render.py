"""Structured Graphical Abstract panels with real source-bound bar data.

The four narrative roles and all statements come from the reviewed JSON plan.
Bar values are read again from the selected source rows/columns, never generated.
"""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

from schematic_core import configure_matplotlib, text_lines, PALETTE

ROLE_LABELS = {"problem": "研究问题", "method": "方法路线", "result": "核心结果", "conclusion": "结论与边界"}
ROLE_COLORS = {"problem": "#2166AC", "method": "#762A83", "result": "#1B7837", "conclusion": "#F1A340"}
ROLES = ("problem", "method", "result", "conclusion")


def render_abstract(plan: Dict[str, Any], output_dir: str, input_root: str, figure_id: str = "fig1") -> Dict[str, Any]:
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    panels = {p["role"]: p for p in plan.get("panels", [])}
    all_text = plan.get("title", "") + "".join(str(p.get("title", "")) + str(p.get("claim", "")) for p in panels.values())
    font_info = configure_matplotlib([all_text] + [str(p.get("bullets", [])) + str(p.get("visual", {})) for p in panels.values()])
    font = font_info["font"]
    width = float(plan.get("layout", {}).get("width_mm", 200))
    height = float(plan.get("layout", {}).get("height_mm", 126))
    if plan.get("layout", {}).get("single_column"):
        width = min(width, 180)
    paths = {s: str(Path(output_dir) / (figure_id + "." + s)) for s in ("svg", "pdf", "png")}
    fig = plt.figure(figsize=(width / 25.4, height / 25.4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, width); ax.set_ylim(height, 0); ax.axis("off")
    ax.text(width / 2, 7, plan.get("title", "Graphical Abstract"), fontsize=10, fontweight="bold", ha="center", va="center", color="#222222")
    if plan.get("subtitle"):
        ax.text(width / 2, 13, plan["subtitle"], fontsize=5.5, ha="center", va="center", color="#666666")
    # A 3-panel narrative flow with a full-width, source-limited conclusion band.
    usable = width - 16
    band_h = max(22, height * .19)
    band_y = height - 8 - band_h
    body_h = band_y - 27
    panel_regions = {
        "problem": (8, 20, usable * 0.235, body_h),
        "method": (8 + usable * 0.255, 20, usable * 0.32, body_h),
        "result": (8 + usable * 0.595, 20, usable * 0.405, body_h),
        "conclusion": (8, band_y, usable, band_h),
    }
    records, links = [], []
    for role in ROLES:
        panel = panels[role]
        x, y, w, h = panel_regions[role]
        color = ROLE_COLORS[role]
        patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=1,rounding_size=2",
                               facecolor="#F7FBFF" if role != "conclusion" else "#FEF8EF",
                               edgecolor=color, linewidth=0.9)
        patch.set_gid("panel_%s" % role); ax.add_patch(patch)
        ax.text(x + 4, y + 5, panel.get("title", ROLE_LABELS[role]), fontsize=7.2, fontweight="bold",
                va="top", color=color).set_gid("panel_title_%s" % role)
        fits = True
        if role == "conclusion":
            fits = _text_block(ax, panel.get("claim", ""), (x+4,y+12,w-8,h-15), font, "conclusion_claim")
        elif panel.get("visual"):
            fits = _text_block(ax, panel.get("claim", ""), (x+4,y+13,w-8,13), font, "claim_"+role, 6.8)
            _visual_panel(ax, (x+4,y+30,w-8,h-34), panel["visual"], role, records, links, font)
        elif role != "result" or not panel.get("data"):
            bullets = panel.get("bullets", [])
            claim_h = (h-19)*.52 if bullets else h-19
            fits = _text_block(ax, panel.get("claim", ""), (x+4,y+14,w-8,claim_h), font, "claim_"+role)
            for j, bullet in enumerate(bullets):
                slot = (h-20-claim_h)/max(1,len(bullets))
                fits = _text_block(ax, "• "+bullet, (x+4,y+15+claim_h+j*slot,w-8,slot), font, "bullet_%s_%d"%(role,j), 6.2) and fits
        else:
            _bar_panel(fig, ax, x, y, w, h, panel, input_root, records, font)
        records.append({"id": "panel_%s" % role, "type": role, "role": role, "label": panel.get("title", ""),
                        "x_mm": x + w / 2, "y_mm": y + h / 2, "width_mm": w, "height_mm": h,
                        "layer": "story", "source": panel.get("source", {}), "text_fits": fits})
    for left, right in (("problem", "method"), ("method", "result")):
        x1, y1, w1, _ = panel_regions[left]
        x2, y2, _, __ = panel_regions[right]
        arrow = FancyArrowPatch((x1 + w1 + 0.5, y1 + 32), (x2 - 0.5, y2 + 32), arrowstyle="-|>", mutation_scale=12,
                                linewidth=1.2, color="#666666")
        arrow.set_gid("story_%s_to_%s" % (left, right)); ax.add_patch(arrow)

    fig.canvas.draw()
    canvas = fig.bbox
    clipped_text = []
    for axis in fig.axes:
        tick_labels = axis.get_xticklabels() + axis.get_yticklabels() if axis.axison else []
        for artist in list(axis.texts) + [axis.title] + tick_labels:
            if not artist.get_visible() or not artist.get_text():
                continue
            box = artist.get_window_extent(fig.canvas.get_renderer())
            if box.x0 < canvas.x0 or box.y0 < canvas.y0 or box.x1 > canvas.x1 or box.y1 > canvas.y1:
                clipped_text.append(artist.get_text())
    if clipped_text:
        records[0]["text_fits"] = False
    # Ordered reading uses shape labels; the last band does not imply a new causal edge.
    dpi = int(plan.get("export", {}).get("dpi", 300))
    fig.savefig(paths["svg"], format="svg")
    fig.savefig(paths["pdf"], format="pdf")
    fig.savefig(paths["png"], format="png", dpi=dpi)
    plt.close(fig)
    return {"files": paths, "font": font_info, "dimensions": {"width_mm": width, "height_mm": height},
            "elements": records, "relations": links, "text_outside_canvas": clipped_text, "panels": [p.get("role") for p in panels.values()],
            "data_row_count": len([r for r in records if r.get("type") == "raw_numeric_display"])}


def _bar_panel(fig: Any, ax: Any, x: float, y: float, w: float, h: float,
               panel: Dict[str, Any], root: str, records: List[Dict[str, Any]], font: str) -> None:
    """Read exact declared rows (1-based, including header) and draw a plain bar chart."""
    data = panel["data"]
    source = data["source"]
    path = source["path"]
    path = path if os.path.isabs(path) else os.path.join(root, path)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    selected = data["rows"]
    if not selected or any(type(i) is not int or i < 2 or i > len(rows) + 1 for i in selected) or len(selected)!=len(set(selected)):
        raise ValueError("data rows must be explicit 1-based sheet row indices, including the header row")
    selected_records = [rows[i - 2] for i in selected]
    category = data["category_field"]
    value = data["value_field"]
    entries = []
    for row_number, row in zip(selected, selected_records):
        original = row[value]
        numeric = float(original)
        if not math.isfinite(numeric):
            raise ValueError("non-finite chart value at row %s" % row_number)
        entries.append({"label": row[category], "raw": original, "value": numeric, "row": row_number})
    if h <= 42:
        raise ValueError("result chart has insufficient height; enlarge the allowed canvas or use a custom native layout")
    chart = fig.add_axes([(x+6) / float(fig.get_figwidth() * 25.4), (fig.get_figheight() * 25.4 - (y + h - 20)) / float(fig.get_figheight() * 25.4),
                          (w - 12) / float(fig.get_figwidth() * 25.4), (h - 40) / float(fig.get_figheight() * 25.4)])
    chart.set_xlim(0, len(entries))
    lower, upper = min(0,min(e["value"] for e in entries)), max(0,max(e["value"] for e in entries))
    span = upper-lower or 1
    chart.set_ylim(lower-.18*span if lower<0 else 0, upper+.18*span)
    chart.axhline(0,color="#666666",linewidth=.6)
    chart.set_xticks([]); chart.set_yticks([])
    for spine in chart.spines.values():
        spine.set_color("#999999"); spine.set_linewidth(0.6)
    for i, entry in enumerate(entries):
        rect = chart.bar(i + 0.5, entry["value"], width=0.58, color="#2166AC" if i == 0 else "#1B7837", linewidth=0.6)[0]
        rect.set_gid("data_bar_%d" % entry["row"])
        number=chart.text(i + 0.5, entry["value"] + (.03*span if entry["value"]>=0 else -.03*span), entry["raw"], fontsize=6,
                   ha="center", va="bottom" if entry["value"]>=0 else "top", color="#222222")
        number.set_gid("data_value_%d" % entry["row"])
        lane=(w-12)/len(entries)
        lines=text_lines(entry["label"],lane-1,6,font)
        category_text=chart.text(i+.5,-.10,"\n".join(lines),transform=chart.get_xaxis_transform(),fontsize=6,ha="center",va="top",clip_on=False)
        category_text.set_gid("data_category_%d"%entry["row"])
        # Record the actual printed number, not an estimated chart cell.
        renderer=fig.canvas.get_renderer()
        mm=25.4/fig.dpi
        box=number.get_window_extent(renderer)
        cat=category_text.get_window_extent(renderer)
        fits=(max(box.width,cat.width)*mm<=lane and
              fig.get_figheight()*25.4-cat.y0*mm<=y+h-9 and
              box.y0>=chart.bbox.y0 and box.y1<=chart.bbox.y1)
        records.append({"id": "data_value_%d" % entry["row"], "type": "raw_numeric_display",
                        "x_mm": box.x0*mm, "y_mm": fig.get_figheight()*25.4-box.y1*mm,
                        "width_mm": box.width*mm, "height_mm": box.height*mm, "layer": "data",
                        "value": entry["value"], "raw_value": entry["raw"],
                        "category": entry["label"], "category_column": category, "panel": "result",
                        "source": {"path": source["path"], "row": entry["row"], "column": value, "quote": source.get("quote", "")},
                        "text_fits": bool(fits)})
    chart.set_title(data.get("axis_label", value), fontsize=5.5, color="#333333", pad=2)
    fits = _text_block(ax, panel.get("claim", ""), (x+3,y+h-9,w-6,8), font, "chart_claim", 6.2)
    if not fits:
        records[-1]["text_fits"] = False


def _text_block(ax, text, box, font, gid, size=7.0, center=False):
    """Keep the full text; return false if it cannot fit at a legible size."""
    x,y,w,h = box
    while True:
        lines = text_lines(str(text), w, size, font)
        leading = size*25.4/72*1.28
        if len(lines)*leading <= h or size <= 6:
            break
        size = max(6,size-.25)
    for i,line in enumerate(lines):
        offset=max(0,(h-len(lines)*leading)/2) if center else 0
        ax.text(x+w/2,y+offset+leading*(i+.5),line,fontsize=size,ha="center",va="center",color="#222222").set_gid(gid+"_%d"%i)
    return len(lines)*leading <= h


def _visual_panel(ax, box, visual, role, records, links, font):
    """A small editable entity-relation diagram; arrows retain source semantics."""
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
    x,y,w,h = box
    nodes={}
    for i,e in enumerate(visual["entities"]):
        fx,fy=e.get("position",[.5,(i+.5)/len(visual["entities"])])
        nw,nh=min(w*.7,32),min(12,h/max(1,len(visual["entities"]))*0.7)
        nx,ny=x+fx*w,y+fy*h
        color=PALETTE.get(e.get("kind"),"#2166AC")
        patch=FancyBboxPatch((nx-nw/2,ny-nh/2),nw,nh,boxstyle="round,pad=.3,rounding_size=1.5",facecolor="#F0F7FA",edgecolor=color,linewidth=.8)
        eid=role+"_"+e["id"];patch.set_gid("entity_"+eid);ax.add_patch(patch)
        fit=_text_block(ax,e["label"],(nx-nw/2+1,ny-nh/2,nw-2,nh),font,"label_"+eid,6.5,center=True)
        nodes[e["id"]]=(nx,ny,nw,nh,patch)
        records.append({"id":eid,"type":"scientific_entity","label":e["label"],"panel":role,"source":e["source"],"x_mm":nx,"y_mm":ny,"width_mm":nw,"height_mm":nh,"text_fits":fit})
    for i,r in enumerate(visual.get("relations",[])):
        sx,sy,sw,sh,sp=nodes[r["source"]];tx,ty,tw,th,tp=nodes[r["target"]]
        kind=r["relation"];color="#B2182B" if kind=="inhibition" else "#555555"
        style="-" if kind in {"inhibition","association","binding"} else "-|>"
        arrow=FancyArrowPatch((sx,sy),(tx,ty),patchA=sp,patchB=tp,arrowstyle=style,mutation_scale=6,shrinkA=1,shrinkB=1,connectionstyle="arc3,rad=.2" if kind=="feedback" else "arc3,rad=0",linestyle="--" if kind=="feedback" else "-",color=color,linewidth=.8)
        arrow.set_gid("relation_%s_%d"%(role,i));ax.add_patch(arrow)
        if kind=="inhibition":
            dx,dy=tx-sx,ty-sy;norm=math.hypot(dx,dy) or 1
            fraction=min(tw/2/abs(dx) if dx else float('inf'),th/2/abs(dy) if dy else float('inf'))
            ex,ey=tx-dx*fraction,ty-dy*fraction
            cap,=ax.plot([ex-1.5*dy/norm,ex+1.5*dy/norm],[ey+1.5*dx/norm,ey-1.5*dx/norm],color=color,linewidth=1)
            cap.set_gid("inhibition_cap_%s_%d"%(role,i))
        if r.get("label"):
            ax.text((sx+tx)/2+2,(sy+ty)/2,r["label"],fontsize=6,ha="left",va="center",bbox={"facecolor":"white","edgecolor":"none","pad":.2}).set_gid("edge_label_%s_%d"%(role,i))
        links.append(dict(r,panel=role,id="relation_%s_%d"%(role,i)))
