#!/usr/bin/env python3
"""Inventory font PPtrs on Unity serialized level files without modifying them.

Usage:
    python trace_unity_level_font_refs.py <Data-directory> [--output report.json]

The scan reports serialized references, component text/metrics, the level file's
external-file table, and best-effort target asset names. It does not establish
which language branch or prefab is active at runtime and does not verify atlas
pixels, font coverage, or visual rendering.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

try:
    import UnityPy
except ImportError as exc:  # pragma: no cover - depends on the user's environment
    raise SystemExit(
        "UnityPy is required. Run this script with the Python environment used "
        "for the project's Unity resource tools."
    ) from exc


def script_nodes(streaming_root: Path) -> tuple[dict[bytes, Any], list[dict[str, Any]]]:
    """Collect MonoBehaviour schemas from readable Unity bundles under StreamingAssets."""
    schemas: dict[bytes, Any] = {}
    conflicts: list[dict[str, Any]] = []
    variants: dict[bytes, dict[str, tuple[str, Any]]] = defaultdict(dict)

    if not streaming_root.is_dir():
        return schemas, conflicts

    for path in sorted(streaming_root.rglob("*")):
        if not path.is_file() or path.name.endswith((".manifest", ".resS")):
            continue
        try:
            env = UnityPy.load(str(path))
        except Exception:
            continue
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            serialized_type = obj.serialized_type
            node = getattr(serialized_type, "node", None)
            script_id = getattr(serialized_type, "script_id", None)
            if node is None or not script_id:
                continue
            rendered = repr(node)
            variants[script_id].setdefault(rendered, (str(path), node))

    for script_id, found in variants.items():
        choices = list(found.values())
        schemas[script_id] = choices[0][1]
        if len(choices) > 1:
            conflicts.append(
                {
                    "script_id": script_id.hex(),
                    "schema_variants": [
                        {"source_bundle": source, "root_node": repr(node)[:240]}
                        for source, node in choices
                    ],
                    "selected_for_readback": choices[0][0],
                }
            )
    return schemas, conflicts


def object_gameobject_names(env: Any) -> dict[int, str]:
    names: dict[int, str] = {}
    for obj in env.objects:
        if obj.type.name != "GameObject":
            continue
        try:
            names[obj.path_id] = str(obj.read_typetree().get("m_Name", ""))
        except Exception:
            continue
    return names


def component_owners(env: Any) -> dict[int, list[str]]:
    owners: dict[int, list[str]] = defaultdict(list)
    for obj in env.objects:
        if obj.type.name != "GameObject":
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        name = str(tree.get("m_Name", ""))
        for component in tree.get("m_Component", []):
            pointer = component.get("component", {})
            path_id = pointer.get("m_PathID")
            if isinstance(path_id, int):
                owners[path_id].append(name)
    return owners


def external_path_table(env: Any) -> list[str | None]:
    serialized_file = getattr(env, "file", None)
    externals = getattr(serialized_file, "externals", [])
    return [getattr(item, "path", None) for item in externals]


def resolve_external_name(
    data_root: Path,
    external_path: str | None,
    path_id: int,
    cache: dict[str, dict[int, dict[str, str]]],
) -> dict[str, str] | None:
    if not external_path:
        return None
    normalized = str(PurePosixPath(external_path.replace("\\", "/")))
    if normalized not in cache:
        candidate = data_root.joinpath(*PurePosixPath(normalized).parts)
        resolved: dict[int, dict[str, str]] = {}
        if candidate.is_file():
            try:
                env = UnityPy.load(str(candidate))
                for obj in env.objects:
                    try:
                        name = obj.peek_name() or ""
                    except Exception:
                        name = ""
                    resolved[obj.path_id] = {
                        "type": obj.type.name,
                        "name": str(name),
                    }
            except Exception:
                resolved = {}
        cache[normalized] = resolved
    return cache[normalized].get(path_id)


def font_references(tree: Any, prefix: str = "") -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    if isinstance(tree, dict):
        is_pointer = "m_FileID" in tree and "m_PathID" in tree
        if is_pointer and "font" in prefix.lower():
            hits.append({"field": prefix, "pointer": tree})
            return hits
        for key, value in tree.items():
            child_path = f"{prefix}.{key}" if prefix else str(key)
            hits.extend(font_references(value, child_path))
    elif isinstance(tree, list):
        for index, value in enumerate(tree):
            hits.extend(font_references(value, f"{prefix}[{index}]"))
    return hits


def short_text(tree: dict[str, Any], limit: int = 180) -> str | None:
    for key in ("m_text", "m_Text"):
        value = tree.get(key)
        if isinstance(value, str) and value:
            return value if len(value) <= limit else value[: limit - 1] + "…"
    return None


def scan_data_directory(data_root: Path) -> dict[str, Any]:
    data_root = data_root.resolve(strict=True)
    streaming_root = data_root / "StreamingAssets"
    schemas, schema_conflicts = script_nodes(streaming_root)
    names_cache: dict[str, dict[int, dict[str, str]]] = {}
    levels: list[dict[str, Any]] = []
    totals = {"levels": 0, "components_parsed": 0, "components_with_font_refs": 0, "decode_errors": 0}
    decode_error_samples: list[dict[str, Any]] = []

    for level_path in sorted(data_root.glob("level*")):
        if not level_path.is_file() or level_path.name.endswith((".resS", ".resource")):
            continue
        try:
            env = UnityPy.load(str(level_path))
        except Exception:
            continue
        if not getattr(env, "objects", None):
            continue
        totals["levels"] += 1
        externals = external_path_table(env)
        gameobjects = object_gameobject_names(env)
        owners = component_owners(env)
        components: list[dict[str, Any]] = []

        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            serialized_type = obj.serialized_type
            node = schemas.get(getattr(serialized_type, "script_id", None))
            try:
                tree = obj.read_typetree(nodes=node) if node is not None else obj.read_typetree()
            except Exception as exc:
                totals["decode_errors"] += 1
                if len(decode_error_samples) < 64:
                    decode_error_samples.append(
                        {
                            "file": str(level_path.relative_to(data_root)),
                            "path_id": obj.path_id,
                            "script_id": getattr(serialized_type, "script_id", b"").hex(),
                            "schema_found_in_streaming_assets": node is not None,
                            "error": str(exc)[:240],
                        }
                    )
                continue
            totals["components_parsed"] += 1
            references = font_references(tree)
            if not references:
                continue
            totals["components_with_font_refs"] += 1
            gameobject_pointer = tree.get("m_GameObject", {})
            gameobject_path_id = gameobject_pointer.get("m_PathID") if isinstance(gameobject_pointer, dict) else None
            resolved_references = []
            for item in references:
                pointer = item["pointer"]
                file_id = pointer.get("m_FileID")
                path_id = pointer.get("m_PathID")
                if not isinstance(file_id, int) or not isinstance(path_id, int):
                    resolved_references.append(item)
                    continue
                target: str | None
                target_name = None
                if file_id == 0:
                    target = "<same serialized file>"
                    target_name = {
                        "type": next((candidate.type.name for candidate in env.objects if candidate.path_id == path_id), "unknown"),
                        "name": next((str(candidate.peek_name() or "") for candidate in env.objects if candidate.path_id == path_id), ""),
                    }
                elif 0 < file_id <= len(externals):
                    target = externals[file_id - 1]
                    target_name = resolve_external_name(data_root, target, path_id, names_cache)
                else:
                    target = f"<invalid fileID {file_id}>"
                resolved_references.append(
                    {
                        "field": item["field"],
                        "file_id": file_id,
                        "path_id": path_id,
                        "target_file": target,
                        "resolved_asset": target_name,
                    }
                )

            components.append(
                {
                    "path_id": obj.path_id,
                    "script_id": getattr(serialized_type, "script_id", b"").hex(),
                    "gameobject_path_id": gameobject_path_id,
                    "gameobject_name": gameobjects.get(gameobject_path_id),
                    "owners": owners.get(obj.path_id, []),
                    "text": short_text(tree),
                    "font_size": tree.get("m_fontSize", tree.get("m_FontData", {}).get("m_FontSize") if isinstance(tree.get("m_FontData"), dict) else None),
                    "font_weight": tree.get("m_fontWeight"),
                    "font_style": tree.get("m_fontStyle"),
                    "auto_sizing": tree.get("m_enableAutoSizing"),
                    "overflow_mode": tree.get("m_overflowMode"),
                    "word_wrapping": tree.get("m_enableWordWrapping"),
                    "references": resolved_references,
                }
            )

        levels.append(
            {
                "file": str(level_path.relative_to(data_root)),
                "externals": externals,
                "font_components": components,
            }
        )

    return {
        "data_root": str(data_root),
        "scope": "serialized Unity level* files under one Data directory",
        "totals": totals,
        "decode_error_sample_limit": 64,
        "decode_error_samples": decode_error_samples,
        "decode_error_samples_truncated": totals["decode_errors"] > len(decode_error_samples),
        "script_schema_conflicts": schema_conflicts,
        "levels": levels,
        "limitations": [
            "Serialized PPtrs show candidate references, not proof a scene/prefab or language branch is active at runtime.",
            "An unresolved external asset name does not invalidate the PPtr; the external target may be embedded or outside the supplied Data directory.",
            "This inventory does not validate glyph coverage, atlas pixels, material/shader behavior, or visual rendering.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path, help="Unity Data directory containing level* files and StreamingAssets/")
    parser.add_argument("--output", type=Path, help="optional new JSON report path; refuses to overwrite")
    parser.add_argument("--overwrite", action="store_true", help="allow replacing an existing report path")
    args = parser.parse_args()

    if args.output and args.output.exists() and not args.overwrite:
        parser.error(f"refusing to overwrite existing report: {args.output}")
    try:
        report = scan_data_directory(args.data_root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(json.dumps({"output": str(args.output.resolve()), "totals": report["totals"]}, ensure_ascii=False))
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
