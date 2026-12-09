# Lua display paths, outline fonts and executable readers

Identify Lua source/bytecode version and per-member encoding. Preserve execution
syntax, name macros, return values and resource/voice keys. A cast-name display
map must run in the correct order relative to custom-name substitution. Bonus
voice labels can need a separate display alias without changing lookup identity.

Trace PVF font selection through the actual native loader; nearby firmware font
files do not prove the face used in dialogue. Use licensed external outlines for
subsets and preserve supported input repertoire and native sizing/advances.
Do not publish firmware modules/fonts or reconstructed native executable files.

A successfully decoded clear/compressed FSELF can still fail a loader that reads
another mirrored ELF header/table. Opt into that conditional audit only after
tracing its copy extents. Preserve segment flags, compression and target-required
container; neither decode nor CPU header checks establish bootability.

[FSELF decoder](../../../scripts/read_vita_fself.py) and
[conditional dump-view auditor](../../../scripts/verify_vita_fself_dump_view.py)
refuse unsupported formats and never execute, sign or decrypt a game executable.
