"""静态解释所选源码的参数、配置用途和依赖；不导入历史源码。"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re

from find import checked_file


def literal(node, default=None):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError):
        return default


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return call_name(node.value) + "." + node.attr
    return ""


def role_for(name, calls):
    """Describe observed syntax, never invent the removed value or its type."""
    upper = name.upper()
    if "bytes_value" in calls:
        return "十六进制字节串", "保持原工具的字节语义，由当前项目提供"
    if any(x in upper for x in ("KEYSET", "SECRET", "TOKEN", "PASSWORD", "CREDENTIAL")):
        return "凭据或凭据文件", "仅在使用者自己的配置中提供，不写入公开示例"
    if any(x in upper for x in ("FONT", "TTF", "OTF")):
        return "字体或字体位置", "提供实际选定且许可合适的字体；先核字集与样式"
    if any(x in upper for x in ("OUT", "DEST", "DELIVERY", "RELEASE")):
        return "输出位置或输出配置", "选择独立的新输出，检查原工具是否会覆盖"
    if "CACHE" in upper:
        return "缓存位置", "使用当前项目的缓存；不存在时不得恢复旧本机目录"
    if any(x in upper for x in ("ROOT", "SOURCE", "INPUT", "ROMFS", "WORK", "BASE", "PATH", "DIR")):
        return "资源或工作目录", "按输入层级核对当前资源；变量名不能证明内容"
    if any(x in upper for x in ("TRANS", "NAMES", "MAPPING", "TABLE", "CHARSET", "TEXT")):
        return "文字、映射或表数据", "从使用者项目生成；不能猜测被移除的完整数据"
    return "显式项目值", "用途由下列赋值目标和调用形式确定；类型未证时先检查源码"


def inspect_python(text):
    tree = ast.parse(text)
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    arguments, config_uses, imports, functions, barriers = [], {}, [], [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.extend(alias.name for alias in node.names) if isinstance(node, ast.Import) else imports.append(node.module or "")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and parents.get(node) is tree:
            functions.append({"name": node.name, "signature": ast.unparse(node.args), "line": node.lineno})
        if isinstance(node, ast.Raise) and parents.get(node) is tree:
            barriers.append({"line": node.lineno, "kind": "顶层停止，须先适配"})
        if not isinstance(node, ast.Call):
            continue
        name = call_name(node.func)
        if name.endswith(".add_argument"):
            flags = [literal(x) for x in node.args]
            if not flags or not all(isinstance(x, str) for x in flags):
                continue
            fields = {x.arg: literal(x.value) for x in node.keywords if x.arg}
            positional_required = not flags[0].startswith("-") and fields.get("nargs") not in {"?", "*"}
            arguments.append({"names": flags, "required": fields.get("required", False) or positional_required,
                              "action": fields.get("action", "store"), "nargs": fields.get("nargs"),
                              "help": fields.get("help"), "choices": fields.get("choices"), "line": node.lineno})
        if not node.args or name.rsplit(".", 1)[-1] not in {"value", "path", "bytes_value"}:
            continue
        if not re.search(r"(?:_ptp|config)", name, re.I):
            continue
        key = literal(node.args[0])
        if not isinstance(key, str):
            continue
        targets = []
        cursor = node
        while cursor in parents:
            cursor = parents[cursor]
            if isinstance(cursor, (ast.Assign, ast.AnnAssign)):
                nodes = cursor.targets if isinstance(cursor, ast.Assign) else [cursor.target]
                targets = [ast.unparse(x) for x in nodes]
                break
            if isinstance(cursor, (ast.FunctionDef, ast.ClassDef)):
                break
        row = config_uses.setdefault(key, {"key": key, "targets": [], "calls": [], "lines": []})
        row["targets"] += [target for target in targets if target not in row["targets"]]
        row["calls"] += [name.rsplit(".", 1)[-1]]
        row["lines"].append(node.lineno)
    for row in config_uses.values():
        row["calls"] = sorted(set(row["calls"]))
        row["role"], row["instruction"] = role_for(" ".join(row["targets"]), row["calls"])
    return {"arguments": arguments, "configuration": list(config_uses.values()), "imports": sorted(set(imports)),
            "functions": functions, "barriers": barriers, "analysis": "AST静态接口观察；未执行代码或证明解析行为"}


def dependency_groups(contract):
    """兼容早期逐项记录。缺失的相邻模块沿用未解决依赖记录。"""
    deps = contract.get('dependencies', {})
    if isinstance(deps, dict):
        return deps.get('internal', []), deps.get('external_imports', [])
    internal = [d for d in deps if d['kind'] == 'sibling' and d['status'] == 'included']
    external = [d['module'] for d in deps if d['kind'] in ('external-package', 'platform-runtime', 'external-provider')]
    return internal, external


def describe(root, entry, rows):
    source = checked_file(root, entry["files"][0])
    result = {"id": entry["id"], "title": entry["title"], "status": entry["status"],
              "availability": entry.get("availability", "reference"),
              "entry": entry["restore_relative"], "namespace": entry["namespace"],
              "preferred_tool": entry.get("preferred_tool"), "unresolved_dependencies": [],
              "sources": [], "configuration": [], "configuration_template": {},
              "external_dependencies": [], "execution": "先准备副本，再按接口和来源限制选用"}
    config = {}
    for row in rows:
        result["unresolved_dependencies"].extend({"owner": row["id"], **item} for item in row.get("unresolved_dependencies", []))
        contract = row.get("source_contract", {})
        result["external_dependencies"].extend(dependency_groups(contract)[1])
        path = checked_file(root, row["files"][0])
        try:
            details = inspect_python(path.read_text(encoding="utf-8")) if path.suffix == ".py" else {"analysis": "非Python源码，需按该语言审阅"}
        except (SyntaxError, UnicodeError) as error:
            details = {"analysis": "原样保留源码；当前Python不能静态解释，须检查语言版本或编码", "diagnostic": type(error).__name__}
        result["sources"].append({"id": row["id"], "path": row["restore_relative"], **details})
        declared = [*row.get("configuration_keys", []), *contract.get("configuration_keys", []),
                    *[item.get("key") for item in row.get("configuration", []) if isinstance(item, dict)]]
        observed = {item["key"]: item for item in details.get("configuration", [])}
        for key in [*declared, *observed]:
            if not isinstance(key, str):
                continue
            item = config.setdefault(key, {"key": key, "uses": []})
            use = {"source": row["restore_relative"], **observed.get(key, {"role": "已声明项目值", "instruction": "未静态解析到用途；核对该来源合同"})}
            if use not in item["uses"]:
                item["uses"].append(use)
    result["configuration"] = list(config.values())
    result["configuration_template"] = {key: None for key in config}
    result["external_dependencies"] = sorted(set(result["external_dependencies"]))
    if "protected" in entry["status"] or any(x.get("barriers") for x in result["sources"]):
        result["execution"] = "包含停止屏障；先适配，不能直接运行或仅删除屏障"
    elif result["configuration"]:
        result["execution"] = "须提供明确配置，并核对同源依赖；配置键原样保留"
    return result


def render(result):
    lines = ["# 所选工具的使用合同", "", f"材料编号：`{result['id']}`。入口：`{result['entry']}`。",
             f"状态：`{result['status']}`。{result['execution']}。", "",
             "本页由源码语法和目录元数据生成；未导入历史源码，不代表完整提取或游戏运行验证。", ""]
    if result.get("preferred_tool"):
        lines += [f"优先检查当前入口：`{result['preferred_tool']}`。历史接口仍保留用于比较。", ""]
    entry = next((x for x in result["sources"] if x["path"] == result["entry"]), {})
    lines += ["## 输入与参数", "", "| 参数 | 必填 | 帮助/形式 |", "|---|---|---|"]
    for arg in entry.get("arguments", []):
        text = arg.get("help") or ("取值：" + str(arg["choices"]) if arg.get("choices") else "原入口未提供说明；按来源用途核对")
        lines.append(f"| {' / '.join(arg['names'])} | {'是' if arg['required'] else '否'} | {str(text).replace('|', '/')} |")
    if not entry.get("arguments"):
        lines += ["| 未静态识别到 argparse 参数 | — | 可能是纯库、旧位置参数或停止入口；不要猜CLI |"]
    lines += ["", "## 配置用途", "", "`CONFIG-TEMPLATE.json` 仅列键并以 null 留空；不会填充旧路径或私人值。",
              "配置名不可擅自改写；下表用赋值目标解释用途。不同来源即使键相同也分别核对。", ""]
    for item in result["configuration"]:
        lines += [f"- `{item['key']}`："]
        for use in item["uses"]:
            targets = ", ".join(use.get("targets", [])) or "未识别赋值目标"
            lines += [f"  - `{use['source']}` → `{targets}`；{use['role']}。{use['instruction']}。"]
    if not result["configuration"]:
        lines += ["此依赖闭包未发现已声明或直接调用的配置键；仍需核对动态读取及位置参数。"]
    lines += ["", "## 依赖与验证", "", "外部导入：" + (", ".join(result["external_dependencies"]) or "目录未声明"), "",
              "先对用户自行准备的小样本核对格式、边界和预期输出；全量覆盖与运行另行记录。",
              "未解决依赖：", "", "```json", json.dumps(result["unresolved_dependencies"], ensure_ascii=False, indent=2), "```", ""]
    return "\n".join(lines)
