# PSP native capacity and profile regressions

Use when PSP fonts become corrupt only after another resource loads, a font
container validates but late glyphs fail, or a wrap-only revision still breaks
phrases despite apparently fitting its lines. These are hypotheses to prove from
the exact title's consumer; no address, capacity, alignment, window number or
profile value in a case is a default for another game.

## Diagnose a native buffer overwrite

1. Bind the report to the exact base executable/resource revision. Trace the
   allocation table or allocator, every load caller, resource length source,
   destination pointer and any switching/cache path. A well-formed FNT does not
   prove its destination buffer is large enough.
2. Compare each loaded byte length to its actual allocation, including any
   terminator, header, alignment or reader-specific rounding. Check address
   ranges against adjacent buffers and total native memory budget; do not infer
   heap safety from free space in an archive or from a successful first load.
3. Reproduce the suspected sequence with the real consumer instructions and
   caller state in an isolated CPU harness. Snapshot an earlier resource before
   and after loading the next resource; compare bytes and a glyph near the
   suspected tail. The old undersized allocation is the negative control.
4. Apply the smallest proven fix. If it changes allocation constants, derive
   capacities from the maximum shipped resource sizes and the target allocator's
   alignment rule. Keep unrelated code, headers, relocation records and font
   records unchanged, and show the total additional memory and its budget.
5. Run the same sequence with the repaired build at multiple nonzero load bases
   when the executable is relocatable. Use its real relocation records; test
   cache/style switches and all affected resources. Check complete resource
   bytes and native glyph lookups after each load, not just a parser round trip.
6. Independently decode any rebuilt signed/container executable and require exact
   equality with the intended analysis payload. This proves container readback,
   not game startup or GPU rendering. Keep `runtime_tested` false until the exact
   delivered build has been exercised in the requested runtime.

Prefer a failing negative control before changing the binary. If the corruption
does not reproduce, continue tracing cache lifetime, parser bounds and lookup
mapping instead of increasing capacities speculatively.

## Re-establish a window's real geometry

Resolve the script's window/style selector through the executable or live
consumer to its actual geometry profile. Record effective inner width, height,
scale, line pitch and punctuation overhang independently. Names such as
`normal`, `togaki`, `log` or `message` are labels, not a layout contract.

For a wrap-only revision, freeze wording first, then reflow against that resolved
profile and the actual glyph advances. Validate every affected page with maximum
supported dynamic-name expansion and native line/height logic. Compare flattened
text, ordered macros, controls, branches, clicks and hard page identities with
the frozen source. Preserve intentional page breaks. Review punctuation,
short rows and phrase boundaries after machine checks; a fit flag alone does not
establish readable cuts. Bind the final script and profile hashes into packaged
readback evidence.

In compiled scripts, adding or removing soft LF bytes can change string-pool
capacity/count fields even though flat wording is identical. Recompute fields
whose semantics the native parser establishes, then independently reparse both
the script and any directory/index mirror. Preserve unrelated counters, labels
and control trees; do not insist every scalar is unchanged or update unknown
scalars merely because their values appear correlated.
