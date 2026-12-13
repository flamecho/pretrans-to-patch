"""按已观察结构寻找参考，不运行历史读取器。

一个观察文件只描述一个资源/消费者层。报告内各章节和表行分别排序，
否定/对照/推测不作肯定证据，检索排名不代表格式兼容或已具备写回能力。
"""
from __future__ import annotations

import argparse
import fnmatch
import json
from pathlib import Path
import sys

from find import ROOT, checked_file, load_catalog, normalized

WEIGHTS = dict(signature=9, command=7, layout=6, control=6, format=4,
               resource=2, container=1, encoding=1, compression=1, font=1, platform=0.5)
DISCRIMINATING = {"signature", "command", "layout", "control", "format"}
STATES = {"observed", "reported", "hypothesis", "absent"}


def observations(data):
    rows = data.get("observations")
    if not isinstance(rows, list) or not rows:
        raise ValueError("supply observations for one identified resource/consumer layer")
    result, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or row.get("kind") not in WEIGHTS:
            raise ValueError("unknown observation kind")
        value = row.get("value")
        state = row.get("state", "reported")
        evidence = row.get("evidence", "")
        if not isinstance(value, str) or not value.strip() or len(value) > 300 or state not in STATES:
            raise ValueError("invalid observation value/state")
        if state in {"observed", "absent"} and (not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError("observed/absent facts require a span, handler or other concrete evidence")
        identity = (row["kind"], value.casefold(), state)
        if identity in seen:
            continue
        seen.add(identity)
        result.append(dict(kind=row["kind"], value=value.strip(), state=state, evidence=evidence))
    return result


def matches(value, pattern, kind):
    if kind == "resource" and any(c in pattern for c in "*?"):
        return fnmatch.fnmatchcase(value.replace("\\", "/").rsplit("/", 1)[-1].casefold(), pattern.casefold())
    return bool(normalized(pattern)) and normalized(value) == normalized(pattern)


def rank_profiles(profiles, facts):
    results = []
    for profile in profiles:
        shared, conflicts = [], []
        for fact in facts:
            if fact["state"] == "hypothesis":
                continue
            if any(matches(fact["value"], p, fact["kind"]) for p in profile.get("signals", {}).get(fact["kind"], [])):
                (conflicts if fact["state"] == "absent" else shared).append(fact)
        if not shared:
            continue
        kinds = {r["kind"] for r in shared}
        # Repeating a carrier/encoding does not manufacture stronger evidence.
        score = sum(WEIGHTS[k] for k in kinds) - sum(WEIGHTS[k] for k in {r["kind"] for r in conflicts})
        results.append(dict(id=profile["id"], title=profile["title"], guide=profile["guide"],
                            rank_points=score,
                            evidence_band="structural-candidate" if kinds & DISCRIMINATING else "context-only",
                            shared=shared, conflicts=conflicts, must_verify=profile["must_verify"],
                            compatibility="not-assessed", writer_support="not-inferred"))
    return sorted(results, key=lambda r: (-r["rank_points"], r["id"]))


def rank_references(entries, facts, limit):
    results = []
    for entry in entries:
        if entry["kind"] != "knowledge":
            continue
        scoped = {}
        if "classification_claims" in entry:
            for claim in entry["classification_claims"]:
                if claim["state"] not in {"report-assertion", "structural-mention"}:
                    continue
                # 跨平台对照的同一表行仍可能有多列；未拆到列的声明只单独定位，不能拼接。
                scope = claim["scope"]
                if claim.get("scope_role") in {"cross-edition-comparison", "edition-or-comparison-resource"}:
                    scope += "/entity/" + claim["entity"]
                if claim.get("scope_role") == "maintenance-reference":
                    continue
                bucket = scoped.setdefault(scope, [])
                bucket.extend([claim["entity"], claim.get("token", "")])
            # 旧搜索词仍能找资源，但只能产生文档级查阅线索；不与某章节证据拼接。
            scoped["unscoped-discovery"] = entry.get("search_terms", [])
        else:
            scoped["legacy-discovery"] = [*entry.get("search_terms", []), *entry.get("engines", [])]
        candidates = []
        for scope, fields in scoped.items():
            normalized_fields = [normalized(v) for v in fields if v]
            shared, conflicts = [], []
            for fact in facts:
                if fact["state"] == "hypothesis":
                    continue
                needle = normalized(fact["value"])
                if needle and any(needle == f or (len(needle) >= 4 and needle in f) for f in normalized_fields):
                    (conflicts if fact["state"] == "absent" else shared).append(fact)
            if not shared:
                continue
            kinds = {r["kind"] for r in shared}
            score = sum(WEIGHTS[k] for k in kinds) - sum(WEIGHTS[k] for k in {r["kind"] for r in conflicts})
            if scope == "unscoped-discovery":
                score = min(score, 0.5)
            candidates.append(dict(id=entry["id"], title=entry["title"], documentation=entry.get("documentation"),
                                   rank_points=score, shared=shared, conflicts=conflicts, report_scope=scope,
                                   evidence_band="discovery-only" if scope == "unscoped-discovery" else
                                                 "structural-reference" if kinds & DISCRIMINATING else "context-only",
                                   evidence_scope=entry["status"], compatibility="not-assessed"))
        if candidates:
            results.append(max(candidates, key=lambda r: (r["rank_points"], r["report_scope"])))
    return sorted(results, key=lambda r: (-r["rank_points"], r["title"], r["id"]))[:limit]


def route(data, profiles, entries, limit=8):
    facts = observations(data)
    positive = [r for r in facts if r["state"] not in {"hypothesis", "absent"}]
    if not positive:
        raise ValueError("at least one positive observed/reported feature is required")
    families = rank_profiles(profiles, facts)[:limit]
    references = rank_references(entries, facts, limit)
    return dict(schema="pretrans-structural-references/1", unit=data.get("unit", "unspecified-layer"),
                source_identity=data.get("source_identity", {}), observations=facts,
                deferred_hypotheses=[r for r in facts if r["state"] == "hypothesis"],
                family_candidates=families, reference_candidates=references,
                warnings=["排名只决定查阅顺序，不是兼容概率或格式检测结果。",
                          "仅容器、压缩、编码、字体或平台相同，不能选择剧情解析器。",
                          "归档、成员、脚本与字体分开观察；缺失证据只适用于已检查的资源层。",
                          "打开选中声明，逐字段比较当前字节结构，再做有界的只读适配验证。",
                          "未知指令或范围保持未解，不猜长度跳过，也不把读取器自动当作写回器。"],
                next_guide="references/extraction/structural-reuse.md", historical_code_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, help="单个资源层的观察JSON")
    for kind in WEIGHTS:
        parser.add_argument("--"+kind, action="append", default=[])
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.limit <= 30:
            raise ValueError("limit must be 1..30")
        data = json.loads(args.evidence.read_text("utf-8-sig")) if args.evidence else {"observations": []}
        data.setdefault("observations", [])
        for kind in WEIGHTS:
            data["observations"].extend(dict(kind=kind, value=value, state="reported", evidence="CLI search feature; source not opened by this tool")
                                        for value in getattr(args, kind))
        profile_data = json.loads(Path(__file__).with_name("structural-profiles.json").read_text("utf-8"))
        entries = load_catalog(Path(__file__).with_name("catalog.json"))
        result = route(data, profile_data["profiles"], entries, args.limit)
        for row in result["family_candidates"]:
            checked_file(ROOT, row["guide"])
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for row in result["family_candidates"]:
                print(f"[{row['evidence_band']}] {row['title']}；查阅排序分 {row['rank_points']:g}")
                print("  说明:", row["guide"])
                print("  匹配:", "; ".join(r["kind"]+"="+r["value"] for r in row["shared"]))
                if row["conflicts"]:
                    print("  冲突/否定证据:", "; ".join(r["value"] for r in row["conflicts"]))
                for check in row["must_verify"]:
                    print("  待核对:", check)
            print("\n可参考的历史证据：")
            for row in result["reference_candidates"]:
                print(f"  {row['id']} | {row['title']} | {row['documentation']}")
            print("\n这些是结构参考候选。按", result["next_guide"], "建立差异表并验证新输入；本命令不运行提取器。")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("structural search error: "+str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
