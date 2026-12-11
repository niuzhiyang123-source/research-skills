# Biological plan v2

Agent reads actual material and fills entities, relations, groups, coverage and review. Coordinates are layout mm, not measured biological distances. Keep original source conditions and unknowns.

```json
{
  "status": "agent_reviewed",
  "review": {"status": "reviewed", "basis": "actual source/figure locations"},
  "coverage": [{"requirement": "actual task requirement", "status": "complete"}],
  "entities": [{"id":"p_cyt","label":"Protein P","kind":"protein","species":"reported species or null",
    "identity":"source-bound P","state":"unmodified","source":{"path":"material.txt","lines":[1,1],"quote":"actual source quote"}}],
  "relations": [],
  "groups": [{"id":"cytosol","label":"Cytosol","kind":"compartment","members":["p_cyt"],
    "region":{"x_mm":10,"y_mm":20,"width_mm":60,"height_mm":50},
    "source":{"path":"material.txt","lines":[1,1],"quote":"actual source quote"}}],
  "layout":{"width_mm":180}, "export":{"dpi":300}
}
```

This schematic fragment is illustrative, not executable scientific evidence. Complete working synthetic examples are under examples/.

Entity kinds: protein/receptor/gene/rna/complex/compound/entity/cell/process/output. Optional position={x_mm,y_mm}, width_mm, height_mm, members (complex), standard_id, aliases and detail. Different location states of one transported molecule share identity, kind, species and biochemical state. Gene labels render italic; complex uses a double outline, compound/cell an ellipse, receptor a capsule; legend uses the same glyph definitions.

Relations: source/target IDs, relation in activation/inhibition/binding/association/phosphorylation/ubiquitination/translocation/conversion/recruitment/transcription, evidence locator, conditions array, evidence_type and review={supports_relation:true,supports_direction:true} after actual source review. Feedback adds role=feedback and optional curvature. Translocation adds compartment_from/to matching real group IDs and memberships. Proposed/inferred statements add certainty=uncertain. Preserve conditions and reasoning instead of raising evidence strength.

Source locator: {path,quote,page} for PDF page (1-based); {path,quote,lines:[lo,hi]} for actual text lines; {path,quote,pointer:"/paragraphs/0/text"} for JSON. sha256 and surfaces are optional additional checks. An empty quote fails. XML/other formats can be adapted using actual source IDs/locators; keep original files and correspondence. Exact quote matching is a technical check, not a causal inference.

CSV/TSV data mapping example:

```json
{"node":"p_cyt","source":{"path":"data.csv"},"row":1,"row_key":{"entity":"P"},
 "field":"expression","visual_channel":"color","domain":[0,4],"cmap":"viridis","unit":"a.u."}
```

row counts data records, excluding header. text displays the real number; color maps a shared numeric domain; size maps to positive node size_scale (linear dimensions, not area); width maps to a relation line width, using edge_index instead of node. Noncolor numeric channels use range, e.g. size=[0.85,1.2], width=[0.7,2.2]. Choose scientifically justified encoding, and retain source/row/column/value in figure_map. Never encode a significance or confidence not present in input. Missing source, wrong row_key, nonfinite value, out-of-domain value and conflicting declared value cause failure.

plan.contract_values or --contract-values JSON explicitly maps only actual case contract fields; no substring inference. Generic status/case_id/source and verification fields cannot be overridden to hide incomplete work. The illustration above omits scientific content and must not be used as an answer.

SVG patch JSON is a list, e.g. {"id":"original_edge_id","action":"set","attributes":{"stroke":"#B2182B"},"reason":"source-bound requested color change","evidence":{...}}. Changing scientific arrow semantics also requires actual marker/path editing and visual source review; color alone does not change an activation to inhibition. Original input and non-targeted IDs/attributes remain intact. Unsupported additions use a documented actual SVG adapter, not an unrelated replacement drawing.
