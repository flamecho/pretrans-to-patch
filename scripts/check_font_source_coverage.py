"""Audit a source font's Unicode CMap; this does not verify a native game font.

The character input is a UTF-8 repertoire file, not a text corpus: every code
point other than CR/LF separators is checked, including spaces and Cf controls.
Missing format controls are reported, never silently exempted. A title adapter
may separately prove a native nonprinting policy from decoded baseline records.
Requires fontTools. Does not rasterize, repair a font, or launch a game.
"""

import argparse
import json
from pathlib import Path
import unicodedata


def audit_font(font, characters):
    """Return explicit code-point/source-glyph evidence for an opened TTFont."""
    cmap = font.getBestCmap() or {}
    rows = []
    for cp in sorted(set(map(ord, characters)) - {10, 13}):
        char = chr(cp)
        glyph = cmap.get(cp)
        glyph_id = None
        if glyph is not None:
            try:
                glyph_id = font.getGlyphID(glyph)
            except (KeyError, ValueError):
                pass
        mapped = glyph is not None and glyph != ".notdef" and glyph_id is not None and glyph_id > 0
        rows.append({
            "codepoint": f"U+{cp:04X}",
            "character": char,
            "unicode_name": unicodedata.name(char, "UNNAMED"),
            "category": unicodedata.category(char),
            "source_glyph_name": glyph,
            "source_glyph_id": glyph_id,
            "source_cmap_supported": mapped,
        })
    missing = [row["codepoint"] for row in rows if not row["source_cmap_supported"]]
    controls = [row["codepoint"] for row in rows if row["category"].startswith("C")]
    return {
        "status": "PASS" if rows and not missing else "FAIL",
        "checked_characters": len(rows),
        "missing_source_mappings": missing,
        "control_characters_requiring_native_review": controls,
        "native_coverage_or_runtime_proven": False,
        "scope": "Unicode source CMap and nonzero glyph IDs only; no native pixel/metric claims",
        "characters": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("--characters", type=Path, required=True, help="UTF-8 unique-character repertoire; CR/LF ignored")
    parser.add_argument("--font-number", type=int, default=0, help="TTC/OTC face index, default 0")
    parser.add_argument("--output", type=Path, help="optional new JSON report; refuses to overwrite")
    args = parser.parse_args()
    from fontTools.ttLib import TTFont

    with TTFont(args.font, fontNumber=args.font_number) as font:
        report = audit_font(font, args.characters.read_text(encoding="utf-8-sig"))
    report["source_font"] = str(args.font.resolve())
    report["font_number"] = args.font_number
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(text)
    summary = {key: value for key, value in report.items() if key != "characters"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
