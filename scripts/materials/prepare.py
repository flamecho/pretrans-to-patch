"""将选定原源码及已建立索引的相邻模块复制到全新目录。

默认只显示计划。--write 仅复制源字节，不导入、修复、启动或部署历史工具。
选定正确来源后，未解动态导入可用 --namespace 准备该来源的完整树。
不会自动拿其他来源的同名文件替代依赖。
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from find import ROOT, checked_file, load_catalog, relative


def plan(entries, ids=(), namespace=None):
    by_id = {row["id"]: row for row in entries}
    selected = [row for row in entries if row["id"] in ids or
                (namespace and row.get("namespace") == namespace)]
    missing = set(ids) - set(by_id)
    if missing:
        raise ValueError("未知材料编号：" + ", ".join(sorted(missing)))
    if not selected or any(row["kind"] != "source" for row in selected):
        raise ValueError("请选择 source 源码项，不能选择 knowledge 或 adapter 记录")
    namespaces = {row.get("namespace") for row in selected}
    if len(namespaces) != 1 or None in namespaces:
        raise ValueError("每次只能准备一个原始来源的 namespace")
    expected_namespace = next(iter(namespaces))
    seen, pending, unresolved = {}, selected[:], []
    while pending:
        row = pending.pop()
        if row["id"] in seen:
            continue
        if row.get("namespace") != expected_namespace:
            raise ValueError("依赖跨越了不同来源的 namespace")
        if len(row.get("files", [])) != 1 or not row.get("restore_relative"):
            raise ValueError("源码项必须有一个文件及原始相对路径")
        relative(row["restore_relative"])
        seen[row["id"]] = row
        unresolved.extend(dict(owner=row["id"], detail=v) for v in row.get("unresolved_dependencies", []))
        for dependency in row.get("dependency_ids", []):
            other = by_id.get(dependency)
            if other is None or other.get("kind") != "source":
                raise ValueError("缺少已索引的源码依赖：" + dependency)
            pending.append(other)
    destinations = {}
    for row in seen.values():
        key = row["restore_relative"].casefold()
        if key in destinations:
            raise ValueError("源码路径在不区分大小写的文件系统上冲突")
        destinations[key] = row
    return sorted(seen.values(), key=lambda row: row["restore_relative"]), unresolved


def copy_sources(root, rows, destination, selected_ids=()):
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError("输出目录已存在；请选择全新目录")
    verified = []
    inputs = []
    for row in rows:
        inputs.append(dict(id=row["id"], path=row["files"][0], restore_relative=row["restore_relative"],
                           sha256=row.get("sha256"), status=row["status"],
                           origin_path=row.get("origin_path", row["files"][0]),
                           availability=row.get("availability", "reference"),
                           preferred_tool=row.get("preferred_tool"),
                           dependencies=row.get("dependency_ids", []), role="source"))
        for companion in row.get("companion_files", []):
            inputs.append(dict(companion, id=row["id"], status="configuration-or-source-notes",
                               dependencies=[], role="companion"))
    destinations = {}
    reserved = {"source-manifest.json", "source-notes.md", "tool-contract.json", "tool-usage.md", "config-template.json"}
    for item in inputs:
        key = item["restore_relative"].casefold()
        if key in reserved:
            raise ValueError("源码路径与准备清单文件冲突")
        previous = destinations.get(key)
        if previous:
            if (previous["path"], previous["sha256"], previous["restore_relative"]) != (
                    item["path"], item["sha256"], item["restore_relative"]):
                raise ValueError("配套文件与源码的目标路径冲突")
            continue
        destinations[key] = item
        original = checked_file(root, item["path"])
        payload = original.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if not item.get("sha256") or item["sha256"] != digest:
            raise ValueError("源码字节与索引记录不一致：" + item["id"])
        target = destination.joinpath(*relative(item["restore_relative"]).parts)
        if not target.resolve().is_relative_to(destination):
            raise ValueError("目标路径越出输出目录")
        verified.append((item, target, payload, digest))
    from tool_contract import describe, render
    selected = [row for row in rows if row["id"] in selected_ids] or rows[:1]
    contracts = [describe(root, row, rows) for row in selected]
    # 创建全新目录前，先验证全部字节、目标位置和接口观察。
    destination.mkdir(parents=True, exist_ok=False)
    records = []
    for row, target, payload, digest in verified:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(payload)
        records.append(dict(id=row["id"], path=row["restore_relative"], sha256=digest,
                            status=row["status"], dependencies=row.get("dependencies", []), role=row["role"],
                            origin_path=row.get("origin_path", row["path"]),
                            availability=row.get("availability", "reference"),
                            preferred_tool=row.get("preferred_tool")))
    with (destination / "SOURCE-MANIFEST.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(dict(schema="pretrans-prepared-source/1", entries=records, executed_code=False), stream,
                  ensure_ascii=False, indent=2)
        stream.write("\n")
    (destination / "SOURCE-NOTES.md").write_text(
        "# 历史工具源码副本\n\n只复制源码，未执行工具。核对输入层级、同游戏/平台/版本、外部依赖、\n"
        "默认姓名与阅读过滤策略，再决定如何调用。来源树可能包含旧的阅读规则或受限解析，\n"
        "不得直接用阅读TXT写回原游戏。需要的游戏资源、字体、第三方工具及配置由使用者提供。\n"
        "source-only入口须先在此副本中适配，源码库和已验收补丁不受影响。\n", encoding="utf-8", newline="\n")
    (destination / "TOOL-CONTRACT.json").write_text(json.dumps(
        dict(schema="pretrans-tool-contract/1", entries=contracts, executed_code=False),
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (destination / "TOOL-USAGE.md").write_text("\n\n".join(render(item) for item in contracts), encoding="utf-8", newline="\n")
    config = {key: None for item in contracts for key in item["configuration_template"]}
    (destination / "CONFIG-TEMPLATE.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, add_help=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser._positionals.title = "位置参数"
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("--id", action="append", default=[], help="选择源码材料编号，可重复指定")
    parser.add_argument("--namespace", help="准备指定来源的完整源码树")
    parser.add_argument("--out", type=Path, required=True, help="尚不存在的输出目录")
    parser.add_argument("--write", action="store_true", help="执行复制；不指定时仅显示计划")
    parser.add_argument("--describe", action="store_true", help="只从语法解释参数、配置用途与依赖；不导入源码")
    args = parser.parse_args(argv)
    if not args.id and not args.namespace:
        parser.error("请选择 --id 或 --namespace")
    try:
        entries = load_catalog(Path(__file__).with_name("catalog.json"))
        rows, unresolved = plan(entries, args.id, args.namespace)
        if args.out.exists():
            raise FileExistsError("输出目录已存在；请选择全新目录")
        result = dict(selected=len(rows), namespace=rows[0]["namespace"],
                      output=str(args.out), unresolved_dependencies=unresolved,
                      paths=[row["restore_relative"] for row in rows], wrote=args.write,
                      companion_paths=sorted({c["restore_relative"] for row in rows for c in row.get("companion_files", [])}),
                      executed_code=False)
        if args.describe:
            from tool_contract import describe
            selected = [row for row in rows if row["id"] in args.id] or rows[:1]
            result["tool_contracts"] = [describe(ROOT, row, rows) for row in selected]
        if args.write:
            copy_sources(ROOT, rows, args.out, args.id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print("源码准备错误：" + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
