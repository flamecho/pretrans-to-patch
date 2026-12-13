"""检索公开提炼的结构知识卡，不读取原报告或私有事实行。

在技能根目录运行：
  python -B -X utf8 scripts/materials/query_corpus.py SaiSys
  python -B -X utf8 scripts/materials/query_corpus.py '递归' --limit 5
  python -B -X utf8 scripts/materials/query_corpus.py --id 9a5f4b514e764b

默认目录为 references/knowledge/catalog.json，只允许读取其同级 cards/ 内
已登记的 Markdown 卡片。公开包不附原事实全文，不支持 --fulltext 或 --facts。
运行时只读取 engines 和 facets.runtime；其他分层仅参与普通关键词检索。
不修改文件，不导入或执行历史工具。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import sys
import unicodedata


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / "references/knowledge/catalog.json"


def runtime_values(entry):
    """只合并现行字段中的明确运行时。"""
    return list(dict.fromkeys([*entry.get("engines", []),
                              *entry.get("facets", {}).get("runtime", [])]))


def compact(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', value).casefold() if c.isalnum())


def excerpt(text, section, maximum):
    if section == 'operations':
        marker = '## 操作路径与使用条件'
        text = text[text.index(marker):] if marker in text else '本卡尚无独立操作节；按对应格式主册继续核对。'
    return {'text': text[:maximum], 'truncated': len(text) > maximum, 'total_characters': len(text)}


def safe_card(root, relative):
    """拒绝离开公开 cards/ 的索引、链接或非 Markdown 目标。"""
    if not isinstance(relative, str) or "\\" in relative or ":" in relative:
        raise ValueError("知识卡路径必须是公开 cards/ 内的相对路径")
    parts = PurePosixPath(relative).parts
    if len(parts) != 2 or parts[0] != "cards" or any(x in {"", ".", ".."} for x in parts):
        raise ValueError("知识卡路径必须直接位于公开 cards/ 目录")
    if PurePosixPath(relative).suffix != ".md":
        raise ValueError("知识卡必须是 Markdown 文件")
    root = root.resolve()
    cards = root / "cards"
    path = root.joinpath(*parts)
    if cards.is_symlink() or path.is_symlink() or not path.resolve().is_relative_to(cards.resolve()):
        raise ValueError("知识卡路径不能通过链接离开公开目录")
    if not path.is_file():
        raise ValueError("未找到索引登记的公开知识卡：" + relative)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, add_help=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser._positionals.title = "位置参数"
    parser._optionals.title = "选项"
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("query", nargs="?", default="", help="标题、资源、字段或结构关键词")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG,
                        help="公开提炼的目录索引 JSON，卡片须位于其同级 cards/ 目录")
    parser.add_argument("--id", dest="report_id", help="按精确来源编号选择")
    parser.add_argument("--engine", help="只筛 engines 或 facets.runtime 中的明确运行时")
    parser.add_argument("--limit", type=int, default=15, help="最多输出的材料项数，至少为 1")
    parser.add_argument("--show", choices=("summary", "operations", "card"), default="summary", help="按需展开命中卡的操作节或全文")
    parser.add_argument("--max-chars", type=int, default=12000, help="每项最多展开字符，1至60000")
    args = parser.parse_args(argv)
    if not args.catalog.is_file():
        parser.error("未找到公开知识卡目录；请用 --catalog 指定已安装的公开索引。")
    if args.limit < 1:
        parser.error("--limit 至少为 1。")
    if not 1 <= args.max_chars <= 60000:
        parser.error("--max-chars 须在1至60000之间。")
    data = json.loads(args.catalog.read_text(encoding="utf-8"))
    if not isinstance(data.get("entries"), list):
        raise ValueError("公开目录缺少 entries 列表")
    root = args.catalog.parent
    needle = args.query.casefold()
    output = []
    for entry in data["entries"]:
        if args.report_id and entry["id"] != args.report_id:
            continue
        engines = runtime_values(entry)
        if args.engine and args.engine.casefold() not in [x.casefold() for x in engines]:
            continue
        card = safe_card(root, entry["relative_path"])
        fields = [str(entry.get(k, "")) for k in
                  ["title", "aliases", "tool_names", "resource_names", "format_terms",
                   "control_tokens", "search_terms"]]
        haystack = " ".join([*fields, *engines, str(entry.get("facets", {}))]).casefold()
        compact_needle = compact(needle)
        normalized_match = bool(compact_needle) and compact_needle in compact(haystack)
        if needle and needle not in haystack and not normalized_match and needle not in card.read_text(encoding="utf-8").casefold():
            continue
        result = {k: entry.get(k) for k in
                  ["id", "title", "platform", "evidence_scope", "semantic_relation_count"]}
        result.update(engines=engines, facets=entry.get("facets", {}),
                      card_path=card.relative_to(root).as_posix())
        result['operational_note_reviewed'] = entry.get('operational_note_reviewed', False)
        result['tool_contract_matches'] = entry.get('tool_contract_matches', 0)
        if args.show != 'summary':
            result['content'] = excerpt(card.read_text(encoding='utf-8'), args.show, args.max_chars)
        output.append(result)
        if len(output) >= args.limit:
            break
    print(json.dumps(dict(catalog="references/knowledge/catalog.json" if args.catalog.resolve() == DEFAULT_CATALOG.resolve()
                          else args.catalog.name,
                          query=args.query, results=output, returned=len(output),
                          private_facts_included=False,
                          coverage_note="搜索命中用于发现公开提炼材料，不等于独立游戏数量或运行兼容性。"),
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("公开知识卡检索错误：" + str(error), file=sys.stderr)
        raise SystemExit(2)
