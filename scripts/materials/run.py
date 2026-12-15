"""在新副本中运行经过审阅的公开源码入口；检索统一使用 find.py。

只接受统一目录中的精确 source ID；复制并验证同源依赖后才导入或运行。
受保护、仅参考、未解析依赖的历史入口仍需先适配，不因本工具而获准执行。
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
import runpy
import sys

from find import ROOT, load_catalog, relative
from prepare import plan, copy_sources
from tool_contract import dependency_groups

LIBRARY = {"static-reviewed-library", "configuration-required-library", "static-reviewed-cli", "configuration-required-cli"}
CLI = {"static-reviewed-cli", "configuration-required-cli"}
_ACTIVE_NAMESPACE = None


def prepare_entry(entries, ident, destination, *, root=ROOT, cli=False):
    matches = [row for row in entries if row["id"] == ident and row["kind"] == "source"]
    if len(matches) != 1:
        raise ValueError("必须选择唯一的 source 资料编号")
    entry = matches[0]
    if entry["status"] not in (CLI if cli else LIBRARY):
        raise ValueError("该历史源码没有经过审阅的可执行接口；先在独立副本适配")
    rows, unresolved = plan(entries, [ident])
    if any(item["detail"].get("kind") != "external-package" for item in unresolved):
        raise ValueError("存在未解析的内部或动态依赖；先用 prepare.py 准备来源树并适配")
    if _ACTIVE_NAMESPACE is not None:
        raise ValueError("同一进程只能加载一个准备副本；请启动新 Python 进程")
    copy_sources(root, rows, destination, [ident])
    return entry


def configure(entry, destination, config=None):
    global _ACTIVE_NAMESPACE
    if _ACTIVE_NAMESPACE is not None:
        raise ValueError("同一进程只能加载一个准备副本")
    _ACTIVE_NAMESPACE = entry["namespace"]
    destination = Path(destination).resolve()
    file = destination.joinpath(*relative(entry["restore_relative"]).parts)
    if not file.is_file() or not file.resolve().is_relative_to(destination):
        raise ValueError("准备的入口缺失或越出副本")
    contract = entry.get("source_contract", {})
    # 不混用已加载的同名历史模块；标准库/第三方外部包由当前解释器提供。
    for item in dependency_groups(contract)[0]:
        module = item["module"].split(".")[0]
        loaded = sys.modules.get(module)
        if loaded is not None:
            actual = getattr(loaded, "__file__", None)
            if actual is None or not Path(actual).resolve().is_relative_to(destination):
                raise ValueError("已加载同名模块与所选来源冲突：" + module)
    sys.path[:0] = [str(file.parent), str(destination)]
    if config is not None:
        module_name = contract.get("configuration_module")
        if not module_name:
            raise ValueError("该入口没有配置模块合同")
        config_file = destination / (module_name + ".py")
        if not config_file.is_file():
            raise ValueError("准备副本缺少已索引的配置模块")
        spec = importlib.util.spec_from_file_location(module_name, config_file)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        module.load(config)
    return file


def load_library(ident, destination, config=None, *, root=ROOT):
    """复制来源后载入已审接口；destination 必须尚不存在。"""
    sys.dont_write_bytecode = True
    entries = load_catalog(root / "scripts/materials/catalog.json")
    entry = prepare_entry(entries, ident, Path(destination), root=root)
    file = configure(entry, destination, config)
    spec = importlib.util.spec_from_file_location("_ptp_selected_" + ident.replace("-", "_"), file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", help="find.py 返回的统一 source 编号")
    parser.add_argument("--out", type=Path, required=True, help="尚不存在的源码副本目录")
    parser.add_argument("--config", type=Path, help="使用者提供的独立配置 JSON")
    args, arguments = parser.parse_known_args(argv)
    if arguments and arguments[0] != "--":
        parser.error("历史工具参数必须放在 -- 后")
    try:
        sys.dont_write_bytecode = True
        entries = load_catalog(ROOT / "scripts/materials/catalog.json")
        entry = prepare_entry(entries, args.id, args.out, cli=True)
        file = configure(entry, args.out, args.config)
        sys.argv = [str(file), *arguments[1:]]
        runpy.run_path(str(file), run_name="__main__")
        return 0
    except (OSError, ValueError, KeyError) as error:
        print("源码入口拒绝执行：" + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
