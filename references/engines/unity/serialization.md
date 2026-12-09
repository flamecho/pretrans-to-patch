# Unity serialization and scenario ownership

First establish Unity version, target platform, actual serializer schema and
effective bundle/update selection. Parse failures must remain visible. A fallback
from an accelerated reader to a pure reader or a schema-alignment correction
requires byte-level evidence and must be confined to the observed field/type.
Never generalize one flag correction to every Unity build.

For Utage AdvImportBook, prove grid dimensions, cell string encodings/alignment,
UTF-16 unit totals, caches and template expansion. Preserve original and expanded
forms independently when their macro syntax legitimately differs. Inspect active
localization mirrors and command settings, not only narrative cells.

Batch edits per object so one save does not overwrite an earlier change. Compare
the complete serialized object set and every unrelated raw object. If only a few
fixed float fields change, consider guarded raw spans with inverse proof rather
than broad serializer normalization. Normalize `bytes` versus integer-array
representations only where byte equivalence is established.

Strict JSON intake may reject unescaped CR/LF inside otherwise used strings.
Report the strict failure; use only an explicit bounded fallback for that defect,
rejecting duplicate keys and nonfinite constants. Preserve paragraphs and token
ownership. Do not discard empty native placeholders or classify a failed parse
as “no text.” Use stable typed selectors rather than raw Japanese string scans.

Addressables bundles, catalogs, CRC/size metadata and hash files form one release
set. Change only the relevant typed catalog entries, preserve voice/resource keys
and independently verify the target's hash format. Old byte equality for an
unchanged bundle permits reusing its validation; a changed final corpus requires
fresh repertoire and layout closure.

[Utage helper](../../../scripts/_lib/utage_book.py) and
[JSON intake](../../../scripts/_lib/json_text_intake.py) are guarded building
blocks, not universal Unity parsers or visibility classifiers.
