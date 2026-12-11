"""Compatibility edge-style helper; renderer and legend share pathway_render.STYLES."""
from pathway_render import STYLES

def relation_style(kind):
    color, dash, endpoint = STYLES[kind]
    return color, dash
