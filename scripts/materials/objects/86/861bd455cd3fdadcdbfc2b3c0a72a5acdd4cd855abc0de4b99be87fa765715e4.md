# Historical source scope: case-black-wolves-saga-ns-20261204

This scope contains 28 independently indexed sources. Preserve the original relative hierarchy and local module namespace. Use the top-level catalog to choose one exact source id, then inspect its dependency ids and configuration keys. An identical basename in another scope is not evidence of compatibility.

`static-reviewed-library` retains the original callable library API; pure library imports are not blanket blocked. `static-reviewed-cli` retains its actual guarded command line. `configuration-required-*` preserves that interface but requires values configured before import. These statuses describe static review, not game-format or runtime acceptance.

`protected-historical-source` has a RuntimeError before imports, defaults, decorators, class bodies or top-level actions. This is deliberately source-only; adapt concrete project I/O and review dependencies before execution. There is no generated historical_setup() and no pretend runnable entrypoint. Native and shell source also require separate adaptation/compilation and cannot be run by source_tools.py.

For available libraries use source_tools.load_library(id, config_json); for reviewed CLIs use source_tools.py run id -- arguments. Configure only the selected scope, with explicitly supplied input/output folders and external data. Configuration JSON is user project data, not included in this collection. `${PTP_INPUT_*}` markers in non-Python source require explicit editing before compilation.

No third-party implementation, fonts, game files, text mappings, keys, firmware or private reports are bundled. External imports and unavailable dependencies remain explicit in catalog.json. The top-level EXTERNAL_DEPENDENCIES.md gives acquisition routes. No original input, accepted patch, live process, game, native compiler or historical builder was run by the export review.
