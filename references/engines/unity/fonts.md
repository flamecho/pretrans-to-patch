# Unity font ownership and rendered metrics

Inventory embedded FontData, legacy CharacterRects, TMP character/glyph tables,
materials, fallback arrays and inline/external atlas streams. Resolve PPtrs with
the owning serialized file and external-file index. A subtitle/settings component
can directly reference a different small font even while dialogue works.

Trace runtime language selection, prefab instantiation, automatic sizing and
per-message overrides. UGUI horizontal overflow and TMP wrapping/overflow fields
are different contracts. Scroll panels require preferred-height and content-size
checks; fixed dialogue widgets require their actual active frame profiles.

For TMP separate source outline, baked SDF cell, padding, atlas polarity, glyph
quad/bearing, advance, point size and runtime scale. A larger quad can flatten a
full stop or move a middle dot without changing the texture. Measure a proved
alpha contour and align punctuation to same-face ink; preserve advance when the
request changes ink only. Do not assume a contour threshold or texture direction.

Platform number alone does not establish atlas byte layout. Check stream reader
flags, preprocessed state, dimensions, mip count and native decode before choosing
linear, bottom-up or block-linear bytes. Preserve external stream extents and
all unrelated texture bytes. The supplied Alpha8 encoder supports one explicitly
guarded layout only.

For sparse TMP additions preserve old table prefixes, atlas dimensions, glyph
metrics and pixels outside declared padded rectangles. Verify the saved object
and final resource owner, not only an in-memory preview. Dynamic outline effects
can require a runtime shader; baked coverage and runtime shadow are distinct.
Choose one approved behavior instead of stacking both accidentally.

Helpers: [PPtr inventory](../../../scripts/trace_unity_level_font_refs.py),
[embedded-font proof](../../../scripts/verify_unity_embedded_fonts.py),
[TMP metrics](../../../scripts/_lib/tmp_sdf_metrics.py),
[sparse TMP proof](../../../scripts/verify_tmp_sparse_append.py).
Their assertions do not prove active runtime rendering.
