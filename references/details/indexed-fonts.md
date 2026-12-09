# Indexed bitmap fonts and baseline geometry

Establish byte order, code-key encoding, range/index rules, palette color order,
alpha semantics, nibble order, row alignment, texture orientation/swizzle and
glyph record extents. Similar UF/FFU/IMG names do not select a compatible writer.

Decode a source blank and solid stroke independently. A palette can have a
nonzero transparent index, nonmonotonic alpha and distinct black-edge/white-fill
entries. Quantize against the real color/alpha values, not assumed linear Alpha4.
Full-coverage strokes must remain opaque; blank pixels must decode transparent.

Rasterize on an enlarged padded canvas using a face-common baseline and natural
bearings. Fill weight, edge thickness, stroke-axis expansion, softness and phase
are separate settings requiring actual-size approval. Downsample and quantize
before testing the complete padded contour for clipping; do not crop first.
Never solve a format-cell bug by scaling every glyph independently.

Check draw size versus advance, narrow/fullwidth sampling and per-style line
pitch. Tiny digits, floating punctuation and overlapping Latin can occur with a
complete Han cmap. Apply punctuation shifts once in the final coordinate space.
Do not infer native baseline or line grouping from ink-center clustering alone.

No universal transparent index, glyph height ratio, raster size, stroke width or
row cap is prescribed. Exceptions require character/source/consumer evidence and
must remain distinct from missing `.notdef`/blank mappings.

[Palette quantization](../../scripts/_lib/palette_coverage.py),
[UF codec](../../scripts/_lib/uf_font.py),
[decoded metrics](../../scripts/audit_indexed_uf_metrics.py), and
[raster helper](../../scripts/_lib/indexed_uf_raster.py) each implement a guarded
subset. Test a source no-op roundtrip and actual-reader lookup before adapting.
