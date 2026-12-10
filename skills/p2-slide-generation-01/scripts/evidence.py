"""Locate source evidence and do not mark an unlocated scientific claim verified."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Any, Dict, List

from slide_core import sha256


@lru_cache(maxsize=32)
def full_text(path: str, version: str = "") -> str:
    from materials import read_file
    return "\n".join(section.get("text", "") for section in read_file(path))


def check_evidence(plan: Dict[str, Any], root: str) -> Dict[str, Any]:
    records, problems = [], []
    for number, slide in enumerate(plan.get("slides", []), 1):
        refs = list(slide.get("evidence", []))
        for bullet in slide.get("bullets", []):
            if isinstance(bullet, dict):
                extra=bullet.get("evidence", [])
                refs.extend(extra if isinstance(extra,list) else [extra])
        for ref in refs:
            path = ref.get("path", "")
            absolute = path if os.path.isabs(path) else os.path.join(root, path)
            exists = os.path.isfile(absolute)
            quote = ref.get("quote", "")
            found = None
            if not exists:
                problems.append("slide %d source file missing: %s" % (number,path))
            elif not quote:
                problems.append("slide %d source has no verifiable quote: %s" % (number,path))
            if exists and quote:
                try:
                    if ref.get("page") is not None:
                        from materials import read_file
                        haystack="\n".join(p.get("text","") for p in read_file(absolute) if p.get("page")==ref["page"])
                    else:
                        haystack = full_text(absolute,sha256(absolute))
                except Exception as exc:
                    problems.append("slide %d source cannot be read: %s"%(number,exc));haystack=""
                normalize = lambda s: re.sub(r"\s+", "", s)
                found = normalize(haystack).find(normalize(quote))
                if found < 0:
                    problems.append("slide %d quote not found: %s / %s" % (number, path, quote[:55]))
                if ref.get("sha256") and ref["sha256"]!=sha256(absolute):
                    problems.append("slide %d source version differs"%number)
            record = dict(ref)
            record.update({"slide_id": slide.get("slide_id"), "slide_index": number,
                           "exists": exists, "quote_matched": found,
                           "sha256": sha256(absolute) if exists else None})
            records.append(record)
    return {"records": records, "quote_count": len([r for r in records if r.get("quote")]),
            "matched_quotes": len([r for r in records if r.get("quote_matched") is not None and r["quote_matched"] >= 0]),
            "issues": problems, "status": "fail" if problems else ("pass" if records else "warn")}
