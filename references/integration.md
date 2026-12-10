# Extraction is part of the patch workflow

Pretrans Extractor 2.0.0 is the final standalone release. This skill maintains
its extraction stages and reviewed tools alongside translation and native patch
construction. The standalone package remains usable; new work does not require
installing it separately.

## Continuity contract

| Extraction output | Used by the next stage |
|---|---|
| Exact source/member hashes and parser identity | Intake verifies the same version before matching or editing |
| Stable member/record/field/occurrence selectors | Provenance binds translations to native fields rather than TXT rows |
| Raw span hashes and typed control/macro streams | A writer asserts source identity and preserves native expressions |
| Conditional click/page/choice/display state | Layout uses actual message groups and the native frame/profile |
| Included/excluded/unresolved selectors and evidence | Coverage tracks every requested surface and keeps gaps explicit |
| Reading TXT/default-name expansion | Human review and donor lookup only; not native writeback source |

A known reader does not establish a writer. Output wrappers, corpus cleanup and
translation normalization must never silently change the extraction record.
Define the exact native edit contract before replacement, relocation or packing.
Reparse final packaged bytes and compare non-target fields and ordered controls.

## Built-in tools and dependencies

Extraction CLIs are kept together in `scripts/extraction/` so their internal
reader helpers do not collide with patch codec modules. Run a CLI by its path;
its adjacent `_lib` directory contains only the documented self-written helpers.
This is one skill with one workflow; the directory is an implementation namespace,
not a second skill installation or a separate approval step.

Select a reader through [extraction tools](../scripts/extraction/index.md) and
[engine routing](engine-index.md). Select a patch writer/check through
[patch tools](reusable-assets.md). Optional third-party tools are acquired
separately through [dependencies](dependencies.md); they are not bundled.

## Updating an existing project

Keep previously accepted source selectors and native format adapters when their
contracts still hold. Do not re-extract because this skill changed its name, nor
replace a working parser solely to adopt a new export field name. Use an adapter
for equivalent evidence; validate any changed input or native-reader assumption.
Case-specific values remain private project data rather than another game's
configuration defaults.
