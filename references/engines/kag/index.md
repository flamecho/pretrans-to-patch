# KAG/TJS with CPK, GIM and PGF

Script/TJS references to scenario text or image nameplates; classify each actual display carrier before editing.

## Conditional format checks

- A visible nameplate can be a script-selected GIM texture, independent from dialogue PGF fonts. Respect image-text scope and trace each color/state variant to the actual selected resource.
- Preserve indexed image palettes, swizzle, headers, padding and pixels outside the changed mask. A validated read-only decoder is not a validated texture writer.
- When a frame disagrees with packaged resource hashes, record the exact media and configuration observed. Do not claim stale cache, texture replacement or a successful cold reload without evidence; do not disrupt a live session.


## Targeted detail

- [psp-image-and-pgf-revisions](../../details/psp-delivery.md)
- [coverage-gap-triage](../../verification.md)
