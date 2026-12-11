"""Export an actual PPTX with installed Windows PowerPoint, without editing it.

Requires pywin32 on Windows only. Linux rendering uses the LibreOffice route.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def render(input_deck: str, output_dir: str) -> dict:
    import pythoncom
    import win32com.client

    source = Path(input_deck).resolve(strict=True)
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    pythoncom.CoInitialize()
    app = deck = None
    owned = False
    try:
        try:
            app = win32com.client.GetActiveObject("PowerPoint.Application")
        except pythoncom.com_error:
            app = win32com.client.DispatchEx("PowerPoint.Application")
            owned = True
        deck = app.Presentations.Open(str(source), -1, 0, 0)
        pdf = output / (source.stem + ".pdf")
        deck.SaveAs(str(pdf), 32)
        images, overflow, fonts, typography = [], [], set(), []
        height = round(1920 * deck.PageSetup.SlideHeight / deck.PageSetup.SlideWidth)
        for slide in deck.Slides:
            path = output / ("slide_%02d.png" % slide.SlideIndex)
            slide.Export(str(path), "PNG", 1920, height)
            images.append(str(path))
            for shape in slide.Shapes:
                if shape.HasTextFrame != -1 or shape.TextFrame.HasText != -1:
                    continue
                text_range = shape.TextFrame2.TextRange
                fonts.add(str(text_range.Font.Name))
                try:
                    size=float(text_range.Font.Size)
                    typography.append({'slide':slide.SlideIndex,'shape':shape.Name,'size_pt':size if size>0 else None,
                                       'font':str(text_range.Font.Name),'text_chars':len(str(text_range.Text))})
                except Exception:
                    typography.append({'slide':slide.SlideIndex,'shape':shape.Name,'size_pt':None,'reason':'mixed/unavailable native font size'})
                if (text_range.BoundTop < shape.Top - 2
                    or text_range.BoundLeft < shape.Left - 2
                    or text_range.BoundTop + text_range.BoundHeight > shape.Top + shape.Height + 2
                    or text_range.BoundLeft + text_range.BoundWidth > shape.Left + shape.Width + 2):
                    overflow.append({"slide": slide.SlideIndex, "shape": shape.Name})
        return {"renderer": "powerpoint", "native_export": True, "pdf": str(pdf),
                "preview_png": images, "slide_count": deck.Slides.Count,
                "text_overflow": overflow, "fonts": sorted(fonts),
                "renderer_version": str(app.Version), "actual_typography":typography}
    finally:
        try:
            if deck is not None:
                deck.Close()
        finally:
            deck = None
            try:
                # Never close PowerPoint sessions that were already open.
                if app is not None and owned and app.Presentations.Count == 0:
                    app.Quit()
            finally:
                app = None
                pythoncom.CoUninitialize()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-deck", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        result = render(args.input_deck, args.output)
    except Exception as exc:
        print(json.dumps({"renderer": "powerpoint", "native_export": False,
                          "error": "%s: %s" % (type(exc).__name__, exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
