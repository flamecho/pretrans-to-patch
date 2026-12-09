# LSDARC/SCR variants and encoded aliases

Verify index/body pairs and actual SCR instruction records before writing. SRC
extensions and related editions do not prove opcode widths or byte-length fields.
Preserve command boundaries, display groups, branches, voice fields and external
indexes, and prove inverse reconstruction of declared edits.

An accepted translation can use an undocumented CP932 alias alphabet. Recover
it from current source/target records and glyph mappings. Reserve aliases against
all active source/native uses, preserve special multibyte tails distinct from
raw escape bytes and validate every alternate reader. Do not assume a common
body codec covers a two-byte auxiliary lookup.

Measure the actual frame, inset, drawable glyph width, scale and explicit/native
line behavior. Character-count triggers and native encoded-byte caps are separate.
Custom-name storage may impose a byte cap stricter than the visible widget limit.
Do not fabricate a font or geometry fix by importing another title's constants.

Current source-to-candidate text/control equality and final native lookup are
required after a layout-only revision. Inherited token errors belong in a
separate wording correction, not hidden in a newline pass.
