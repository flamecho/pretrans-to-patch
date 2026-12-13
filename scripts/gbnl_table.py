"""检查已证GBNL尾头变体，按源摘要和精确行列替换显示值；不自动选择显示列。"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from _lib import gbnl64_footer


def inspect(raw):
    parsed = gbnl64_footer.read(raw)
    if gbnl64_footer.rewrite(raw, {}) != raw:
        raise ValueError("GBNL无修改往返不一致")
    return {"schema": "pretrans-gbnl-inspection/1", "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw), "rows": parsed["header"][6], "stride": parsed["header"][7],
            "columns": parsed["columns"], "values": parsed["values"], "runtime_tested": False,
            "scope": "尾头GBNL/u64池内相对引用；字符串列可能是资源键，显示用途必须另证"}


def rewrite(raw, document):
    if document.get("schema") != "pretrans-gbnl-edits/1":
        raise ValueError("未知GBNL编辑格式")
    if document.get("source_sha256") != hashlib.sha256(raw).hexdigest():
        raise ValueError("源文件摘要不符")
    values = {(v["row"], v["column"]): v["text"] for v in inspect(raw)["values"]}
    edits = {}
    if not isinstance(document.get("replacements"), list):
        raise ValueError("replacements必须为列表")
    for row in document["replacements"]:
        selector = row.get("row"), row.get("column")
        if any(type(v) is not int for v in selector) or selector not in values or selector in edits:
            raise ValueError("未知、重复或非整数行列")
        if row.get("before") != values[selector] or not isinstance(row.get("after"), str):
            raise ValueError("原文不符或目标文字类型错误")
        edits[selector] = row["after"]
    return gbnl64_footer.rewrite(raw, edits)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("inspect", "rewrite"))
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--edits", type=Path)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.resolve() == args.source.resolve() or (args.edits and args.out.resolve() == args.edits.resolve()):
        parser.error("输出必须是独立新文件")
    raw = args.source.read_bytes()
    if args.mode == "inspect":
        if args.edits:
            parser.error("inspect不接受edits")
        output = (json.dumps(inspect(raw), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    else:
        if not args.edits:
            parser.error("rewrite必须提供edits")
        output = rewrite(raw, json.loads(args.edits.read_text(encoding="utf-8-sig")))
        inspect(output)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as stream:
        stream.write(output)
    print(json.dumps({"status": "PASS", "bytes": len(output), "sha256": hashlib.sha256(output).hexdigest(), "runtime_tested": False}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit("GBNL处理失败：" + str(error))
