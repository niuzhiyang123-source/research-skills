"""Biological edge encodings and a legend using exactly those encodings."""

STYLES = {
    "activation": ("#666666", "-"),
    "inhibition": ("#B2182B", "-"),
    "binding": ("#1B7837", ":"),
    "phosphorylation": ("#B2182B", "-"),
    "ubiquitination": ("#762A83", "-."),
    "translocation": ("#2166AC", "--"),
    "association": ("#999999", ":"),
}
LABELS = {
    "activation": "激活 / Activation", "inhibition": "抑制 / Inhibition",
    "binding": "结合 / Binding", "phosphorylation": "磷酸化 / Phos.",
    "ubiquitination": "泛素化 / Ubiquitination", "translocation": "转运 / Translocation",
    "association": "关联 / Association",
}


def relation_style(kind: str):
    return STYLES.get(kind, ("#666666", "-"))


def draw_legend(ax, plan, dimensions, entities, relations, palette):
    items = [(r.relation, "relation") for r in relations if r.relation in STYLES]
    seen = set()
    unique = []
    for item in items:
        if item[0] not in seen:
            unique.append(item)
            seen.add(item[0])
    for kind in ("gene", "protein", "complex", "receptor", "cell"):
        if any(str(e.get("kind")) == kind for e in plan.get("entities", [])):
            unique.append((kind, "entity"))
    columns = min(4, max(1, len(unique)))
    for i, (kind, item_type) in enumerate(unique):
        x = 5 + (i % columns) * (dimensions["width_mm"] - 9) / columns
        y = dimensions["height_mm"] - 8 + (i // columns) * 4.5
        if item_type == "relation":
            color, style = relation_style(kind)
            ax.plot([x, x + 7], [y, y], color=color, linewidth=0.8, linestyle=style)
            if kind == "inhibition":
                ax.plot([x + 7, x + 7], [y - 1.5, y + 1.5], color=color, linewidth=0.9)
            elif kind != "binding" and kind != "association":
                ax.plot([x + 5.5, x + 7, x + 5.5], [y - 1.2, y, y + 1.2], color=color, linewidth=0.7)
            ax.text(x + 9, y, LABELS[kind], fontsize=4.9, va="center", color="#555555")
        else:
            ax.scatter([x + 3], [y], s=13, facecolor="#F7FBFF", edgecolor=palette.get(kind, "#2166AC"), linewidths=0.8)
            ax.text(x + 9, y, {"gene": "基因（斜体）", "protein": "蛋白 / Protein", "complex": "复合物 / Complex", "receptor": "受体 / Receptor", "cell": "细胞 / Cell"}[kind],
                    fontsize=4.9, va="center", color=palette.get(kind, "#2166AC"),
                    fontstyle="italic" if kind == "gene" else "normal")
