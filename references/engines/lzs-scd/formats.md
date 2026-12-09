# Compressed SCD commands and BC3 glyphs

Establish the wrapper's declared output size, bit order, copy semantics and full
source consumption from the reader. Then independently validate SCD header,
resource directory, command lengths, opcodes and references. Voice-selection
commands are not narration and do not become visible text by resemblance.

Classify every requested message/table/replay/profile/native UI field, preserving
voice IDs, macros, pauses and exact hard boundaries. Rebuild variable-length
records only with known relocation and capacity rules. Invert changes to recover
source structure; keep untouched nonmessage bytes exact.

BC3 glyph cells require block geometry, palette/endpoints, duplicate-key lookup
and decoded native metrics. A source-outline sample alone does not prove the
compressed full bake matches. Read final glyph mappings/ink and approved cells
from packaged resources.

If a user later imposes a character cap, treat it separately from measured width
and native row limits. Evaluate semantic breakpoints under both constraints;
preserve frozen wording and never generalize one build's limit.
