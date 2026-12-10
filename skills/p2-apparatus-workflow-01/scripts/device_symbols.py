"""Small vector apparatus glyphs. Geometry is chosen only from source labels."""

from __future__ import annotations

from matplotlib.patches import Rectangle, Polygon, Circle, Arc


def draw_symbol(symbol: str, x: float, y: float, w: float, h: float, color: str):
    """Return editable patch objects for a declared device symbol.

    Glyphs are structural outlines, never claims about scale or hidden interfaces.
    Names match an explicit ``symbol`` in the source-reviewed plan, not a caption guess.
    """
    kwargs = {"facecolor": "#F7FBFF", "edgecolor": color, "linewidth": 0.8}
    if symbol in {"flask", "receiver"}:
        neck = w * 0.12
        bottom = y + h * 0.37
        shoulder = y - h * 0.05
        top = y - h * 0.30
        return [Polygon([(x - neck, top), (x + neck, top), (x + neck, shoulder),
                         (x + w * 0.28, bottom), (x - w * 0.28, bottom), (x - neck, shoulder)],
                        closed=True, **kwargs)]
    if symbol in {"condenser", "column"}:
        return [Rectangle((x - w * 0.28, y - h * 0.34), w * 0.56, h * 0.68, **kwargs),
                Rectangle((x - w * 0.22, y - h * 0.23), w * 0.44, h * 0.46,
                          facecolor="none", edgecolor=color, linewidth=0.45),
                Rectangle((x - w * 0.38, y + h * 0.11), w * 0.10, h * 0.09, **kwargs),
                Rectangle((x + w * 0.28, y - h * 0.20), w * 0.10, h * 0.09, **kwargs)]
    if symbol == "pump":
        return [Circle((x, y), min(w, h) * 0.32, **kwargs),
                Polygon([(x - 0.7, y - 1.2), (x - 0.7, y + 1.2), (x + 1.5, y)], closed=True,
                        facecolor=color, edgecolor=color, linewidth=0.5)]
    if symbol in {"heat", "heat_source"}:
        return [Arc((x, y - h * 0.18), w * 0.40, h * 0.22, theta1=0, theta2=180,
                    edgecolor="#B2182B", linewidth=0.9),
                Arc((x, y - h * 0.18), w * 0.26, h * 0.13, theta1=0, theta2=180,
                    edgecolor="#F1A340", linewidth=0.9)]
    if symbol in {"detector", "instrument"}:
        return [Rectangle((x - w * 0.30, y - h * 0.30), w * 0.60, h * 0.60, **kwargs),
                Rectangle((x - w * 0.15, y - h * 0.12), w * 0.30, h * 0.24,
                          facecolor="#E6F0F8", edgecolor=color, linewidth=0.5)]
    # Unknown symbols become a source-labelled generic device, not a guessed glyph.
    return [Rectangle((x - w * 0.42, y - h * 0.40), w * 0.84, h * 0.80, **kwargs)]
