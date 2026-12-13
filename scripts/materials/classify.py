"""检索已按报告作用域分层整理的分类证据；不读取或运行游戏。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from find import normalized


def select_documents(data, query="", layer="", entity="", state="", limit=15):
    entities = {row["id"]: row for row in data["entities"]}
    needle = normalized(query)
    output = []
    for document in data["documents"]:
        title_matches = not needle or any(needle in normalized(value) for value in
                                         [document["title"], document["id"], *document.get("aliases", [])])
        matches = []
        for claim in document["claims"]:
            definition = entities[claim["entity"]]
            if layer and claim["layer"] != layer:
                continue
            if entity and normalized(entity) not in {normalized(claim["entity"]), normalized(definition["name"])}:
                continue
            if state and claim["state"] != state:
                continue
            if not title_matches and needle and not any(needle in normalized(value) for value in
                                                        [definition["name"], definition["id"], claim.get("token", "")]):
                continue
            matches.append(dict(claim, name=definition["name"], guide=definition.get("guide", "")))
        # 查询作品时，未知分类也应显示；实体/层级过滤则需要相应证据。
        if not matches and (not title_matches or layer or entity or state):
            continue
        output.append(dict(id=document["id"], title=document["title"], multi_title=document["multi_title"],
                           classification_status=document["classification_status"],
                           scopes=document["scopes"], claims=matches,
                           unresolved_declared_labels=document.get("unresolved_declared_labels", 0)))
        if len(output) >= limit:
            break
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", default="", help="游戏名、资料ID或格式名称")
    parser.add_argument("--layer", default="", help="runtime/subsystem/format/container/codec/vendor等")
    parser.add_argument("--entity", default="", help="准确分类ID或名称")
    parser.add_argument("--state", default="", help="report-assertion/structural-mention/negated-or-excluded等")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.limit <= 500:
            raise ValueError("limit必须在1至500之间")
        data = json.loads(Path(__file__).with_name("classification.json").read_text("utf-8"))
        if args.stats:
            print(json.dumps(data["summary"], ensure_ascii=False, indent=2))
            return 0
        rows = select_documents(data, args.query, args.layer, args.entity, args.state, args.limit)
        if args.json:
            print(json.dumps(dict(results=rows, notes=data["notes"], game_code_executed=False), ensure_ascii=False, indent=2))
        else:
            for row in rows:
                print(row["id"], "|", row["title"], "|", row["classification_status"])
                for claim in row["claims"]:
                    print(f"  {claim['layer']}: {claim['name']} | {claim['state']} | 行{claim['line']} | {claim['scope']}")
                if not row["claims"]:
                    print("  当前证据不足以归类；查对应知识卡或本机原报告。")
            print("\n运行时、脚本、容器和压缩分别判断；以上为历史报告分层证据，不是当前游戏检测结果。")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("分类检索失败：" + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
