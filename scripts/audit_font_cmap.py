#!/usr/bin/env python3
"""Read-only cmap coverage/provenance for a supplied required-character text file.

Usage: python audit_font_cmap.py font.otf required.txt --output new-report.json
Requires fontTools. The required file is plain UTF-8, not JSON or source code.
This checks mappings only; independently read final bitmaps and native lookups.
"""
from pathlib import Path
import argparse
import hashlib
import json
import unicodedata


def audit(font_path, characters):
    from fontTools.ttLib import TTFont
    with TTFont(font_path) as font:
        if "cmap" not in font:
            raise ValueError("font has no cmap; supply a face-specific TTF/OTF")
        cmap = font.getBestCmap() or {}
        required = sorted({c for c in characters
                           if not c.isspace() and not unicodedata.category(c).startswith("C")}, key=ord)
        missing = [c for c in required if cmap.get(ord(c), ".notdef") == ".notdef"]
        with Path(font_path).open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        return dict(font=str(Path(font_path).resolve()), sha256=digest,
                    family=font["name"].getDebugName(1), version=font["name"].getDebugName(5),
                    weight=font["OS/2"].usWeightClass if "OS/2" in font else None,
                    required_characters=len(required), missing_count=len(missing),
                    missing=[dict(char=c, codepoint=f"U+{ord(c):04X}") for c in missing],
                    scope="TTF/OTF cmap only; no rendering, native lookup or runtime claims")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font")
    parser.add_argument("required",help="UTF-8 plain text containing required characters")
    parser.add_argument("--output",help="new JSON file; refuses overwrite")
    args=parser.parse_args()
    result=audit(args.font,Path(args.required).read_text(encoding="utf-8-sig"))
    encoded=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
    if args.output:
        with Path(args.output).open("x",encoding="utf-8") as output:
            output.write(encoded)
    print(encoded,end="")
    return 1 if result["missing_count"] else 0


if __name__=="__main__":
    raise SystemExit(main())
