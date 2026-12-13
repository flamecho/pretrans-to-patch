"""按作品、资源和分层格式检索资料，不导入或执行历史代码。

先读命中的元数据，再打开主册或作品记录。归档源码不代表已验证读取/写回。
运行时、剧情层、脚本格式、容器和压缩独立筛选；旧词标签只作搜索线索。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "pretrans-materials/1"


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def relative(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("invalid relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in {"", ".", ".."} for p in value.split("/")):
        raise ValueError("escaping or empty relative path")
    return path


def checked_file(root, value):
    path = relative(value)
    current = root.resolve()
    for part in path.parts:
        current = current / part
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise ValueError("linked path in material catalog")
    if not current.resolve().is_relative_to(root.resolve()) or not current.is_file():
        raise ValueError("missing or escaping material file: " + value)
    return current


def load_catalog(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or not isinstance(data.get("entries"), list):
        raise ValueError("unsupported material catalog")
    seen = set()
    for row in data["entries"]:
        if not isinstance(row, dict):
            raise ValueError("material must be an object")
        for key in ("id", "kind", "title", "status"):
            if not isinstance(row.get(key), str) or not row[key]:
                raise ValueError("material requires " + key)
        if row["id"] in seen:
            raise ValueError("duplicate material id: " + row["id"])
        seen.add(row["id"])
        for key in ("aliases", "engines", "subsystems", "formats", "containers", "codecs",
                    "files", "dependency_ids", "search_terms"):
            values = row.get(key, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
                raise ValueError("material list invalid: " + key)
        for value in row.get("files", []):
            relative(value)
        if row.get("documentation"):
            relative(row["documentation"])
        if row.get("restore_relative"):
            relative(row["restore_relative"])
        companions = row.get("companion_files", [])
        if not isinstance(companions, list):
            raise ValueError("invalid companion files")
        for companion in companions:
            if not isinstance(companion, dict):
                raise ValueError("invalid source companion")
            relative(companion["path"])
            relative(companion["restore_relative"])
            if not isinstance(companion.get("sha256"), str) or len(companion["sha256"]) != 64:
                raise ValueError("companion requires SHA256")
        if row.get("origin_path"):
            relative(row["origin_path"])
        if row.get("preferred_tool"):
            relative(row["preferred_tool"])
        if row.get("availability", "reference") not in {"active", "reference", "superseded"}:
            raise ValueError("invalid tool availability")
    for row in data["entries"]:
        if row.get("superseded_by") and row["superseded_by"] not in seen:
            raise ValueError("unknown replacement material")
    return data["entries"]


def search(entries, terms=(), kind="all", engine="", platform="", subsystem="", format="", container="", codec="", include_history=False):
    needles = [normalized(q) for q in terms if normalized(q)]
    matches = []
    for row in entries:
        if row.get("availability") == "superseded" and not include_history:
            continue
        if kind != "all" and row["kind"] != kind:
            continue
        if engine and not any(normalized(engine) in normalized(e) for e in row.get("engines", [])):
            continue
        if any(value and not any(normalized(value) in normalized(e) for e in row.get(field, []))
               for field, value in [("subsystems", subsystem), ("formats", format), ("containers", container), ("codecs", codec)]):
            continue
        if platform and normalized(platform) != normalized(row.get("platform", "")):
            continue
        fields = [row["title"], row["id"], row.get("summary", ""),
                  *row.get("aliases", []), *row.get("engines", []), *row.get("subsystems", []),
                  *row.get("formats", []), *row.get("containers", []), *row.get("codecs", []),
                  *row.get("files", []),
                  row.get("origin_path", ""), row.get("restore_relative", ""),
                  *row.get("search_terms", [])]
        haystacks = [normalized(v) for v in fields]
        if not all(any(q in value for value in haystacks) for q in needles):
            continue
        score = sum(30 if q == normalized(row["title"]) else
                    20 if q in normalized(row["title"]) else
                    10 if any(q in normalized(v) for v in row.get("aliases", [])) else 1
                    for q in needles)
        matches.append((score, row))
    rank = {"adapter": 0, "knowledge": 1, "source": 2, "external": 3, "report": 4}
    availability = {"active": 0, "reference": 1, "superseded": 2}
    matches.sort(key=lambda item: (availability.get(item[1].get("availability", "reference"), 1), -item[0],
                                  rank.get(item[1]["kind"], 9), item[1]["title"], item[1]["id"]))
    return [row for _, row in matches]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="*")
    parser.add_argument("--kind", choices=("all", "adapter", "knowledge", "source", "external", "report"), default="all")
    parser.add_argument("--engine", default="", help="只筛运行引擎声明；字节码请用--format")
    parser.add_argument("--subsystem", default="", help="剧情子系统")
    parser.add_argument("--format", default="", help="脚本/字库/数据格式")
    parser.add_argument("--container", default="", help="容器")
    parser.add_argument("--codec", default="", help="压缩/变换")
    parser.add_argument("--platform", default="")
    parser.add_argument("--id")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--stats", action="store_true", help="材料覆盖计数，不等于独立游戏数")
    parser.add_argument("--list-engines", action="store_true")
    parser.add_argument("--check", action="store_true", help="核对索引文件路径，不执行历史代码")
    parser.add_argument("--include-history", action="store_true", help="同时显示已有明确替代的旧实现；不按日期猜测替代关系")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 500:
        parser.error("limit must be 1..500")
    try:
        rows = load_catalog(Path(__file__).with_name("catalog.json"))
        if args.stats or args.list_engines:
            from collections import Counter
            result = dict(entries=len(rows), kinds=dict(Counter(r["kind"] for r in rows)),
                          statuses=dict(Counter(r["status"] for r in rows)),
                          engines=sorted({e for r in rows for e in r.get("engines", [])}),
                          counting_unit="材料项，不是独立游戏数")
            print(json.dumps(result["engines"] if args.list_engines else result, ensure_ascii=False, indent=2))
            return 0
        if args.check:
            checked = set()
            for row in rows:
                values = (row.get("files", []) +
                          [c["path"] for c in row.get("companion_files", [])] +
                          ([row["documentation"]] if row.get("documentation") else []))
                for value in values:
                    if value not in checked:
                        checked_file(ROOT, value)
                        checked.add(value)
            print(json.dumps(dict(status="PASS", entries=len(rows), paths=len(checked)), ensure_ascii=False))
            return 0
        matches = [row for row in rows if row["id"] == args.id] if args.id else search(
            rows, args.query, args.kind, args.engine, args.platform,
            args.subsystem, args.format, args.container, args.codec, args.include_history)
        selected = matches[:args.limit]
        if args.json:
            print(json.dumps(dict(matches=len(matches), shown=len(selected), entries=selected), ensure_ascii=False, indent=2))
        else:
            for row in selected:
                print(f"[{row['kind']}] {row['title']} [{row.get('platform', 'unspecified')}]")
                print("  ID:", row["id"], "|", row["status"])
                if row.get("availability"):
                    print("  选用状态:", row["availability"], "|", row.get("selection_reason", ""))
                if row.get("superseded_by"):
                    print("  替代项:", row["superseded_by"])
                if row.get("origin_path"):
                    print("  来源路径:", row["origin_path"], "| 还原路径:", row.get("restore_relative", ""))
                for field, label in [("engines", "运行时"), ("subsystems", "剧情层"), ("formats", "格式"),
                                     ("containers", "容器"), ("codecs", "压缩/变换")]:
                    if row.get(field):
                        print("  " + label + ":", ", ".join(row[field]))
                if row.get("classification_status"):
                    print("  分类边界:", row["classification_status"])
                if row.get("documentation"):
                    print("  说明:", checked_file(ROOT, row["documentation"]))
                for filename in row.get("files", [])[:4]:
                    print("  源码:", checked_file(ROOT, filename))
                if row.get("summary"):
                    print(" ", row["summary"])
                print()
            print(f"找到 {len(matches)} 项，显示 {len(selected)} 项。索引不执行旧脚本；按说明核对版本与验证范围。")
        return 0 if matches else 1
    except (OSError, ValueError, KeyError) as error:
        print("material catalog error: " + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
