import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from bossgirl_adv_extract import ParseError, ScriptReader, render_result


PATCHED_SCRIPTS = {
    "001-05.bin": "D30DED4C5619FAC4086265CD622B3A1FCEE5C242612D7DCA31BEE54CCCEC5E7D",
    "002-22.bin": "DA230C68E9171C32485E15532B9FCE95A2C3E719369AE11D08978F462BCBF64E",
    "005-10.bin": "308BBD7C71D430F119C3D0478103C3B031D820212B9B0F6C91CFE1B210B8CFC3",
    "005-23.bin": "9BDFDC886E91B7A2D1271DC580E9C61FB3F27CF7F9B4E4504344DFE241E4E2E0",
    "109-06.bin": "F77A7EE1E159EA2AF1732467EAD4CF725DD6E21CFC17376C1881F49B8A61488D",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bin_dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    bin_dir = args.bin_dir
    moji_path = bin_dir / "moji.tbl"
    if not moji_path.is_file():
        raise ParseError(f"missing character table: {moji_path}")
    moji_data = moji_path.read_bytes()
    if len(moji_data) != 4110:
        raise ParseError(f"unexpected moji.tbl size: {len(moji_data)}")
    moji = moji_data.decode("utf-16le")

    scripts = sorted(bin_dir.glob("*.bin"))
    if len(scripts) != 295:
        raise ParseError(f"expected 295 scripts, found {len(scripts)}")
    for name, expected_hash in PATCHED_SCRIPTS.items():
        path = bin_dir / name
        if not path.is_file():
            raise ParseError(f"missing version 1.0.1 script: {name}")
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest().upper()
        if actual_hash != expected_hash:
            raise ParseError(f"version 1.0.1 script fingerprint mismatch: {name}")

    lines = []
    event_counts = Counter()
    command_count = 0
    branch_targets = 0
    for path in scripts:
        result = ScriptReader(path, path.read_bytes(), moji).parse()
        script_lines, targets = render_result(result)
        lines.extend(script_lines)
        event_counts.update(event["kind"] for event in result["events"])
        command_count += result["commands"]
        branch_targets += len(targets)

    table_path = bin_dir.parent / "Tbl" / "cutin2_info.json"
    table = json.loads(table_path.read_text(encoding="utf-8-sig"))
    rows = table.get("data")
    if not isinstance(rows, list) or len(rows) != 51:
        raise ParseError("unexpected cutin2_info.json layout")
    captions = [row.get("Caption", "").strip() for row in rows if isinstance(row, dict)]
    captions = [caption for caption in captions if caption]
    if len(captions) != 50:
        raise ParseError(f"expected 50 visible CutIn2 captions, found {len(captions)}")
    lines.extend(captions)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="\n") as handle:
        handle.write("\n".join(lines))
    print(
        args.output,
        "rows",
        len(lines),
        "scripts",
        len(scripts),
        "commands",
        command_count,
        "text_records",
        event_counts["text"],
        "choices",
        event_counts["choice"],
        "pf_boundaries",
        event_counts["click"],
        "branch_targets",
        branch_targets,
        "cutin_captions",
        len(captions),
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
