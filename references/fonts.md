# Fonts: selection through packaged glyphs

## Establish the actual face

Trace dialogue, nameplates, menus, settings, name input, ruby and fallback paths
independently. A font file with zero embedded bytes can use a platform font; a
nearby font name is not evidence that the component uses it. Resolve the complete
serialized pointer, including its external file index and owning bundle.

Use the requested family when given. Otherwise compare styles from the actual
original glyphs and select a properly licensed Chinese face for each role.
Keep upstream source, license, selected weight and provenance. Font files and
third-party rasterizers are separate dependencies, not project-specific assets
to copy automatically into a reusable skill.

If text decoding uses a custom/PUA glyph table, follow the proved source
[decoding path](extraction/decode.md) first. A Chinese font cannot repair a wrong
character mapping. Collect required characters from native display fields across
the requested scope, not from reading-view prefixes or unfiltered resource pools.
Keep separately used UI/input/fallback faces in the same coverage ledger.

## Preview gate

When approval is requested, show ten original/candidate character pairs using
the real original font and a reopened candidate native font. Label role, native
size, weight, baseline, stroke and any enlarged inspection scale. Re-render at
the requested size; do not scale an old bitmap. Tie approval to hashes/settings,
then prove approved glyph records/pixels survive full production and packaging.
Do not claim candidate cmap coverage proves native glyph lookup or visible ink.

## Preserve independent dimensions

Keep outline size, raster grid, display scale, storage cell, bearing, pen advance,
line pitch and clipping bounds separate. Enlarging ink does not imply enlarging
advance. Use one baseline per face rather than centering every glyph's ink box.
Retain natural proportions and punctuation bearings; apply an offset only once
across raster and descriptor. Check Latin, digits and narrow punctuation even
when Han coverage is complete. Compare actual quads and ink, not row grouping
heuristics that can conceal floating punctuation or tiny digits.

For indexed fonts, derive palette order, alpha/color meaning, transparent index,
nibble order, row stride and swizzle from the source. Quantize against that
palette. Inspect padded masks after downsampling and quantization, before
cropping, so a thin outside contour cannot vanish from a clipping test. Do not
assume linear Alpha4 or a particular empty index. An unused .notdef glyph with
visible ink must not count as a supported mapping.

## Coverage and repairs

Validate source cmap/nonzero glyph IDs, native code/index mapping, decoded
nonblank raster and actual consumer bindings separately. Include every final
surface/style and explicitly declared name-input repertoire. Full fixed text
coverage does not promise arbitrary Unicode player input.

Choose one revision contract: a full family replacement or sparse missing-glyph
fill. For a sparse fill, preserve old glyph tables/metrics and pixels outside
declared padded rectangles. For a full replacement, do not enforce an abandoned
mixed-font candidate's preservation policy. Recheck every glyph on the final
bake; a ten-character preview cannot expose all clipping or descriptor limits.

If a font change breaks startup, compare component groups against the working
baseline. Storage/decoder limits, descriptor limits and atlas memory are distinct
hypotheses. Prove the relevant reader path; a CPU codec fix alone is not runtime
acceptance. Keep observed versus inferred causes separate.

## Targeted detail

- [Replacement workflow](details/font-production.md): style selection and approved-sample identity.
- [Indexed rasterization](details/indexed-fonts.md): palette and edge fitting.
- [Native baselines](details/indexed-fonts.md): metrics and punctuation.
- [Sparse repair](details/font-production.md): limited additions and failure isolation.
- [End-to-end font scope](details/font-production.md): input validation and compressed-block preservation.
- [TMP metrics](engines/unity/fonts.md): SDF contour/quad/advance separation.
- [Source coverage helper](../scripts/check_font_source_coverage.py) and [approved records](../scripts/verify_font_samples.py).

For late glyph corruption after style/resource switching, distinguish native
allocation/caching from glyph encoding or atlas packing. The conditional
[PSP capacity checks](details/psp-native-capacity-and-profile-regressions.md)
show the required consumer and negative-control evidence.
