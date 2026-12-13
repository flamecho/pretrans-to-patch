"""Typed Voltage Naninovel adapters for four explicitly selected Switch titles."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows

TITLES = {
    "ukkari": "うっかり婚～目覚めたら、ワケあり上司の妻でした～",
    "tokuso": "特別捜査★密着24時",
    "saigonokoi": "最後の恋、僕にください",
    "stc": "スタットコール 救命恋愛24時 (Romance MD Always On Call)"
}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title", choices=sorted(TITLES))
    parser.add_argument("source", type=Path, help="Extracted game directory or RomFS")
    parser.add_argument("output", type=Path)
    parser.add_argument("--hero", default="主人公", help="Explicit reading-view placeholder for dynamic player name")
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    if args.title == "ukkari":
        from _lib.ukkari import extract
        rows, summary = extract(source, args.hero)
    elif args.title == "tokuso":
        from _lib.tokuso import extract
        rows, summary = extract(source, args.hero)
    elif args.title == "saigonokoi":
        from _lib.saigonokoi import extract
        rows, summary = extract(source, args.hero)
    else:
        from _lib.stc import load, assemble
        rows, summary = assemble(load(source), args.hero)
    write_rows(output, [row["text"] for row in rows], audit, **{key: value for key, value in summary.items() if key != "rows"})
    if audit is not None:
        import json
        with (audit / "rows.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    main()
