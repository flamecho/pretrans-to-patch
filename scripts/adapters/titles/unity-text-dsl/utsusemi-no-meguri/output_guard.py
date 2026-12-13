"""Explicit new-output helpers for this read-only adapter."""
from pathlib import Path
import hashlib
import json

def prepare(source, output, audit=None):
    if not __debug__:
        raise RuntimeError("Run without -O: historical format assertions are compatibility guards")
    source = Path(source).resolve(strict=True)
    output = Path(output).resolve()
    audit = Path(audit).resolve() if audit is not None else None
    for target in (output, audit):
        if target is None:
            continue
        if target.exists():
            raise FileExistsError(f"Refusing existing output: {target}")
        if target == source or (source.is_dir() and target.is_relative_to(source)):
            raise ValueError("Outputs must be outside the source directory")
    if audit is not None and (output == audit or output.is_relative_to(audit) or audit.is_relative_to(output)):
        raise ValueError("Output file and audit directory must be separate")
    return source, output, audit

def write_rows(output, rows, audit=None, **summary):
    if not rows:
        raise ValueError("No text matched this title adapter; inspect the edition/format")
    if any(not isinstance(row, str) or not row.strip() or "\n" in row or "\r" in row for row in rows):
        raise ValueError("Invalid reading row")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8-sig", newline="\n") as stream:
        stream.write("\n".join(rows) + "\n")
    summary.update(rows=len(rows), output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                   runtime_tested=False, output_kind="derived reading view, not native patch input")
    if audit is not None:
        audit.mkdir(parents=True, exist_ok=False)
        with (audit / "summary.json").open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(summary, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    print(json.dumps(summary, ensure_ascii=False))
    return summary
