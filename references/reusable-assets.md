# Reusable helpers

Choose a helper by its explicit input contract. It does not discover a game
format or prove runtime behavior. Case-specific source, actual games, font files
and third-party tool implementations are not shipped. Engine-specific code is
selected through [the engine index](engine-index.md).

| Helper | Scope |
|---|---|
| [audit_annotation_removal.py](../scripts/audit_annotation_removal.py) | Read-only comparison of parsed records after an explicitly defined annotation removal. |
| [audit_font_cmap.py](../scripts/audit_font_cmap.py) | Read-only cmap coverage/provenance for a supplied required-character text file. |
| [audit_frozen_soft_breaks.py](../scripts/audit_frozen_soft_breaks.py) | Read-only JSONL audit of frozen wording and explicit soft-break boundaries. |
| [audit_indexed_uf_metrics.py](../scripts/audit_indexed_uf_metrics.py) | Read-only metrics/diff audit for the guarded indexed UTF-8-key UF subset. |
| [audit_native_extents.py](../scripts/audit_native_extents.py) | Read-only checks for caller-proven native payload extents and alignment. |
| [audit_outline_font.py](../scripts/audit_outline_font.py) | Read-only TTF/CFF cmap, outline, raster and optional approved-sample audit. |
| [check_font_source_coverage.py](../scripts/check_font_source_coverage.py) | Audit a source font's Unicode CMap; this does not verify a native game font. |
| [preview_switch_bntx.py](../scripts/preview_switch_bntx.py) | Read-only preview decoder for single-layer, block-linear Switch BNTX textures. |
| [read_vita_fself.py](../scripts/read_vita_fself.py) | Read the verified C0, clear/compressed, ELF32-ARM FSELF subset. |
| [semantic_wrap.py](../scripts/semantic_wrap.py) | Plan a fixed number of explicit visual lines without editing any text. |
| [switch_alpha8.py](../scripts/switch_alpha8.py) | Encode the aligned, single-mip Unity Switch Alpha8 block layout. |
| [switch_alpha8_readback.py](../scripts/switch_alpha8_readback.py) | Read the proven aligned, single-mip Unity Switch Alpha8 block layout. |
| [tmp_sdf_repack.py](../scripts/tmp_sdf_repack.py) | Pack padded TextMeshPro SDF glyph cells into a single native-size alpha plane. |
| [trace_unity_level_font_refs.py](../scripts/trace_unity_level_font_refs.py) | Inventory font PPtrs on Unity serialized level files without modifying them. |
| [verify_choice_contract.py](../scripts/verify_choice_contract.py) | Read-only invariants for title-adapter choice exports; no engine assumptions. |
| [verify_fixed_layout.py](../scripts/verify_fixed_layout.py) | Read-only streaming proof for a fixed-size binary with approved edit ranges. |
| [verify_font_samples.py](../scripts/verify_font_samples.py) | Read-only verification of approved native font byte spans in a ZIP/tree. |
| [verify_patch_zip.py](../scripts/verify_patch_zip.py) | Read-only ZIP, payload-manifest, and SHA-256 verifier for native patch archives. |
| [verify_pyinstaller_payloads.py](../scripts/verify_pyinstaller_payloads.py) | Inspect a trusted locally built PyInstaller EXE without executing app code. |
| [verify_release_bundle_zip.py](../scripts/verify_release_bundle_zip.py) | Verify a flat delivery ZIP against the files in a source directory. |
| [verify_soft_wrap.py](../scripts/verify_soft_wrap.py) | Audit already parsed before/after soft-wrap records using standard Python. |
| [verify_sparse_raster_patch.py](../scripts/verify_sparse_raster_patch.py) | Audit decoded raster edits confined to explicitly declared pixel rectangles. |
| [verify_switch_patch_zip.py](../scripts/verify_switch_patch_zip.py) | Verify a Switch patch ZIP and its SHA256SUMS.txt without extracting it. |
| [verify_tmp_sparse_append.py](../scripts/verify_tmp_sparse_append.py) | Verify append-only TMP font tables and a single decoded Alpha8 atlas. |
| [verify_unity_embedded_fonts.py](../scripts/verify_unity_embedded_fonts.py) | Read-only proof of approved Font.m_FontData in explicitly listed Unity bundles. |
| [verify_utf16_line_endings.py](../scripts/verify_utf16_line_endings.py) | Read-only UTF-16LE+BOM EOL audit; does not discover a native reader contract. |
| [verify_vita_fself_dump_view.py](../scripts/verify_vita_fself_dump_view.py) | Read-only check of the mirrored-ELF dump view used by a verified Vita3K loader. |

