# Font production and narrowly scoped repairs

## Source, style and approval

Obtain candidate outlines from an upstream with a suitable license. Retain
family/version, font hash, selected face/weight, source URL and notices locally.
Derive new internal names when the license requires it. CFF/CFF2 naming can need
updates beyond OpenType name records. Do not copy a font into this repository.

Compare actual original/candidate glyphs at the native raster grid and common
baseline; separately label magnified inspection. Re-rasterize when size changes.
Measure stems, counters, kana, Han, Latin, digits and punctuation with natural
bearings and proportions. Never stretch each glyph into the original ink box.

Approved sample pixels/records and production settings must agree. A full bake
can expose clipping absent in the sample. Verify every final required glyph and
the final packaged sample hashes. Same cmap or family name alone is insufficient.
For outline subsets compare decomposed outlines, metrics and a documented
unhinted raster path; do not change global metrics merely to imitate a different
font's hinting output.

## Sparse versus full replacement

Freeze accepted text and unrelated resource bytes for a font-only revision.
Choose whether the requested contract is sparse missing-glyph addition or full
family replacement. Old mixed-family preservation is not appropriate by default
for a later full replacement. A blank-looking slot can still be mapped or reserved
for input; prove it is free in every sharing face and native lookup.

For sparse additions retain indexes, old glyph/character table prefixes, metrics,
atlas dimensions and all pixels outside declared padded regions. Compression
blocks can spill into neighboring cells; decode and compare after encoding.
Validate vector cmap, native code lookup, nonempty ink and input validator as
separate layers. Report the supported custom-name repertoire honestly.

## Regression isolation

Compare font pixels, shared metadata, scripts and executable changes as separate
groups against a user-selected working baseline. Check native chunk/descriptor
limits and atlas allocation independently. A repaired decoder limit does not
demonstrate startup. Keep accepted samples and unresolved runtime observations
separate. [Sparse raster audit](../../scripts/verify_sparse_raster_patch.py) and
[sample identity](../../scripts/verify_font_samples.py) verify declared inputs,
not reader selection or visual correctness.
