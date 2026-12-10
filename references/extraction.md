# Extraction entry point

This built-in stage originates in Pretrans Extractor. Standalone development
ended at its 2.0.0 release; extraction is maintained here with translation and
native patch production. Do not invoke another skill to use these procedures.

## Choose the requested output

- **Reading/pretranslation:** deliver the agreed narrative TXT and report.
  Resolve names and click/page projections only as requested; no translation or
  patch build follows without scope authorization.
- **Patch preparation:** retain source-preserving records for every requested
  visible surface, including menus, default names and prompts. Display text,
  internal keys and stored identities remain separate.
- **Existing records:** validate source/parser/policy hashes and stable selectors
  before reusing them. A reading TXT alone cannot reconstruct native controls.

Read [output modes](extraction/output.md) for exact contracts, then only the
current row of [the extraction workflow](extraction/workflow.md).

| Unresolved question | Read |
|---|---|
| Container, source ownership or unknown format | [Identify](extraction/identify.md), [archives](extraction/archives.md) |
| Actual bytecode/record/native display call | [Script structure](extraction/script-structure.md) |
| Encoding, PUA/custom table or native glyph | [Decode](extraction/decode.md) |
| Clicks, pages, alternatives and buffered display | [Display state](extraction/layout.md) |
| Speaker association, aliases and dynamic names | [Names and macros](extraction/names-and-macros.md) |
| Complete scope, character ledger and output mapping | [Verification](extraction/verification.md) |
| Transfer to donor matching and native editing | [Handoff](extraction/handoff.md) |
| Available self-written tools | [Extraction tools](../scripts/extraction/index.md) |

Use [engine routing](engine-index.md) for container and scenario separately.
Extraction code proves only its guarded reading contract; establish a writer
and the native consumer independently before using a parsed field in a patch.

Use the [extraction report template](../templates/extraction/extraction-report.md)
to state mode, scope, reading layout, coverage and remaining gaps. For the bundled
record validator, start from [the synthetic schema example](../templates/extraction/extraction-record.json),
then replace every sample identity with proved project data. Existing equivalent
adapters are acceptable; do not rewrite a working parser just for field spelling.

For the cross-stage contracts see [integration](integration.md). A requested
extraction delivery ends here; no font preview or patch build is needed until
that work is in scope.