## Built-in extraction tools

[Extraction tool index](../scripts/extraction/index.md) routes to the self-written
readers, probes, native-record validator and reading-output checks. They live in
`scripts/extraction/` with their own adjacent `_lib` namespace to avoid colliding
with patch codecs. Invoke a CLI by its file path; do not mix the two `_lib` trees
into one import namespace or overwrite a mature private adapter of the same name.

| Task | Entry and boundary |
|---|---|
| Container/signature candidates | [identify.py](../scripts/extraction/identify.py), [probe.py](../scripts/extraction/probe.py); candidates need schema/consumer proof |
| Stable source handoff | [extraction_records.py](../scripts/extraction/extraction_records.py); source/member/span hashes, unique selectors and ordered native fields |
| Explicit reading projection | Same validator's `--reading`; adapter-authored mappings, not inferred page semantics or native writing |
| Reading TXT/report checks | [check_text.py](../scripts/extraction/check_text.py), [wrapup.py](../scripts/extraction/wrapup.py); inspect explicit inputs, no re-extraction side effects |
| Guarded formats and structure libraries | [Full tool list](../scripts/extraction/index.md); each docstring/index row states its exact supported variant |

Handoff comparison permits translation and derived reading changes. Wrap-only
revisions still need flattened-text and soft-boundary checks against frozen
wording. Follow [stage integration](integration.md) before selecting a writer.
Tool-source boundaries and external acquisition are listed in
[provenance](../scripts/extraction/provenance.md) and [dependencies](dependencies.md).

## Internal codecs and tests

`scripts/_lib/` contains guarded STCM2L/GSTL/GBNL, Utage, IL2CPP, UF, bitmap and
SDF helpers plus bounded ZIP/IPS readers. Their own docstrings define supported
headers, flags, extent/encoding semantics and refusal behavior. A synthetic test
does not select the schema for a new game. Prove source/no-op and actual native
consumer compatibility before using a writer; do not disable assertions.

Adjacent `test_*.py` files use synthetic fixtures. Some explicitly accept an
external font or a new isolated work directory; see [testing](testing.md). Optional
libraries and external native tools must be obtained through [dependencies](dependencies.md).

## Parsed soft-wrap check

[verify_soft_wrap.py](../scripts/verify_soft_wrap.py) checks a caller-proven fixed
line-count contract. [audit_frozen_soft_breaks.py](../scripts/audit_frozen_soft_breaks.py)
handles frozen wording with optional row-count changes. Neither identifies
native page boundaries or judges semantics. See [layout](layout.md).

## ISO delivery template

[PSP delivery](details/psp-delivery.md) describes the resource-free base and
separately selected growth extension in `assets/psp-iso-patcher-template/`. The
native resource adapter, exact source identity and patch payload are created
in each user's separate project. Do not add them to this repository.

## Authorized Windows recycling

[recycle_only_native.cs](../scripts/recycle_only_native.cs) is an original Windows
Shell IFileOperation wrapper for caller-approved paths. `QueryBin(volumeRoot)`
accepts a caller-supplied volume (or null for all volumes), `LinkCount(path)`
inspects file links and `Recycle(path)` refuses a permanent-delete fallback.
The wrapper does not resolve allowed roots, check ownership or authorize cleanup;
perform the [closeout checks](verification.md#closeout) before calling it. It is
source only and requires Windows/PowerShell `Add-Type`; no compiled DLL is shipped.
