# LZSS / SCD / BC3 bitmap fonts

Verified compressed wrapper, SCD command/resource directory and BC3 glyph surfaces; the wrapper size and bytecode type require independent proof.

## Conditional format checks

- Decode compression with exact declared output length, source consumption and end-of-stream checks. Separate display messages from voice-selector commands and classify dictionary, profile, replay and UI fields independently.
- Native duplicate-key glyph maps, BC3 block geometry and original index behavior require actual-reader checks. Sample/full-bake identity includes compressed-cell decode, metrics and advance.
- Treat a late user character cap separately from measured native width and row budget. Preserve frozen text and voice/nonmessage commands; never infer a universal cap from one accepted release.


## Targeted detail

- [native-lzs-scd-and-bc3-fonts](formats.md)
