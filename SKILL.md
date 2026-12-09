---
name: pretrans-to-patch
description: >
  Turn existing Japanese VN/AVG text, translation databases, or prior workspaces
  into an auditable Chinese patch for the requested native platform. Use for
  translation reuse, missing visible text, font/layout revisions, native patch
  construction and release readback; not for distributing complete games.
---

# Pretrans to Patch

Continue from the latest verified project state. Read only the stage and format
needed for the current question; do not load every guide, case or historical
builder. Current user scope overrides previous project defaults.

## Start here

1. Locate the source revision, requested target, latest report, accepted baseline
   and remaining task. Distinguish a file present now from a historical path.
2. Select the current step in [the workflow](references/workflow.md). Reuse passed
   evidence whose inputs and assumptions have not changed.
3. If resource/consumer semantics remain uncertain, select by actual signatures
   in [the engine index](references/engine-index.md). A platform, suffix, vendor
   or related title is not a format contract. Use an available extraction/parser
   workflow when extraction is incomplete, then return here.
4. Use [the tool index](references/reusable-assets.md) for a relevant helper;
   game-specific verification remains in its project.

## Invariants

- Honor the requested platform and visible-text scope. Inventory dialogue,
  choices, glossary, names/defaults, system prompts and other requested UI;
  exclude image text unless requested. Never silently extend an executable-edit
  exclusion or equate translated dialogue with full UI coverage.
- Reuse supplied translations only after context and provenance checks. A field
  name is not proof of human authorship. Translate gaps directly with the current
  model; do not call translation services or other model APIs.
- Keep internal IDs, voice/resource keys, branches, controls, dynamic-name
  expressions and true click/page boundaries. Separate wording corrections from
  a later wrap-only freeze; changing only soft breaks must preserve flat text.
- Prove the active font, width and renderer before layout. Honor font-preview
  approval gates, use actual native glyph samples and report missing characters.
  Preserve semantic boundaries; never invent a line-width or balance sentences
  by breaking tight phrases.
- Distribute intended patch deltas only. Retain sources and accepted releases;
  version candidates, reject wrong source builds and read the final package back.
  Follow runtime restrictions and report `runtime_tested: false` when untested.
- Preserve other projects and active work. Cleanup requires the applicable user
  authorization/acceptance; move scoped targets to the OS Recycle Bin, with no
  permanent-delete fallback. User-confirmed moved artifacts need not be restored.

## Read next only when needed

| Current task | Read |
|---|---|
| Resume, scope, donor source or resource identity | [Intake and translation](references/intake-and-translation.md) |
| Font selection, missing glyphs or visual regressions | [Fonts](references/fonts.md) |
| Soft line breaks, dynamic names or overflow | [Layout](references/layout.md) |
| Build/package/deploy or compatibility-only revision | [Release](references/release.md) |
| Validate, diagnose user feedback or archive safely | [Verification and closeout](references/verification.md) |
| Binary/schema/native-consumer question | [Engine routing](references/engine-index.md) |
| Optional libraries and external utilities | [Dependencies](references/dependencies.md) |

Use [project intake](templates/project-intake.md), [provenance](templates/provenance.csv),
[manifest](templates/patch-manifest.json) and [acceptance report](templates/acceptance-report.md)
as needed. Create a durable progress log when the user or project requires it.
